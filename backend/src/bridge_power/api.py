"""HTTP API and the built frontend."""

from __future__ import annotations

import json
import os
import queue
import threading
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from bridge_power.agent import RunError, run_configuration
from bridge_power.assumptions import catalog
from bridge_power.congestion import open_catalog
from bridge_power.guardrails import boundary_for
from bridge_power.llm import select_model
from bridge_power.models import (
    AreaRecord,
    AskRequest,
    AskResponse,
    ConfigureRequest,
    ConfigureResponse,
    CongestionView,
    DataFlow,
    Dossier,
    GridIndex,
    RadarPage,
    TraceStep,
)
from bridge_power.radar import RadarError, dossier, list_red
from bridge_power.sources import ATTRIBUTION_GRID, CAN, CANNOT, CITATIONS
from bridge_power.specsheet import to_pdf
from bridge_power.tracing import TraceLog


class Health(BaseModel):
    ok: bool
    demo: bool
    model: str


def create_app(*, demo: bool | None = None, trace_path: Path | None = None) -> FastAPI:
    demo_flag = _demo(demo)
    path = trace_path or Path(os.environ.get("BRIDGE_TRACE_PATH", "var/traces.jsonl"))
    model, model_warning = select_model(
        demo=demo_flag,
        ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        ollama_model=os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct"),
    )
    app = FastAPI(title="Bridge Power", version="0.1.0")
    app.state.demo = demo_flag
    app.state.model = model
    app.state.model_warning = model_warning
    app.state.runs = {}
    app.state.cancels = {}
    app.state.traces = TraceLog(path)
    app.state.catalog = open_catalog(demo=demo_flag)

    @app.get("/api/health", response_model=Health)
    def health() -> Health:
        return Health(ok=True, demo=app.state.demo, model=app.state.model.name)

    @app.get("/api/meta")
    def meta() -> dict[str, object]:
        return {
            "indicative": True,
            "can": list(CAN),
            "cannot": list(CANNOT),
            "attribution": ATTRIBUTION_GRID,
            "assumptions": [item.model_dump(mode="json") for item in catalog()],
            "sources": [item.model_dump(mode="json") for item in CITATIONS.values()],
            "model_warning": app.state.model_warning,
        }

    @app.post("/api/ask", response_model=AskResponse)
    def ask(body: AskRequest) -> AskResponse:
        decision = boundary_for(body.message, sizing=False)
        if decision.refused:
            return AskResponse(boundary=decision, redirect=decision.refusal or "")
        return AskResponse(
            boundary=decision,
            redirect="Send a postcode and a load to the configurator for an indicative comparison.",
        )

    @app.post("/api/configure", response_model=ConfigureResponse)
    def configure(body: ConfigureRequest) -> ConfigureResponse:
        try:
            result = run_configuration(
                body,
                model=app.state.model,
                catalog=app.state.catalog,
                demo=app.state.demo,
            )
        except RunError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        if app.state.model_warning:
            result.warnings.append(app.state.model_warning)
        app.state.runs[result.run_id] = result
        app.state.traces.write(result.run_id, result.trace)
        return result

    @app.post("/api/runs/stream")
    def stream_run(body: ConfigureRequest) -> StreamingResponse:
        run_id = uuid.uuid4().hex[:12]
        cancel = threading.Event()
        app.state.cancels[run_id] = cancel
        incoming: queue.Queue[tuple[str, object] | None] = queue.Queue()

        def on_step(step: TraceStep) -> None:
            if cancel.is_set():
                raise RunError(499, "Cancelled")
            if app.state.demo:
                for _ in range(4):
                    if cancel.is_set():
                        raise RunError(499, "Cancelled")
                    time.sleep(0.08)
            incoming.put(("step", step.model_dump(mode="json")))

        def worker() -> None:
            try:
                result = run_configuration(
                    body,
                    model=app.state.model,
                    catalog=app.state.catalog,
                    demo=app.state.demo,
                    on_step=on_step,
                    run_id=run_id,
                )
                if cancel.is_set():
                    incoming.put(("cancelled", {"run_id": run_id}))
                    return
                if app.state.model_warning:
                    result.warnings.append(app.state.model_warning)
                app.state.runs[result.run_id] = result
                app.state.traces.write(result.run_id, result.trace)
                incoming.put(("result", result.model_dump(mode="json")))
            except RunError as exc:
                kind = "cancelled" if exc.status_code == 499 else "error"
                incoming.put((kind, {"status": exc.status_code, "message": exc.message, "run_id": run_id}))
            finally:
                incoming.put(None)

        def generate():
            yield _sse("start", {"run_id": run_id})
            threading.Thread(target=worker, daemon=True).start()
            while True:
                item = incoming.get()
                if item is None:
                    break
                kind, payload = item
                yield _sse(kind, payload)

        return StreamingResponse(generate(), media_type="text/event-stream")

    @app.post("/api/runs/{run_id}/cancel")
    def cancel_run(run_id: str) -> dict[str, str]:
        cancel = app.state.cancels.get(run_id)
        if cancel is None:
            raise HTTPException(status_code=404, detail="Unknown run.")
        cancel.set()
        return {"status": "cancelled"}

    @app.get("/api/areas", response_model=list[AreaRecord])
    def areas(q: str = "") -> list[AreaRecord]:
        needle = q.strip()
        if len(needle) == 4 and needle.isdigit():
            try:
                app.state.catalog.view(needle)
            except KeyError:
                pass
        rows = app.state.catalog.known()
        if needle and not (len(needle) == 4 and needle.isdigit()):
            folded = needle.casefold()
            rows = [
                row
                for row in rows
                if folded in row.pc4.casefold()
                or folded in row.operator.casefold()
                or folded in (row.municipality or "").casefold()
            ]
        return rows

    @app.get("/api/runs/{run_id}", response_model=ConfigureResponse)
    def get_run(run_id: str) -> ConfigureResponse:
        found = app.state.runs.get(run_id)
        if found is None:
            raise HTTPException(status_code=404, detail="Unknown run.")
        return found

    @app.get("/api/runs/{run_id}/spec.md")
    def spec_md(run_id: str) -> Response:
        found = _run(app, run_id)
        return Response(
            content=found.spec_markdown,
            media_type="text/markdown; charset=utf-8",
            headers={"content-disposition": f'attachment; filename="{run_id}.md"'},
        )

    @app.get("/api/runs/{run_id}/spec.pdf")
    def spec_pdf(run_id: str) -> Response:
        found = _run(app, run_id)
        try:
            payload = to_pdf(found)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        return Response(
            content=payload,
            media_type="application/pdf",
            headers={"content-disposition": f'attachment; filename="{run_id}.pdf"'},
        )

    @app.get("/api/grid", response_model=GridIndex)
    def grid() -> GridIndex:
        return app.state.catalog.grid()

    @app.get("/api/grid/{pc4}", response_model=CongestionView)
    def grid_area(pc4: str, operator: str | None = None) -> CongestionView:
        try:
            return app.state.catalog.view(pc4, operator)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=f"No congestion row for {exc}.") from exc

    @app.get("/api/sources", response_model=DataFlow)
    def sources() -> DataFlow:
        return app.state.catalog.flow()

    @app.get("/api/radar", response_model=RadarPage)
    def radar(
        q: str = "",
        limit: int = Query(default=40, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> RadarPage:
        return list_red(app.state.catalog, q, limit=limit, offset=offset)

    @app.get("/api/radar/{pc4}", response_model=Dossier)
    def radar_dossier(pc4: str, operator: str | None = None) -> Dossier:
        try:
            return dossier(app.state.catalog, pc4, operator, demo=app.state.demo)
        except RadarError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    dist = _dist()
    if dist is not None:
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/", response_model=None)
        def index() -> FileResponse:
            return FileResponse(dist / "index.html")

        @app.get("/{full_path:path}", response_model=None)
        def spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found.")
            candidate = dist / full_path
            if candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    return app


def _sse(event: str, payload: object) -> str:
    return f"event: {event}\ndata: {json.dumps(payload)}\n\n"


def _run(app: FastAPI, run_id: str) -> ConfigureResponse:
    found = app.state.runs.get(run_id)
    if not isinstance(found, ConfigureResponse):
        raise HTTPException(status_code=404, detail="Unknown run.")
    return found


def _demo(explicit: bool | None) -> bool:
    if explicit is not None:
        return explicit
    return os.environ.get("BRIDGE_DEMO", "").strip() in {"1", "true", "yes"}


def _dist() -> Path | None:
    override = os.environ.get("BRIDGE_WEB_DIST", "").strip()
    candidates = [Path(override)] if override else []
    here = Path.cwd()
    candidates.extend(
        [
            here / "frontend" / "dist",
            here.parent / "frontend" / "dist",
        ]
    )
    for candidate in candidates:
        if (candidate / "index.html").is_file():
            return candidate
    return None
