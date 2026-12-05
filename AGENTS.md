# Bridge Power

Indicative sizing and lead radar for Dutch grid congestion. Not a grid-operator service. Numbers are indicative.

## Architecture

Python 3.12, FastAPI, uv, Pydantic. The agent calls typed tools. Sizing, lead months, and spec sheets are plain code. A model only picks tools and may add a note. Demo uses a scripted model and fixtures, with no network and no keys.

Frontend is not in the tree yet. Planned: Vite, React, Tailwind, shadcn/ui.

netcongestie-nl stays a separate project. This repo talks to it only through `https://zkalinin41-png.github.io/netcongestie-nl/api/v1/`. Do not copy its code. The client is `backend/src/bridge_power/netcongestie.py`. Demo reads `backend/src/bridge_power/data/fixtures/netcongestie_v1.json`.

## Layout

- `backend/src/bridge_power/agent.py` tool loop
- `backend/src/bridge_power/sizing.py` kW and kWh
- `backend/src/bridge_power/guardrails.py` can / cannot
- `backend/src/bridge_power/congestion.py` postcode view, grid, source flow
- `backend/src/bridge_power/radar.py` dossiers from open announcements
- `docs/agent-memory/DECISIONS.md` ADRs
- `docs/agent-memory/WORKLOG.md` recent milestones
- `docs/agent-memory/archive/` old notes, do not load unless asked

## Commands

From the repo root:

```bash
uv sync --directory backend --group dev
uv run --directory backend ruff check src tests
uv run --directory backend pyright
uv run --directory backend pytest
uv run --directory backend bridge-power --demo
```

`--demo` is offline. Live mode tries v1 and falls back to the fixture if the body does not validate.

## Rules that are easy to break

- Do not let the model compute kW, kWh, or months.
- Quote Enexis "tot 10 jaar" and the WKK barometer "meer dan drie jaar" only as cited signals. The site bar uses `expected_year_resolved` when a supply area matches, else "not published".
- Every shown status, queue, relief year, and capacity needs dataset, operator, snapshot time, licence, record URL, and map URL (`/?q=`).
- KVK is out. Announcement metadata names the publisher, not an applicant.
- No emissions, permits advice, binding capacity, or prices.

## Memory

After a compaction, read this file and the head of `docs/agent-memory/WORKLOG.md`. Open other files only when the task needs them. Keep this file under about 100 lines. Update memory with a short diff at a milestone, not with logs or code.
