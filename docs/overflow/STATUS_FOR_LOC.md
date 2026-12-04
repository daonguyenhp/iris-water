# Overflow — STATUS for Lộc (2026-12-04)

**Branch:** `feat/overflow-detector` · **Root:** `.worktrees/overflow` · **DoD:** **NOT MET**  
**Commit:** **pending** — awaiting your yes/no (no push).

## Done (engineering)

- Backend classical PRIMARY + monitor/API/SQLite; tests green (T-411; T-702 7/7; T-408b).
- UI overflow panel + calib wizard (T-5xx); UX residuals (T-512).
- Synth waterline MAE_% **0.3118** (n=54, T-312) — smoke only; **plant MAE = CHƯA ĐO**.
- **T-705:** synth/demo cross→`alarm_overflow` **2.25–2.30 s**; plant sensitivity **CHƯA ĐO**.
- **T-706:** fail-safe **8/8**, `normal_under_fault=0`.
- **T-707:** offline packaging OK; NEW deps=0; lazy utils/api.
- **T-704c:** FA/h **0.0** @ ORB-stable VP2 `[0,108)`; normal=**99.5%** (597/600); A3 **PARTIAL → closer** (not plant).
- Docs/media pack + honest REPORT/metrics (T-601…606).

## Data inventory (wave 2)

| Asset | Have | GT? |
|---|---|---|
| KEEP / WWTP / wetfloor / MaSTr / FloodCam | 6/~709 MB; 39; 150; 24.8 MB; sample | no ruler |
| Level videos (T-105V) | **3 clips / 46 frames** | `needs_ruler=true` |
| Synth levels (T-207) | 54 | synthetic only |
| T-108 PROXY ann | agree 6 / conflict 37 / missing 3 | **≠** dual-annotator ruler GT |

## DoD scorecard

**4 PASS / 10 PARTIAL / 2 FAIL / 2 CHƯA ĐO** — `DOD_CHECKLIST.md` (post–T-704c; totals unchanged).  
PASS: A4, B1, B2, M2. FAIL: D2, D4. CHƯA ĐO: **A1 (plant MAE)**, D3.  
PARTIAL: A2/A3/A5, F1/F2, B3, D1, S1, M1, R1 — A3 **closer** via T-704c (still not plant).

## Blockers

1. **Hard:** ruler-verified GT (COLLECT_GUIDE or Zenodo) — no official real MAE / plant sensitivity / real test set.
2. Soft: plant multi-hour locked-normal soak for durable FA/h; optional foam live (T-701).

## Ask Lộc

**Commit now? yes / no** — docs+code staged-ready on worktree; **DoD still open**; no push until you say.  
If yes: commit on `feat/overflow-detector` only. Next still needs your ruler clips.
