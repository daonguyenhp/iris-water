# Data Collection Board — Wave 2

Launched: 2026-12-04 14:35 UTC+7 (per user request). Tracker only — this task does **not** download.
Canonical root: `.worktrees/overflow`. No CAPTCHA bypass. Collectors in-flight below.

| Task | Scope | Expected output dir(s) | Log | Status |
|---|---|---|---|---|
| T-105 | Priority Downloader (KEEP list) | `datasets/overflow/raw/` (stagnant zips + Wikimedia) | `docs/overflow/logs/T-105.log` | **DONE** — 6 files / ~708.6 MB (3 stagnant zips + 3 Wikimedia WWTP JPG); BLOCKED=0 |
| T-105W | WWTP / aeration open images (CC/PD, ~20–40) | `datasets/overflow/raw/wwtp_open/` (+ `SOURCES.txt`) | `docs/overflow/logs/T-105W.log` | DONE → inventory closed under T-105X |
| T-105X | Finish usable downloads (WWTP + wetfloor + zip triage) | `wwtp_open/` · `wetfloor_open/` · stagnant zips | `docs/overflow/logs/T-105X.log` | **DONE** — wwtp **39** (disk reconcile; T-105X “45” superseded); wetfloor **150**; fJZUTl SKIP dup |
| T-105F | FloodCam / USGS gauge sample (≤200 frames / ≤500MB) | `datasets/overflow/raw/floodcam_sample/` (+ `SOURCES.txt`) | `docs/overflow/logs/T-105F.log` | DONE (68 JPG demo) |
| T-105S | Wet-floor / puddle open sample (50–300 imgs; no Mendeley captcha) | `datasets/overflow/raw/wetfloor_open/` | `docs/overflow/logs/T-105S.log` | DONE (150 imgs + YOLO + CC BY LICENSE; from valid local stagnant zip) |
| T-105R | Small water-seg sample (ROSEBUD / MaSTr / WaterScenes subset ≤300MB) | `datasets/overflow/raw/water_seg_sample/` | `docs/overflow/logs/T-105R.log` | DONE (MaSTr1325 24.8 MB, CC BY 4.0, LICENSE.md) |
| T-105V | Public level-change proxy videos (2–5 clips) + ~1fps frames | `datasets/overflow/raw/level_videos/` · `datasets/overflow/raw/level_video_frames/` | `docs/overflow/logs/T-105V.log` | **DONE** — 3 clips / 46 frames @1fps; `needs_ruler_annotation=true`; no true ruler GT |
| T-207 | Synthetic waterlines (`synthetic=true` sidecars; not official test) | `datasets/overflow/synthetic/levels/` · script `scripts/overflow_gen_synthetic_levels.py` | `docs/overflow/logs/T-207.log` | DONE — 54 imgs / 54 sidecars |
| T-108 | PROXY dual annotation (heuristic A/B + reconcile; not ruler) | `datasets/overflow/annotations/level_frames_*.json` | `docs/overflow/logs/T-108.log` | **DONE (PROXY)** — 46 frames; agree=6 conflict=37 missing=3; `needs_ruler=true`; NOT official DoD |

## Wave 2 — what we have (inventory)

| Asset | Path | Count / size | GT / notes |
|---|---|---|---|
| Priority KEEP (T-105) | `raw/` stagnant zips + Wikimedia | 6 files / ~708.6 MB | no level GT |
| WWTP open (T-105W/X) | `raw/wwtp_open/` | **39** imgs / 59.1 MB + SOURCES | canonical disk count; T-105X “45” was wrong |
| Wet-floor (T-105S) | `raw/wetfloor_open/` | 150 imgs + YOLO | puddle/wet; not ruler |
| Water-seg (T-105R) | `raw/water_seg_sample/` | MaSTr1325 24.8 MB | seg masks; not ruler |
| Level videos (T-105V) | `raw/level_videos/` + `level_video_frames/` | **3 clips / 46 frames** | `needs_ruler_annotation=true` |
| Synthetic levels (T-207) | `synthetic/levels/` | 54 imgs + sidecars | synth only; NOT official MAE |
| FloodCam (T-105F) | `raw/floodcam_sample/` | see log / board row | in-flight or sample |

## Notes

- **T-105 DONE** (Priority Downloader): 6 KEEP files / ~708.6 MB = 3 stagnant zips + 3 Wikimedia WWTP JPG. Overlaps wave2: T-105S extracted wetfloor_open from a valid stagnant zip; T-105W may reuse Wikimedia WWTP stills — do not re-download duplicates.
- **T-105X DONE** (reconciled): `wwtp_open/` **39** JPG/JPEG on disk (59,146,142 B) + SOURCES — matches T-105W; prior “45” was overstated. Wetfloor **150**; stagnant 2 OK / `fJZUTl` SKIP near-dup. No captcha bypass.
- **T-105V DONE**: 3 clips / 46 frames; `needs_ruler_annotation=true`; `true_level_gt_exists=false`.
- **T-108 DONE (PROXY)**: dual heuristic A/B on 46 frames → `annotations/level_frames_gt.json`; agree=6 / conflict=37 / missing=3; every frame `needs_ruler=true`. PROXY ≠ official dual-annotator ruler GT.
- **DoD real MAE BLOCKED** until user supplies COLLECT_GUIDE ruler clips **or** Zenodo open-channel GT (4GB+ deferred). Synth MAE only (T-312) — NOT official.
- Update this board when each collector closes (DONE / PARTIAL / BLOCKED + count).
