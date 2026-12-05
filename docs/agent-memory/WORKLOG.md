# Work log

Rolling notes. Older entries live in `archive/` and are not loaded by default.

## 2026-12-05 Client and provenance

Pinned netcongestie-nl to API v1. Demo loads a fixture of the documented record shape after v1 and `docs/api.md` 404'd. Dropped the full snapshot file. Status, queue, relief year, and capacity now carry operator, snapshot time, licence, record URL, and map URL. `/api/grid`, `/api/grid/{pc4}`, and `/api/sources` expose the map points, history note, and the source flow.

Local pytest: 8 passed. Ruff is clean. Full pyright is not.

## 2026-12-05 Backend draft

Added the tool loop, deterministic sizing, guardrails, spec sheet, radar dossiers, and PDOK/announcement fixtures. No frontend, linter run, or workflow yet.

## Next

Run pytest, ruff, and pyright. Then the shadcn UI: configurator, trace, command palette, grid map, sources panel. Then CI and the README screenshot.
