# Bridge Power

Indicative sizing and lead radar for Dutch grid congestion. Not a grid-operator service. Numbers are indicative.

## Architecture

Python 3.12, FastAPI, uv, Pydantic. The agent calls typed tools. Sizing, lead months, and spec sheets are plain code. A model only picks tools and may add a note. Demo uses a scripted model and fixtures, with no network and no keys.

Frontend: Vite, React, Tailwind in `frontend/`. Served by `bridge-power --demo` after `npm run build`.

netcongestie-nl stays a separate project. The client in `backend/src/bridge_power/netcongestie.py` is pinned to API **v1.0.0** at `https://zkalinin41-png.github.io/netcongestie-nl/api/v1/` (schema `schema.json`, docs `docs/api.md` on tag `v1.0.0`). Do not copy its code. `--demo` and tests read `backend/src/bridge_power/data/fixtures/netcongestie_v1.json`. Normal mode fetches the live API and does not fall back.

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
cd frontend && npm ci && npm run lint && npm run build && npm run test:ui
```

`--demo` is offline. Normal mode calls API v1.0.0.

## Rules that are easy to break

- Do not let the model compute kW, kWh, or months.
- Quote Enexis "tot 10 jaar" and the WKK barometer "meer dan drie jaar" only as cited signals. The site bar uses `relief_year` from the v1 area record, else "not published".
- Every shown status, queue, relief year, and capacity needs dataset, operator, snapshot time, licence, record URL, and `map_url`.
- KVK is out. Announcement metadata names the publisher, not an applicant.
- No emissions, permits advice, binding capacity, or prices.

## Memory

After a compaction, read this file and the head of `docs/agent-memory/WORKLOG.md`. Open other files only when the task needs them. Keep this file under about 100 lines. Update memory with a short diff at a milestone, not with logs or code.
