# Overflow State

**Canonical root:** `f:\04_Hcmut\261\261_Đồ án Đa ngành AIOT\hcmut_aiiot\.worktrees\overflow` (`D-ROOT` LOCKED)

- Phase: **post-T-709 commits** — wave **T-704b / T-705 / T-707**; T-108 PROXY DONE
- Cập nhật: 2026-12-04 16:20 UTC+7
- Branch: `feat/overflow-detector` — primary `feat/debris-detector` untouched
- Ask: **commits done (T-709)** — no push; review `c9297b7` / `ea6f9a3` (+0a7cf23 docs)
- Note (T-709): **DONE** — overflow allowlist committed on worktree only; excluded raw/synthetic/runtime/`_t*` helpers/secrets/weights.
- Note: Tests → primary `Project-monitoring-model\.venv` + cwd worktree; vision/utils/api `__init__` lazy (`D-VENV`, `D-VISION-INIT`, `D-LAZY-PKG`).
- Note (T-704c): **DONE (PARTIAL → closer)** — self-ref ORB + stable VP2 `[0,108)`; **600** fr / **0.125 h**; FA **0.0 /h**; normal=**99.5%**; unk+calib=**0.005**; `T-704c.log`. A3 not plant.
- Note (T-704b): **DONE (PARTIAL)** — calibrated strip; stills 5/7; same FA/normal on stable segment; `T-704b.log`.
- Note (T-704): **DONE (PARTIAL)** — default-strip soak 2400 fr / 0.5 h → 0.0 /h but unk=1701+calib=699; not fair SPEC.
- Note (T-707): **DONE** — offline imports 13/13; analyze OK; units 12/12; NEW deps=0; `T-707.log`. Import TypeError → lazy utils/api (`D-LAZY-PKG`).
- Note (T-312): Classical hybrid — synth MAE_% **7.6745 → 0.3118** (54/54; NOT official); units 6/6; `T-312.log`.
- Note (T-105*): Wave2 inventory closed — KEEP 6/~708.6 MB; WWTP 39 imgs; wetfloor 150; MaSTr 24.8 MB; level 3 clips/46 frames (`needs_ruler_annotation=true`).
- Note (T-108): PROXY dual ann 46 frames → `annotations/level_frames_gt.json` (agree 6 / conflict 37 / missing 3); **NOT ruler-verified**; cannot close official DoD MAE alone.
- Note (T-207): 54 synthetic levels (`synthetic=true`; NOT official).
- Note (T-708): **DoD NOT MET** — `DOD_CHECKLIST.md` (A3 PARTIAL→closer via T-704c; not plant; A1 CHƯA ĐO).
- Note (DoD): **BLOCKED on ruler GT** — PROXY T-108 ≠ official dual-annotator ruler GT; plant MAE **CHƯA ĐO**; plant FA soak still open.
- Note (T-601…606): Docs/media pack DONE. Latency≈23.5 ms post-T-312; T-704c FA measured PARTIAL→closer.

## Wave 2 inventory (have)

| Asset | Have |
|---|---|
| T-105 KEEP | 6 / ~708.6 MB |
| T-105W WWTP | 39 imgs / 59,146,142 B |
| T-105S wetfloor | 150 imgs |
| T-105R water-seg | MaSTr 24.8 MB |
| T-105V level videos | **3 clips / 46 frames**; needs_ruler_annotation=true |
| T-207 synthetic | 54 + sidecars (NOT official) |

## Tasks

| Task | Trạng thái |
|---|---|
| T-000…T-005 | DONE |
| T-101…T-104, T-104b | DONE |
| T-105, T-105R/S/W/V | DONE — wave2 inventory closed |
| T-105F | IN_FLIGHT — see board |
| T-106, T-107 | DONE |
| T-108 | **DONE (PROXY)** — dual heuristic on 46 frames; `needs_ruler=true`; NOT official DoD |
| T-207 | DONE — 54 synthetic (NOT official) |
| T-301, T-304…T-308, T-312 | DONE — classical PRIMARY |
| T-402…T-411 | DONE — store / rules / API |
| T-501…T-510, T-513 | DONE — UX + panel |
| T-601…T-606 | DONE — docs/media |
| T-701 | PARTIAL — diff gate PASS; foam live CHƯA CHẠY |
| T-702 | DONE — API smoke 7/7 |
| T-704 | **DONE (PARTIAL)** — default-strip soak 0 alert/0.5h; unk=1701+calib=699 |
| T-704b | **DONE (PARTIAL)** — calibrated strip; FA/h=0.0; normal=99.5%; unk+calib=0.005; A3 not plant |
| T-704c | **DONE (PARTIAL → closer)** — ORB-stable VP2; FA/h=0.0; normal=99.5%; A3 not plant |
| T-705 | DONE — synth/demo cross→alarm (2.25–2.30s); real plant CHƯA ĐO |
| T-706 | DONE — failsafe 8/8 |
| T-707 | DONE — offline packaging: imports 13/13; analyze OK; NEW deps=0 |
| T-708 | DONE — checklist written; **mission DoD NOT MET** |
| T-709 | **DONE** — commits on `feat/overflow-detector` only; no push |

## Method / quality gate

- PRIMARY: `classical` (T-301/T-312) — ~23.5 ms/frame; synth MAE_% **0.3118** (regression only; NOT official)
- Real MAE / labeled sensitivity: **CHƯA ĐO** — **blocked on ruler GT**
- False-alarm/hour: **PARTIAL → closer** (T-704c **0.0 /h**, normal=99.5% on ORB-stable VP2; **not** plant acceptance)
- Mission §10 DoD: **NOT MET** — see `docs/overflow/DOD_CHECKLIST.md`
- Segmentation B: **deferred** (`D-METHOD-A`)

## Git worktree

- Full checkout on `feat/overflow-detector` at canonical root.
- Code: `src/vision/overflow_*.py`; logs: `docs/overflow/logs/`.
- Commit/push: **ask pending** — không commit cho đến khi Lộc OK.

## Locked decisions

- `D-ROOT` / `D-GIT-WT`: LOCKED — canonical = `.worktrees\overflow` only.
- `D-METHOD-A`: LOCKED — classical PRIMARY; seg B deferred.
- `D-VENV` / `D-VISION-INIT` / `D-LAZY-PKG`: LOCKED — primary `.venv`; lazy vision/utils/api `__init__`.

## Next (this wave)

1. True ruler GT — COLLECT_GUIDE user clips or Zenodo (T-108 PROXY ≠ DoD).
2. Plant multi-hour locked-normal FA soak (A3 SPEC); real MAE blocked on ruler GT.
3. Hold commit until explicit ask approval.
