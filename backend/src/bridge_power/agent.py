"""Tool loop.

The model may choose the next tool. Arguments that would change a kilowatt are
ignored. Missing tools are run by the harness so a skipped call cannot skip the math.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from bridge_power.assumptions import apply_overrides, fraction_for_status
from bridge_power.congestion import Catalog
from bridge_power.geocode import GeocodeError, resolve
from bridge_power.guardrails import boundary_for
from bridge_power.llm import RECORDED_NOTE, SYSTEM_PROMPT, Model
from bridge_power.loadprofile import LoadError, normalize
from bridge_power.models import (
    Assumption,
    ConfigureRequest,
    ConfigureResponse,
    CongestionView,
    LoadProfile,
    Location,
    SizedOption,
    TraceStep,
)
from bridge_power.sizing import recommendation, size_options, timeline
from bridge_power.sources import ATTRIBUTION_GRID, Citation, citation
from bridge_power.specsheet import explanation, to_markdown

NoteStatus = Literal["recorded", "accepted", "replaced", "none"]

TOOL_SPECS: list[dict[str, object]] = [
    {
        "type": "function",
        "function": {
            "name": "resolve_location",
            "description": "Resolve the user's address or postcode. Arguments are ignored; the request query is used.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "lookup_congestion",
            "description": "Read congestion, queue, and relief year for the resolved postcode.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "normalize_load",
            "description": "Turn the submitted peak, energy, hours, or CSV into one load profile.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "size_options",
            "description": "Size the bridge options. The harness supplies every number. Do not pass kilowatts.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
]

PLAN = ("resolve_location", "lookup_congestion", "normalize_load", "size_options")


class RunError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


@dataclass
class Ctx:
    request: ConfigureRequest
    demo: bool
    catalog: Catalog
    assumptions: list[Assumption]
    notes: list[str] = field(default_factory=list)
    location: Location | None = None
    congestion: CongestionView | None = None
    load: LoadProfile | None = None
    options: list[SizedOption] | None = None
    done: set[str] = field(default_factory=lambda: set())


class _Steps(list[TraceStep]):
    def __init__(self, hook: object = None) -> None:
        super().__init__()
        self.hook = hook

    def append(self, step: TraceStep) -> None:
        super().append(step)
        hook = self.hook
        if callable(hook):
            hook(step)


def run_configuration(
    request: ConfigureRequest,
    *,
    model: Model,
    catalog: Catalog,
    demo: bool,
    on_step: object = None,
    run_id: str | None = None,
) -> ConfigureResponse:
    try:
        assumptions, notes = apply_overrides(request.assumptions)
    except ValueError as exc:
        raise RunError(422, str(exc)) from exc
    boundary = boundary_for(request.note, sizing=True)
    steps: _Steps = _Steps(on_step)
    steps.append(
        _step(
            0,
            "guardrail",
            summary=(
                "The note stays inside the indicative scope."
                if not boundary.refused
                else (
                    "Refused topics: "
                    + ", ".join(boundary.refused)
                    + ". Sizing still runs as a separate indicative result."
                )
            ),
            inputs={"note": request.note},
            outputs={"side": boundary.side, "refused": boundary.refused},
        )
    )
    ctx = Ctx(
        request=request,
        demo=demo,
        catalog=catalog,
        assumptions=assumptions,
        notes=notes,
    )
    messages: list[dict[str, object]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"Compare bridge options for {request.query}. "
                "Call the tools in any order. Do not calculate the figures."
            ),
        },
    ]
    model_text = ""
    for _ in range(8):
        turn = model.complete(messages, TOOL_SPECS)
        if not turn.calls:
            model_text = turn.content
            break
        messages.append(
            {
                "role": "assistant",
                "content": turn.content,
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {"name": call.name, "arguments": "{}"},
                    }
                    for call in turn.calls
                ],
            }
        )
        for call in turn.calls:
            if call.name not in PLAN:
                payload = {"error": f"Unknown tool {call.name}"}
            else:
                _run(call.name, ctx, steps)
                payload = _public_output(call.name, ctx)
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "name": call.name,
                    "content": json.dumps(payload, ensure_ascii=False),
                }
            )
    for name in PLAN:
        _run(name, ctx, steps)
    if ctx.location is None or ctx.congestion is None or ctx.load is None or ctx.options is None:
        raise RunError(500, "The tool plan did not finish.")
    note, status = _model_note(model_text, model.name, ctx.options)
    source_ids = ["netcongestie", "cbs_pc4", "bag_pdok", "enexis_wachtlijst", "wkk_barometer"]
    steps.append(
        _step(
            len(steps),
            "draft",
            summary="Drafted the comparison",
            tool=None,
            outputs={"model_note_status": status},
            assumptions=[item.detail for item in assumptions if item.overridden or item.basis == "cited"],
        )
    )
    warnings = list(ctx.load.warnings) + list(ctx.notes)
    if ctx.congestion.mixed_colours:
        warnings.append(
            "This postcode mixes published colours. The colour shown is the strongest one."
        )
    result = ConfigureResponse(
        run_id=run_id or uuid.uuid4().hex[:12],
        headline=recommendation(
            ctx.options,
            relief_year=ctx.congestion.primary.relief_year,
            status=ctx.congestion.primary.status,
        ),
        demo=demo,
        model=model.name,
        boundary=boundary,
        location=ctx.location,
        congestion=ctx.congestion,
        load=ctx.load,
        options=ctx.options,
        timeline=timeline(ctx.options),
        assumptions=assumptions,
        sources=[citation(source_id) for source_id in source_ids],
        explanation="",
        model_note=note,
        model_note_status=status,
        spec_markdown="",
        warnings=warnings,
        trace=steps,
        attribution=ATTRIBUTION_GRID,
    )
    result.explanation = explanation(result)
    result.spec_markdown = to_markdown(result)
    return result


def _run(name: str, ctx: Ctx, steps: list[TraceStep]) -> None:
    if name in ctx.done:
        return
    if name == "lookup_congestion":
        _run("resolve_location", ctx, steps)
    if name == "size_options":
        _run("resolve_location", ctx, steps)
        _run("lookup_congestion", ctx, steps)
        _run("normalize_load", ctx, steps)
    before = len(steps)
    if name == "resolve_location":
        _resolve(ctx, steps)
    elif name == "lookup_congestion":
        _lookup(ctx, steps)
    elif name == "normalize_load":
        _load(ctx, steps)
    elif name == "size_options":
        _size(ctx, steps)
    else:
        raise RunError(500, f"Unknown tool {name}")
    if len(steps) == before:
        raise RunError(500, f"{name} did not record a step")
    ctx.done.add(name)


def _resolve(ctx: Ctx, steps: list[TraceStep]) -> None:
    try:
        location = resolve(ctx.request.query, catalog=ctx.catalog, demo=ctx.demo)
    except GeocodeError as exc:
        raise RunError(404, str(exc)) from exc
    ctx.location = location
    steps.append(
        _step(
            len(steps),
            "tool",
            summary=(
                f"Resolved postcode {location.pc4}"
                + (f" · {location.municipality}" if location.municipality else "")
            ),
            tool="resolve_location",
            inputs={"query": ctx.request.query},
            outputs=location.model_dump(mode="json"),
            sources=[citation(location.source_id)],
        )
    )


def _lookup(ctx: Ctx, steps: list[TraceStep]) -> None:
    assert ctx.location is not None
    try:
        view = ctx.catalog.view(ctx.location.pc4, ctx.request.operator)
    except KeyError as exc:
        raise RunError(404, f"No congestion row for {exc}.") from exc
    ctx.congestion = view
    area = view.primary
    steps.append(
        _step(
            len(steps),
            "tool",
            summary=f"Read {area.operator} area record",
            tool="lookup_congestion",
            inputs={"pc4": ctx.location.pc4, "operator": ctx.request.operator},
            outputs=view.model_dump(mode="json"),
            sources=[citation("netcongestie"), citation("cbs_pc4")],
            assumptions=[view.join_note],
        )
    )


def _load(ctx: Ctx, steps: list[TraceStep]) -> None:
    try:
        profile = normalize(
            peak_kw=ctx.request.peak_kw,
            annual_kwh=ctx.request.annual_kwh,
            operating_hours=ctx.request.operating_hours,
            csv_text=ctx.request.csv_text,
        )
    except LoadError as exc:
        raise RunError(422, str(exc)) from exc
    ctx.load = profile
    steps.append(
        _step(
            len(steps),
            "tool",
            summary=f"Read load · {profile.peak_kw:g} kW peak",
            tool="normalize_load",
            inputs={
                "peak_kw": ctx.request.peak_kw,
                "annual_kwh": ctx.request.annual_kwh,
                "operating_hours": ctx.request.operating_hours,
                "csv": bool(ctx.request.csv_text),
            },
            outputs=profile.model_dump(mode="json"),
            assumptions=profile.warnings,
        )
    )


def _size(ctx: Ctx, steps: list[TraceStep]) -> None:
    assert ctx.load is not None and ctx.congestion is not None
    area = ctx.congestion.primary
    fraction = fraction_for_status(ctx.assumptions, area.status)
    snapshot = date.fromisoformat(ctx.congestion.snapshot_date)
    options = size_options(
        ctx.load,
        status=area.status,
        fraction=fraction,
        assumptions=ctx.assumptions,
        snapshot=snapshot,
        relief_year=area.relief_year,
        supply_label=area.area_name,
        operator=area.operator,
    )
    ctx.options = options
    applied = [
        f"{item.label} = {item.value:g} {item.unit}"
        + (" (override)" if item.overridden else "")
        for item in ctx.assumptions
    ]
    steps.append(
        _step(
            len(steps),
            "tool",
            summary="Sized battery and genset, WKK, and contracts",
            tool="size_options",
            inputs={
                "peak_kw": ctx.load.peak_kw,
                "fraction": fraction,
                "relief_year": area.relief_year,
                "snapshot_date": ctx.congestion.snapshot_date,
            },
            outputs={"options": [option.model_dump(mode="json") for option in options]},
            sources=[citation("netcongestie"), citation("wkk_barometer"), citation("enexis_wachtlijst")],
            assumptions=applied,
        )
    )


def _public_output(name: str, ctx: Ctx) -> dict[str, object]:
    if name == "resolve_location" and ctx.location is not None:
        return ctx.location.model_dump(mode="json")
    if name == "lookup_congestion" and ctx.congestion is not None:
        return ctx.congestion.model_dump(mode="json")
    if name == "normalize_load" and ctx.load is not None:
        return ctx.load.model_dump(mode="json")
    if name == "size_options" and ctx.options is not None:
        return {"options": [option.model_dump(mode="json") for option in ctx.options]}
    return {"ok": False}


def _model_note(
    text: str,
    model_name: str,
    options: list[SizedOption],
) -> tuple[str | None, NoteStatus]:
    if model_name == "scripted-demo":
        return RECORDED_NOTE, "recorded"
    if not text.strip():
        return None, "none"
    if _note_ok(text, options):
        return text.strip(), "accepted"
    return RECORDED_NOTE, "replaced"


def _note_ok(text: str, options: list[SizedOption]) -> bool:
    folded = text.casefold()
    if "indicative" not in folded:
        return False
    if "http://" not in text and "https://" not in text:
        return False
    if "€" in text or "euro" in folded or "offerte" in folded:
        return False
    if any(word in folded for word in ("emissie", "emission", "co2", "co₂", "uitstoot")):
        return False
    if "certif" in folded and "not a certification" not in folded:
        return False
    allowed = _numbers(options)
    for match in re.finditer(r"(\d+(?:\.\d+)?)\s*kw", folded):
        if match.group(1) not in allowed:
            return False
    return True


def _numbers(options: list[SizedOption]) -> set[str]:
    found: set[str] = set()
    for option in options:
        for component in option.components:
            for number in (component.kw, component.kwh):
                if number is None:
                    continue
                found.add(f"{number:g}".casefold())
                found.add(f"{number:.1f}".rstrip("0").rstrip("."))
    return found


def _step(
    index: int,
    kind: str,
    *,
    summary: str,
    tool: str | None = None,
    inputs: dict[str, object] | None = None,
    outputs: dict[str, object] | None = None,
    sources: list[Citation] | None = None,
    assumptions: list[str] | None = None,
) -> TraceStep:
    payload: dict[str, object] = {
        "index": index,
        "kind": kind,
        "summary": summary,
        "tool": tool,
        "inputs": inputs or {},
        "outputs": outputs or {},
        "sources": [source.model_dump(mode="json") for source in (sources or [])],
        "assumptions": assumptions or [],
    }
    return TraceStep.model_validate(payload)
