# Bridge Power

Indicative sizing and lead dossiers for Dutch grid congestion: wait for the grid, or bridge it.

[![CI](https://github.com/zkalinin41-png/bridge-power-nl/actions/workflows/ci.yml/badge.svg)](https://github.com/zkalinin41-png/bridge-power-nl/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

![Configurator for postcode 1015 in demo mode](docs/screenshot.png)

## Quickstart

```bash
uv sync --directory backend --group dev
npm ci --prefix frontend && npm run build --prefix frontend
uv run --directory backend bridge-power --demo
```

Open http://127.0.0.1:8000. `--demo` uses the recorded fixture and a scripted model. No API key.

Leave off `--demo` to read the live netcongestie-nl API. That needs the network. It still needs no key.

## How it works

```mermaid
flowchart LR
  upstream["Energie Dataportaal and CBS via PDOK"] --> api["netcongestie-nl API v1.0.0"]
  api --> client["Bridge Power client"]
  client --> agent["Agent tools"]
  agent --> math["Sizing code"]
  math --> ui["Configurator, radar, grid"]
```

The model may call tools and add a note. Kilowatts, kilowatt-hours, and lead months are computed in Python. The spec sheet is rendered from those results.

netcongestie-nl is a separate project. This repo is pinned to tag **v1.0.0** of its public API at `https://zkalinin41-png.github.io/netcongestie-nl/api/v1/` (snapshot 2026-12-04). The contract is `schema.json` and [docs/api.md](https://github.com/zkalinin41-png/netcongestie-nl/blob/v1.0.0/docs/api.md). Area records are `areas/{slug}.json`. The map link is the record's `map_url`.

## What it can and cannot do

It can draft an indicative size, a timeline, a spec sheet, and a lookup.

It cannot give a binding grid-capacity answer, detailed engineering, a permit, an emissions figure, or a final price. Those requests are refused. Outputs are badged Indicative.

## Limitations

- Figures are indicative. They are not a confirmation of transport capacity.
- `--demo` and the tests use a recorded subset of the v1.0.0 snapshot, not the national file. Normal mode calls the live API and does not substitute the fixture when a request fails.
- `relief_year`, queue, and capacity are whatever the area record publishes. Battery and genset lead times in the comparison are editable placeholders. The WKK row uses the BlueTerra / Kas als Energiebron barometer sentence that new greenhouse CHP lead times are more than three years. Enexis's page says waits can reach 10 years in some regions. That sentence is not a postcode's relief year.
- The radar shows open announcements for Amsterdam from one recorded SRU response in demo mode. It does not add a company the metadata does not name.
- No local model is required for `--demo`. A normal run uses Ollama `qwen2.5:7b-instruct` when it is up, or an OpenAI-compatible endpoint when `OPENAI_BASE_URL` and `OPENAI_API_KEY` are set.

## License

MIT. Congestion data keeps the licence on each v1 record and in `meta.json`.
