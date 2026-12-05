"""Streaming progress and cancel in demo mode."""

import json

from fastapi.testclient import TestClient

from bridge_power.api import create_app
from bridge_power.models import SizedOption
from bridge_power.sizing import recommendation


def test_recommendation_leads_with_the_shortest_bridge() -> None:
    options = [
        SizedOption(
            id="grid_wait",
            name="Wait",
            summary="",
            components=[],
            lead_months=25,
            lead_open_ended=False,
            lead_basis="published_year",
            lead_note="",
            source_ids=[],
        ),
        SizedOption(
            id="bess_genset",
            name="BESS",
            summary="",
            components=[],
            lead_months=12,
            lead_open_ended=False,
            lead_basis="project_assumption",
            lead_note="",
            source_ids=[],
        ),
        SizedOption(
            id="wkk_hybrid",
            name="WKK",
            summary="",
            components=[],
            lead_months=36,
            lead_open_ended=True,
            lead_basis="cited_minimum",
            lead_note="",
            source_ids=[],
        ),
    ]
    text = recommendation(options, relief_year=2029, status="red")
    assert text.startswith("The area is Red.")
    assert "12 months" in text
    assert "more than 36" not in text.split("shortest")[0]


def test_stream_emits_steps_then_result() -> None:
    app = create_app(demo=True)
    client = TestClient(app)
    with client.stream(
        "POST",
        "/api/runs/stream",
        json={"query": "1015", "peak_kw": 400, "annual_kwh": 1_000_000},
    ) as response:
        body = "".join(response.iter_text())
    assert "event: start" in body
    assert "Resolved postcode 1015" in body
    assert "event: result" in body
    result_line = next(line for line in body.splitlines() if line.startswith("data:") and "headline" in line)
    payload = json.loads(result_line.removeprefix("data: "))
    assert "shortest bridge" in payload["headline"]
    assert "queue_mw" not in payload["headline"]


def test_cancel_stops_the_demo_stream() -> None:
    app = create_app(demo=True)
    client = TestClient(app)
    lines: list[str] = []
    with client.stream("POST", "/api/runs/stream", json={"query": "1015", "peak_kw": 100}) as response:
        run_id = ""
        sent = False
        for line in response.iter_lines():
            lines.append(line)
            if line.startswith("data:") and "run_id" in line and not run_id:
                run_id = json.loads(line.removeprefix("data: "))["run_id"]
            if "Resolved postcode" in line and not sent:
                client.post(f"/api/runs/{run_id}/cancel")
                sent = True
    text = "\n".join(lines)
    assert "cancelled" in text or "Cancelled" in text
