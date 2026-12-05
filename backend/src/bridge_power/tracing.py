"""JSONL trace of tool calls.

The lines are the same objects the UI shows. They are step summaries, not a
chain-of-thought transcript.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

from bridge_power.models import TraceStep


class TraceLog:
    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, run_id: str, steps: list[TraceStep]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(UTC).isoformat()
        with self.path.open("a", encoding="utf-8") as handle:
            for step in steps:
                line = {"run_id": run_id, "ts": stamp, **step.model_dump(mode="json")}
                handle.write(json.dumps(line, ensure_ascii=False) + "\n")
