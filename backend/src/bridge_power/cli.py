"""Command line. `bridge-power --demo` serves the API and the built UI."""

from __future__ import annotations

import argparse
import json

import uvicorn

from bridge_power.agent import RunError, run_configuration
from bridge_power.congestion import open_catalog
from bridge_power.llm import ScriptedModel
from bridge_power.models import ConfigureRequest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="bridge-power")
    parser.add_argument("--demo", action="store_true", help="Offline snapshots and the recorded model.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("serve")
    configure = sub.add_parser("configure")
    configure.add_argument("--query", required=True)
    configure.add_argument("--peak-kw", type=float)
    configure.add_argument("--annual-kwh", type=float)
    configure.add_argument("--hours", type=float)
    configure.add_argument("--note", default="")
    configure.add_argument("--operator")
    args = parser.parse_args(argv)
    if args.command == "configure":
        _configure(args)
        return
    from bridge_power.api import create_app

    uvicorn.run(create_app(demo=args.demo), host=args.host, port=args.port)


def _configure(args: argparse.Namespace) -> None:
    request = ConfigureRequest(
        query=args.query,
        peak_kw=args.peak_kw,
        annual_kwh=args.annual_kwh,
        operating_hours=args.hours,
        note=args.note,
        operator=args.operator,
    )
    try:
        result = run_configuration(
            request,
            model=ScriptedModel(),
            catalog=open_catalog(demo=True),
            demo=True,
        )
    except RunError as exc:
        raise SystemExit(exc.message) from exc
    print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2))
