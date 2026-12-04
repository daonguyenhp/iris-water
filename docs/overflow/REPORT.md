# Overflow Detector — Phase 1 Report (T-605)

**Canonical root:** `.worktrees/overflow` · **Branch:** `feat/overflow-detector` · **Date:** 2026-12-04  
**Method PRIMARY:** classical strip waterline (`D-METHOD-A`)

## What works (evidence)

| Area | Status | Evidence |
|---|---|---|
| Classical waterline (Baseline A) | DONE | T-301: 6/6 tests; mean latency **~18.5 ms** |
| Synthetic classical MAE (smoke) | DONE | T-312: n=54; MAE_%=**0.3118** (was T-309s **7.6745**); MAE_px=**2.29** (was **58**); latency **~23.5 ms** — synthetic only, **NOT official** |
| Fail-safe under fault | DONE (unit) | T-706: **0** `normal` under injected fault |
| Calib math, temporal, rules, health, drift, floor, overlay | DONE | T-304…T-410 unit logs |
| Monitor thread + events + API | DONE | T-407…T-409 |
| Frontend panel + calib wizard | DONE (partial gaps) | T-5xx; `node --check` PASS |
| Docs media demo | DONE | `docs/overflow/media/` before/after + `demo.mp4` |

## Honest gaps — CHƯA ĐO / PARTIAL

| Acceptance / metric | Status | Why |
|---|---|---|
| Real-level MAE ≤ 5% | **CHƯA ĐO** | No GT labels on local_frames / plant video |
| Overflow sensitivity 100% | **PARTIAL** (synth/demo) / plant **CHƯA ĐO** | T-705: cross→`alarm_overflow` **~2.25–2.30 s** within confirm_sec+3s budget; **NOT real plant**. A2 plant still unlabeled. |
| False overflow ≤ 1/hour | **PARTIAL** | T-704: **0.0 /h** / 0.5 h (fault-dominated default strip). T-704b calibrated+ORB-stable: **0.0 /h** / 0.125 h; normal=**99.5%**, unk+calib=**0.005** — **not** plant acceptance |
| Full E2E FPS soak with overlay | **PARTIAL** | T-704 VP2 mean **~183.7 ms/frame**, livephoto **~44.8 ms** (≫1 FPS); classical-alone still ~18.5–23.5 ms |
| Segmentation method B | Deferred | No flip without MAE evidence (`D-METHOD-A`) |
| Keep-list bulk datasets (T-105) | PARTIAL | Captcha / incomplete zips — see T-105.log |

T-312 synthetic MAE_% **0.3118** (n=54; was T-309s **7.6745**) is **smoke only / NOT official** — not field accuracy and not SPEC acceptance. Real-level MAE remains **CHƯA ĐO**.

### T-704 false-alarm soak (presumed-normal, REAL counts)

- Script: `scripts/overflow_false_alarm_soak.py` · log: `docs/overflow/logs/T-704.log`
- Coverage: **2400** video frames · **1800.0 s (0.5 h)** (looped VP2 + livephoto; demo excluded; stills separate)
- Alert enters: `alarm_overflow=0`, `alarm_low=0`, `warn=0` → **0.0 /h** each
- Fault (not FA): `unknown=1701`, `calibration_lost=699` (probe: low_confidence / strip_occluded)
- Caveat: default strip + first-frame ref → most frames never reach measurable `normal`; **0 /h ≠ SPEC plant acceptance**

### T-704b calibrated strip soak (REAL counts)

- Script: `scripts/overflow_false_alarm_soak_t704b.py` · log: `T-704b.log` · results: `T-704b-results.json`
- Calib (waterline search on `local_frames`): strip ROI **[0.50,0.64]×[0.30,0.80]**; lines oy/wy/ly=**0.10/0.28/0.82** → level≈**65%** → **5/7** stills `normal` (conf≥0.60)
- Soak: VP2 ORB-stable **[0,108)** looped · **600** fr · **450 s (0.125 h)** · wall **~88 s**; alert enters **0/0/0** → **FA/h=0.0**
- Status: `normal=597` (**99.5%**), `unknown=3` (startup `awaiting_recovery`), `calibration_lost=0` → **unknown+calib_lost fraction=0.005**
- Prior bad T-704b attempt (full-clip loop past scene cut): normal=20%, unk+calib=0.80 — superseded by this log
- Caveat: short soak on single-clip stable pose; SPEC ≤1/h still **PARTIAL** vs plant

## Demo media (illustrative)

- `media/before.jpg` / `after.jpg` — local frame ± `draw_overflow_overlay` (warn).
- `media/demo.mp4` — 15 s synthetic rise: normal → warn → alarm → unknown vignette.
- Overlay levels in the demo are **scripted for visualization**, not measured plant levels.

## Fail-safe claim (code-backed, not field-proven)

T-706: under injected fault, **0** frames classified `normal` (map to `unknown` / `calibration_lost`).  
T-704: **0** alert enters but fault-dominated (default strip). T-704b calibrated+ORB-stable: FA/h=**0.0**, normal=**99.5%** — still **not** plant SPEC close.

## Next measurements required

1. Label waterline / level_pct on held-out frames → compute real MAE.  
2. Labeled plant overflow clip → real sensitivity (close A2).  
3. Operator-reviewed soak with per-camera calibrated strip (not default) → durable FA/h.  
4. Optional: live-camera E2E latency under fixed plant mount.
