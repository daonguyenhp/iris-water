# Overflow Code Map

## Current artifacts

- `docs/overflow/SPEC.md` — runtime, event, API, and acceptance contracts.
- `docs/overflow/FAILURE_MODES.md` — fail-safe analysis and mitigations.
- `docs/overflow/DECISIONS.md` — locked technical and workflow decisions.
- `docs/overflow/STATE.md` — phase and task status.
- `docs/overflow/JOURNAL.md` — append-only task history.
- `docs/overflow/DIAGRAMS.md` — Mermaid L0–L5 + calib flow (T-603).
- `docs/overflow/REPORT.md` — Phase 1 honest report (T-605).
- `docs/overflow/OPERATOR_GUIDE.md` — calib / thresholds / unknown (T-606).
- `docs/overflow/media/` — before/after, demo.mp4, metrics placeholders (T-601/602/604).
- `scripts/overflow_make_docs_media.py` — regenerate media locally.

## Phase 1 targets

- `configs/overflow.yaml` — runtime defaults defined by the specification.
- `src/vision/` — overflow calibration, waterline measurement, and state logic.
- `scripts/` — local inference and evaluation entry points.
- `tests/assets/overflow/` — deterministic test fixtures.
- `datasets/overflow/raw/` and `models/overflow/` — ignored local data and large weights.

## Frontend hooks (T-5xx)

- `frontend/index.html` — after `#tab-view-overview` split grid: `#overflow-panel`; sibling `#overflow-calib-route` wizard.
- `frontend/styles.css` — append-only block starting `OVERFLOW / WATER LEVEL PANEL (T-5xx)`.
- `frontend/app.js` — `bindOverflowPanel()` after `bindFoamMonitor()` in `initDashboard`; functions appended before `initDashboard`.
- APIs: `GET/POST /api/vision/overflow/{status,calibration,monitor,image,overlay}`.
