# Decisions

## 2026-12-05 Backend stack

FastAPI and uv, with Pydantic on the boundary. Sizing stays in Python so tests do not depend on a model. The UI will be a separate Vite app.

## 2026-12-05 Model

Default local model is Ollama `qwen2.5:7b-instruct` (Apache-2.0 weights). An OpenAI-compatible fallback is used only when `OPENAI_BASE_URL` and `OPENAI_API_KEY` are set. Demo never calls either. It replays a scripted tool order and a fixed note.

## 2026-12-05 netcongestie-nl API v1.0.0

Consume only `https://zkalinin41-png.github.io/netcongestie-nl/api/v1/`, pinned to git tag `v1.0.0` and `schema.json`. Snapshot date on that tag is 2026-12-04. Area files are `areas/{slug}.json`. Map links are `map_url` (`#area=`). Queue, capacity, and `relief_year` are read from the area record. `--demo` and tests use a recorded subset. Normal mode uses the live API and does not fall back.

## 2026-12-05 What a lead time is

`relief_year` on the area record is the grid year. Whole months run from the snapshot month to January of that year. Battery and genset months are labelled placeholders. The WKK row uses the barometer minimum of more than 36 months, scoped to new greenhouse gas-engine CHP. Contract rows have no published lead time.

## 2026-12-05 Memory files

`AGENTS.md` stays short. `WORKLOG.md` keeps the last few milestones. Older notes go to `docs/agent-memory/archive/` and are not loaded by default.
