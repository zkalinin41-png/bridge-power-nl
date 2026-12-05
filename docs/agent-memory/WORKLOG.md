# Work log

Rolling notes. Older entries live in `archive/` and are not loaded by default.

## 2026-12-05 Pin API v1.0.0

The versioned API is live (tag v1.0.0, snapshot 2026-12-04). The client validates that schema. Demo and tests keep a recorded fixture. Normal mode fetches index, meta, postcodes, changes, and area files, with no fixture fallback. Provenance links use `areas/{slug}.json` and `#area=`.

## 2026-12-05 Backend draft

Tool loop, deterministic sizing, guardrails, spec sheet, radar dossiers, and the shadcn-style UI files are in the tree. CI, a screenshot, and a full typecheck of the UI are still open.

## Next

Finish lint, typecheck, Playwright, the README screenshot, and a green PR.
