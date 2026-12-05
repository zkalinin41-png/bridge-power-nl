# Decisions

## 2026-12-05 Backend stack

FastAPI and uv, with Pydantic on the boundary. Sizing stays in Python so tests do not depend on a model. The UI will be a separate Vite app.

## 2026-12-05 Model

Default local model is Ollama `qwen2.5:7b-instruct` (Apache-2.0 weights). An OpenAI-compatible fallback is used only when `OPENAI_BASE_URL` and `OPENAI_API_KEY` are set. Demo never calls either. It replays a scripted tool order and a fixed note.

## 2026-12-05 netcongestie-nl is an API, not a library

Consume only `https://zkalinin41-png.github.io/netcongestie-nl/api/v1/`. Pin that version in `netcongestie.py`. On 2026-12-05 the path and `docs/api.md` were not published, so the client validates the record shape from the 2026-12-04 snapshot docs and demo uses a small fixture. Record links are `{base}/records/{id}.json`. Map links are `https://zkalinin41-png.github.io/netcongestie-nl/?q={pc4}`.

## 2026-12-05 What a lead time is

Supply-area `expected_year_resolved` is the grid year when the area name matches. Whole months run from the snapshot month to January of that year. Battery and genset months are labelled placeholders. The WKK row uses the barometer minimum of more than 36 months, scoped to new greenhouse gas-engine CHP. Contract rows have no published lead time.

## 2026-12-05 Memory files

`AGENTS.md` stays short. `WORKLOG.md` keeps the last few milestones. Older notes go to `docs/agent-memory/archive/` and are not loaded by default.
