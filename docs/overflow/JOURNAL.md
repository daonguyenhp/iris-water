# Overflow Journal

> Nhật ký append-only: chỉ thêm mục mới, không sửa hoặc xóa mục đã có.

## [T-709] Commit Manager — 2026-12-04 16:20 UTC+7
- Trạng thái: DONE
- Làm gì: Commit overflow worktree `feat/overflow-detector` only (no push/force/amend; primary debris untouched).
- Commits: `c9297b7` core+tests (41 files); `ea6f9a3` API/UI/lazy hooks (8 files); docs+scripts in following commit.
- Excluded: `datasets/overflow/raw/**` (large), `datasets/overflow/synthetic/**`, `data/overflow/**` runtime, `scripts/_t105v_*` / `_t108_*`, secrets/.env, weights.
- Kết quả: staged allowlist only; gitignore keeps raw/weights out and un-ignores `docs/overflow/logs/*`.
- Việc kế tiếp: Lộc review hashes; push only khi được yêu cầu.

## [DOC] T-704c DOD/STATUS refresh — 2026-12-04 16:16 UTC+7
- Trạng thái: DONE (docs only)
- Làm gì: Refresh `DOD_CHECKLIST.md` + `STATUS_FOR_LOC.md` sau T-704c; scorecard honest; re-ask commit.
- File tạo/sửa: `docs/overflow/DOD_CHECKLIST.md`, `docs/overflow/STATUS_FOR_LOC.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: A3 **PARTIAL → closer** (FA/h=0.0; normal=99.5% stable VP2); A1 plant MAE **CHƯA ĐO**; scorecard **4/10/2/2** unchanged; commit **pending**.
- Quyết định & lý do: Không nâng A3→PASS; không biến synth MAE thành official; DoD NOT MET.
- Việc kế tiếp / blocker: Lộc yes/no commit; plant FA soak + ruler GT.

## [T-704b] Calibrated strip FA soak (re-run) — 2026-12-04 15:42 UTC+7
- Trạng thái: DONE (PARTIAL)
- Làm gì: Định strip thật trên `local_frames` (search waterline) + lines → mostly `normal`@min_conf; soak VP2 ORB-stable `[0,108)`; ghi T-704b + cập nhật REPORT/DOD A3 (kèm số T-704).
- File tạo/sửa: `scripts/overflow_false_alarm_soak_t704b.py`, `T-704b.log`, `T-704b-results.json`, `data/overflow/calibrations/soak-t704b-vp2.json`, REPORT, DOD A3, metrics, STATE, JOURNAL
- Kết quả/số liệu: stills **5/7** normal≥0.60; soak **600** fr / **0.125 h**; FA enters **0/0/0** → **0.0 /h**; normal=**597 (99.5%)**; unknown=**3**; calib_lost=**0**; unk+calib frac=**0.005**. T-704 prior: **0.0 /h** / 0.5 h nhưng unk=1701+calib=699.
- Quyết định & lý do: Default-strip T-704 không fair; strip+lines đúng + không loop quá scene-cut mới đo được FA có nghĩa. A3 vẫn PARTIAL (chưa plant).
- Việc kế tiếp / blocker: Plant multi-hour locked-normal soak; ruler GT cho MAE.

## [DOC] T-704c STATUS/STATE sync — 2026-12-04 15:41 UTC+7
- Trạng thái: DONE (docs only)
- Làm gì: Đồng bộ `STATUS_FOR_LOC.md` + `STATE.md` với T-704c; re-ask commit.
- File tạo/sửa: `docs/overflow/STATUS_FOR_LOC.md`, `docs/overflow/STATE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: FA/h=**0.0**; normal=**99.5%** ORB-stable VP2 `[0,108)`; A3 **PARTIAL** (not plant); STATUS ≤40 lines.
- Quyết định & lý do: Docs-only; no code; DoD still NOT MET.
- Việc kế tiếp / blocker: Commit yes/no từ Lộc; plant FA soak + ruler GT.

## [T-704c] FA soak VP2 self-ref ORB — 2026-12-04 15:40 UTC+7
- Trạng thái: DONE (PARTIAL)
- Làm gì: Save first VP2 frame → `reference_t704c.jpg` + ORB npz; strip [0.55,0.65]×[0.30,0.65]; loop ORB-stable [0,108) only; drift enabled.
- File tạo/sửa: `scripts/overflow_false_alarm_soak_t704c.py`, `T-704c.log`, `T-704c-results.json`, REPORT, DOD A3, reference assets
- Kết quả/số liệu: **600** fr / **450 s (0.125 h)**; FA enters **0/0/0** → **0.0 /h**; normal=**597 (99.5%)**; unk+calib=**0.005** (3× awaiting_recovery); calib_lost=0
- Quyết định & lý do: T-704b 0.80 fault was scene-cut past frame 109, not missing ref; proper self-ref + stable segment raises normal without relaxing max_drift.
- Việc kế tiếp / blocker: Plant multi-hour locked-normal soak; A3 SPEC still not closed.

## [T-704b] Known-good VP strip soak — 2026-12-04 15:40 UTC+7
- Trạng thái: DONE (PARTIAL)
- Làm gì: FA soak với strip search-best `[0.55,0.65]×[0.3,0.65]` trên VP2/`local_frames`; lines `0.22/0.34/0.65` (bracket strip → WL maps normal). Short ≤600 fr.
- File tạo/sửa: `docs/overflow/logs/T-704b.log`, `T-704b-results.json`, REPORT, JOURNAL
- Kết quả/số liệu: stills **5/7 normal**; VP2 **600** fr / **450 s (0.125 h)** / wall **~73 s**; FA overflow/low/warn=**0/0/0** → **FA/h=0.0**; normal=**20%**, unknown+calib_lost=**0.80** (ORB).
- Quyết định & lý do: Strip tốt hơn heuristic cũ; ORB drift vẫn chiếm full-loop soak → SPEC ≤1/h chưa đóng (see T-704c for stable-segment fix).
- Việc kế tiếp / blocker: T-704c reference + stable segment; plant calib.

## [T-704] False-alarm soak EXTEND — 2026-12-04 15:28 UTC+7
- Trạng thái: DONE (PARTIAL) — **supersedes** 15:26 counts
- Làm gì: Resume/re-run `overflow_false_alarm_soak.py` target_sec=**900**/clip → VIDEO aggregate 2 clips; stills riêng; demo excluded.
- File tạo/sửa: `scripts/overflow_false_alarm_soak.py`, `docs/overflow/logs/T-704.log`, `T-704-results.json`, REPORT/metrics/STATE/JOURNAL
- Kết quả/số liệu: VIDEO **2400** frames / **1800.0 s (0.5 h)**; alert enters overflow/low/warn=**0/0/0** → **false_overflow_per_hour=0.0**; fault_frames=**2400** (unknown 1701 + calib_lost 699); wall **281.6 s**. Probe: VP2 `low_confidence`; livephoto `strip_occluded`. Stills 38 frames not in FA/h aggregate.
- Quyết định & lý do: Số đo thật; unknown ≠ FA; SPEC ≤1/h **not** plant-closed (fault-dominated default strip).
- Việc kế tiếp / blocker: Per-cam strip + locked-normal soak; MAE chờ ruler GT.

## [T-704] False-alarm soak — 2026-12-04 15:26 UTC+7
- Trạng thái: SUPERSEDED by 15:28 extend
- Làm gì: Chạy OverflowMonitor + rules trên footage presumed-normal (`local_frames`, `level_video_frames` tank, loop `Video Project 2` + `01_livephoto_water_tank`); default calib strip; loại `local_docs_demo`.
- Kết quả/số liệu (old): frames=**1192**; processed=**903.5 s** (0.251 h); enters=**0/0/0** → **0.0 /h**; unknown=**916**, calibration_lost=**276**
- Quyết định & lý do: Giữ entry; canonical = 15:28 / `T-704.log`.

## [DOC] D-LAZY-PKG — 2026-12-04 15:26 UTC+7
- Trạng thái: DONE (docs only)
- Làm gì: Ghi `D-LAZY-PKG` (lazy `src/utils` + `src/api` `__init__`, shared hooks với `D-VISION-INIT`) vào DECISIONS; STATE một dòng.
- File tạo/sửa: `docs/overflow/DECISIONS.md`, `docs/overflow/STATE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Không đổi code.
- Quyết định & lý do: T-707-import-fix — không revert lazy pkg init without evidence.
- Việc kế tiếp / blocker: Không.

## [T-707] Import TypeError fix — 2026-12-04 15:26 UTC+7
- Trạng thái: DONE (PASS)
- Làm gì: Sửa `TypeError: function() argument 'code' must be code, not str` khi import `overflow_monitor` / `overflow_routes` dưới offline socket patch.
- Root cause: `src.utils.__init__` / `src.api.__init__` eager → torch/asyncio/fastapi → `ssl` với `socket.socket` bị thay bằng function.
- File tạo/sửa: `src/utils/__init__.py` (lazy), `src/api/__init__.py` (lazy + `_prime_ssl`), `docs/overflow/logs/T-707-import-fix.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: offline import **13/13 OK**; `test_overflow_monitor` + `test_overflow_api` **11 passed**.
- Quyết định & lý do: Giống D-VISION-INIT — lazy package init; không đụng foam/debris; không push.
- Việc kế tiếp / blocker: Không.

## [T-707] Offline Packaging Checker — 2026-12-04 15:25 UTC+7
- Trạng thái: DONE (PASS)
- Làm gì: Fix analyze path `AttributeError: LevelEngineResult has no attribute get` → dùng dataclass fields / `asdict` / `to_dict`; verify import 13 overflow modules + minimal analyze offline.
- File tạo/sửa: `scripts/overflow_offline_check.py`, `docs/overflow/logs/T-707.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: imports **13/13 OK**; analyze status=normal level_pct=62.5; units **12/12 PASS**; **NEW deps=0**.
- Quyết định & lý do: Không sửa `requirements.txt`; không push; không gọi net.
- Việc kế tiếp / blocker: Không.

## [T-705] Docs sync DoD A2 PARTIAL — 2026-12-04 15:22 UTC+7
- Trạng thái: DONE (docs only)
- Làm gì: Đồng bộ REPORT / media/metrics / DOD_CHECKLIST / JOURNAL với T-705.
- File tạo/sửa: `docs/overflow/REPORT.md`, `docs/overflow/media/metrics.md`, `docs/overflow/DOD_CHECKLIST.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: A2 **PARTIAL** — synth/demo cross→alarm **2.25–2.30 s** within confirm+3s; plant sensitivity **CHƯA ĐO**. Scorecard **4 PASS / 9 PARTIAL / 2 FAIL / 3 CHƯA ĐO**.
- Quyết định & lý do: Không claim A2 plant 100%; chỉ ghi timing synthetic/demo đã đo.
- Việc kế tiếp / blocker: Clip tràn nhà máy có nhãn.

## [T-108] DoD D2 vs PROXY — 2026-12-04 15:22 UTC+7
- Trạng thái: DONE (docs) — PROXY recorded; DoD D2 remains **FAIL**
- Làm gì: Cập nhật `DOD_CHECKLIST` D2 với số T-108 PROXY; khẳng định dual-annotator không PASS trước ruler GT.
- File tạo/sửa: `docs/overflow/DOD_CHECKLIST.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: 46 frames; agree=6 conflict=37 missing=3; `needs_ruler=true`; `true_level_gt_exists=false`.
- Quyết định & lý do: PROXY ≠ official dual-annotator; D2 = **FAIL/PARTIAL** until ruler GT (COLLECT_GUIDE / Zenodo).
- Việc kế tiếp / blocker: Ruler GT trước khi claim D2 / A1.

## [T-707] Offline Packaging Checker — 2026-12-04 15:22 UTC+7
- Trạng thái: DONE (PASS)
- Làm gì: Verify import mọi `overflow_*` + `overflow_routes` offline; minimal analyze (waterline→level); unit waterline+level; quét deps vs `requirements.txt`.
- File tạo/sửa: `docs/overflow/logs/T-707.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: imports **13/13 OK**; analyze status=normal level_pct=62.5; units **12/12 PASS**; **NEW deps=0** (cv2/numpy/yaml/fastapi/pydantic đã có).
- Quyết định & lý do: Không sửa `requirements.txt`; không push; offline = không gọi net. (Kickoff gán T-707=sensitivity là lệch — sensitivity = T-705.)
- Việc kế tiếp / blocker: Không.

## [T-705] Overflow sensitivity rising-level — 2026-12-04 15:21 UTC+7
- Trạng thái: DONE (synth/demo PASS) — real plant vẫn **CHƯA ĐO**
- Làm gì: Đo thời gian cross overflow_pct → `alarm_overflow` (confirm_sec-aware) trên synthetic ramp + `docs/overflow/media/demo.mp4` scripted levels.
- File tạo/sửa: `scripts/overflow_sensitivity_check.py`, `docs/overflow/logs/T-705.log`, `docs/overflow/logs/T-705-results.json`, `docs/overflow/REPORT.md`, `docs/overflow/media/metrics.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: confirm_sec=**2.250**; primary synthetic cross→alarm=**2.250 s** (frame 34→37); demo.mp4 scripted **2.300 s** (frame 108→131); demo@interval **2.250 s**; 3/3 detected; within budget confirm_sec+3. **LABEL: SYNTHETIC/DEMO — NOT real plant overflow.**
- Quyết định & lý do: Dùng media/demo sẵn có + synthetic; không claim A2 plant 100%. (Task id = T-705 per assignment; kickoff wave label T-707 sensitivity là lệch tên.)
- Việc kế tiếp / blocker: Cần clip tràn nhà máy có nhãn để đóng A2 thật.

## [T-108] PROXY dual annotation — 2026-12-04 15:21 UTC+7
- Trạng thái: DONE (PROXY only)
- Làm gì: Dual heuristic Agent A/B trên `level_video_frames` → reconcile JSON; mọi frame `needs_ruler=true`.
- File tạo/sửa: `scripts/_t108_proxy_dual_annotate.py`, `datasets/overflow/annotations/level_frames_{pass_a,pass_b,gt}.json`, `docs/overflow/logs/T-108.log`, STATE/JOURNAL/board
- Kết quả/số liệu: n=46; agree=6 conflict=37 missing=3; `true_level_gt_exists=false`; PROXY ≠ official DoD MAE.
- Quyết định & lý do: Heuristic dual-pass chỉ proxy; vẫn cần ruler GT thật.
- Việc kế tiếp / blocker: COLLECT_GUIDE / Zenodo ruler; không push.

## [kickoff] post-T-708 wave T-704/705/707/108 — 2026-12-04 15:19 UTC+7
- Trạng thái: LAUNCHING (docs only; no code)
- Làm gì: Chốt phase continuing sau T-708; mở wave T-704 (real MAE), T-705 (false-alarm), T-707 (overflow sensitivity), T-108 (ruler GT / Zenodo).
- File tạo/sửa: `docs/overflow/STATE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: DoD vẫn **NOT MET**; hard block = **ruler GT** (COLLECT_GUIDE hoặc Zenodo). Synth MAE_% 0.3118 ≠ acceptance.
- Quyết định & lý do: Không claim DoD; **ask pending commit** — chờ Lộc trước khi commit/push.
- Việc kế tiếp / blocker: T-108 GT trước; rồi đo T-704/705/707 trên dữ liệu thật.

## [reconcile] wwtp_open count — 2026-12-04 15:07 UTC+7
- Trạng thái: DONE (docs only; no download)
- Làm gì: Đếm file ảnh thật trong `raw/wwtp_open/`; chốt 1 số canonical trên board.
- Kết quả/số liệu: **39** JPG/JPEG / **59,146,142** B on disk. T-105W=39 đúng; T-105X “45” sai → superseded.
- Quyết định & lý do: Canonical = disk count, không dùng claim log cũ.

## [T-105W] WWTP open finalize — 2026-12-04 15:06 UTC+7
- Trạng thái: DONE
- Làm gì: Thu ảnh WWTP/aeration CC/PD từ Wikimedia Commons → `raw/wwtp_open/`; SOURCES sidecar; trim diagram/dup; log thật.
- File tạo/sửa: `datasets/overflow/raw/wwtp_open/` (39 imgs + `SOURCES.txt` + `_t105w_final.json`), `docs/overflow/logs/T-105W.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: **39** ảnh / **59,146,142** B; meta license 39/39 (PD 11, BY-SA4 9, CC0 6, BY-SA2 6, BY2 4, BY-SA3 3). 429 sớm → retry chậm. Manual còn: Scarborough OGL×3 (URL trong log).
- Quyết định & lý do: Cap ~20–40; không bypass CAPTCHA; không push.
- Việc kế tiếp / blocker: Optional manual Scarborough; không storm Commons thêm.

## [T-105X] Finish usable downloads — 2026-12-04 15:04 UTC+7
- Trạng thái: DONE
- Làm gì: Đảm bảo WWTP Commons thực sự lưu vào `raw/wwtp_open/` + SOURCES; triage 3 zip Mendeley; xác nhận wetfloor sample.
- File tạo/sửa: `datasets/overflow/raw/wwtp_open/` (39 imgs + SOURCES), `docs/overflow/logs/T-105X.log`, board, `DATA_SOURCES.md`, `JOURNAL.md`
- Kết quả/số liệu: Commons pool 120 → **45** saved / 62,697,836 B; wetfloor **150**+labels; stagnant 2 OK; `*-fJZUTl.zip` SKIP (near-dup Dataset_1, left). No captcha bypass.
- Quyết định & lý do: Cap gần 40 do Wikimedia 429; không xóa fJZUTl.
- Việc kế tiếp / blocker: Không.

## [T-708] Final Reviewer vs DoD §10 — 2026-12-04 14:55 UTC+7
- Trạng thái: DONE (review) — **mission DoD NOT MET**
- Làm gì: Đối chiếu mọi mục mission §10 với STATE/REPORT + logs T-301, T-309s, T-312, T-701, T-706, T-702, T-411 (+ T-408b, T-5xx, T-512, T-105V).
- File tạo/sửa: `docs/overflow/DOD_CHECKLIST.md`, `docs/overflow/STATE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Scorecard **4 PASS / 8 PARTIAL / 1 FAIL / 5 CHƯA ĐO**. PASS: fail-safe 0-normal (T-706), unit+py_compile (T-411+), API 7/7 (T-702), JOURNAL/STATE. CHƯA ĐO cứng: real MAE, sensitivity tràn thật, false-alarm/hour, dual-annotator GT, leak check. FAIL: official test set không chỉ dữ liệu thật (MAE chỉ synthetic). Synth MAE_% 0.3118 (T-312) ≠ acceptance.
- Quyết định & lý do: Không claim done khi gap acceptance còn; không push.
- Việc kế tiếp / blocker: User quay/annotate clip thước theo COLLECT_GUIDE (hoặc Zenodo GT); đo MAE/sensitivity/false-alarm; optional E2E FPS soak + pytest foam live.

## [T-605/T-604] REPORT+metrics T-312 numbers — 2026-12-04 14:54 UTC+7
- Docs only: REPORT.md + media/metrics.md ← T-312 synthetic MAE_% **7.6745→0.3118** / MAE_px **58→2.29** / n=54; still **NOT official**; real MAE **CHƯA ĐO**.

## [T-105V] Board/STATE closeout — 2026-12-04 14:53 UTC+7
- Trạng thái: DONE
- Làm gì: Đóng T-105V trên board+STATE; Wave2 inventory table; không tải thêm.
- Kết quả: 3 clips / 46 frames; `needs_ruler_annotation=true`.
- Blocker DoD: real MAE chờ COLLECT_GUIDE clips (user) hoặc Zenodo GT.

## [T-312] Iterate classical waterline MAE — 2026-12-04 14:53 UTC+7
- Trạng thái: DONE
- Làm gì: Cải thiện classical strip — row-profile peaks + global partition + polarity + column refine; knobs `edge_margin`/`min_col_frac`; giữ fail-safe `waterline_not_found`.
- File tạo/sửa: `src/vision/overflow_waterline.py`, `src/vision/overflow_level.py`, `configs/overflow.yaml`, `docs/overflow/logs/T-312.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: synthetic 54/54; **BEFORE MAE_%=7.6745 → AFTER MAE_%=0.3118** (MAE_pixel 58.07→2.29); unit `test_overflow_waterline` **6/6 PASS**; mean_latency_ms≈23.5. NOT official. Real MAE **CHƯA ĐO**.
- Quyết định & lý do: Median per-column argmax bị texture seam; hybrid row score ổn định hơn trên synthetic regression.
- Việc kế tiếp / blocker: Cần GT thật để MAE official.

## [T-105V] Level proxy videos FIX — 2026-12-04 14:52 UTC+7
- Trạng thái: DONE (PARTIAL)
- Làm gì: Thay clip Commons Wivenhoe fail (HTTP 429); thử Arkabutla/Longtang → cũng 429; giữ 3 clip local; extract ~1fps (imencode, tránh Unicode imwrite fail).
- File tạo/sửa: `datasets/overflow/raw/level_videos/` (3 mp4), `level_video_frames/` (46 jpg), `docs/overflow/logs/T-105V.log`, board, `JOURNAL.md`
- Kết quả/số liệu: clips=3; frames=24+15+7=46; `true_level_gt_exists=false`; `needs_ruler_annotation=true`
- Quyết định & lý do: Không bypass captcha/429; reuse `data/videos/` + `docs/overflow/media/demo.mp4` đủ 2–5 clips.
- Việc kế tiếp / blocker: Commons CDN cooldown nếu cần thêm open Ogg/WebM; true ruler GT vẫn gap DoD.

## [T-702 FIX] uvicorn exit 4294967295 — 2026-12-04 14:52 UTC+7
- Trạng thái: DONE (NOT a crash)
- Làm gì: Chẩn đoán terminal 285281; re-smoke overflow routes bằng TestClient in-process (loopback Host+client); ghi lại T-702.log.
- File tạo/sửa: `docs/overflow/logs/T-702.log`, `docs/overflow/logs/_t702_fix_smoke.py`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Uvicorn đã startup OK; live HTTP 7/7 trước khi chết. `exit_code=4294967295` (=uint32 -1) = kill ngoài sau smoke (đúng JOURNAL T-702), không traceback/bind. TestClient **7/7 OK**. Không LISTEN :8000.
- Quyết định & lý do: Không cần restart; TestClient tránh port/camera. Auth cần client=127.0.0.1 khi smoke full `server:app`.
- Việc kế tiếp / blocker: Không.

## [T-105W] WWTP open images close — 2026-12-04 14:51 UTC+7
- Trạng thái: DONE (inventory close)
- Làm gì: Không tải thêm (retry shell exit 4294967295 / HTTP 429). Inventory `raw/wwtp_open/` = 33 imgs / ~33.8 MB + SOURCES; T-105 sibling WWTP stills already copied.
- File: `docs/overflow/logs/T-105W.log`, board/STATE, `wwtp_open/SOURCES.txt` + `_inventory_t105w.txt`
- Kết quả: Target ~20–40 đạt; không curl storm.
- Việc kế tiếp: T-105F / T-105V còn IN_FLIGHT.

## [T-702] E2E smoke — 2026-12-04 14:50 UTC+7
- Trạng thái: DONE (PASS)
- Làm gì: Start uvicorn từ worktree (primary `Project-monitoring-model\.venv`); httpx smoke overflow API; browser MCP snapshot `#overflow-panel` trên `/app`; kill server.
- File tạo/sửa: `docs/overflow/logs/T-702.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: API **7/7 OK** — status 200; calibration GET 404/400 (contract); monitor disable/enable 200; image POST 200 (`calibration_lost` expected no calib); overlay 200 JPEG. UI: panel "Mực nước / Tràn bể" OK (snapshot).
- Quyết định & lý do: Smoke live server only; không push; không đổi foam/debris.
- Việc kế tiếp / blocker: Không.

## [T-105] Priority Downloader closeout — 2026-12-04 14:55 UTC+7
- Trạng thái: DONE
- Làm gì: Đóng T-105 Priority Downloader trên board/STATE — không tải thêm.
- Kết quả: 6 files / ~708.6 MB (3 stagnant zips + 3 Wikimedia WWTP JPG); BLOCKED=0. Overlap: T-105S extract từ stagnant zip; wave2 (T-105W) có thể reuse Wikimedia — không tải trùng.
- Việc kế tiếp: Wave2 collectors còn IN_FLIGHT trên board.

## [T-605/T-604] REPORT+metrics T-309s numbers — 2026-12-04 14:46 UTC+7
- Docs only: REPORT.md + media/metrics.md ← T-309s MAE_%=7.6745 / MAE_px=58.07 / n=54 / ~26ms; real MAE CHƯA ĐO; T-706 failsafe 0 normal under fault; T-301~18.5ms.

## [T-408b] Wire persist_cb → emit — 2026-12-04 14:45 UTC+7
- Trạng thái: DONE
- Làm gì: Đóng gap T-411 — `ensure_overflow_monitor_started(event_logger=…)` → `make_overflow_persist_cb` → `emit_overflow_event`; server overflow-startup truyền EventLogger; create_event theo EMITTABLE_STATUSES (emit giữ cooldown).
- File tạo/sửa: `src/api/overflow_routes.py`, `src/api/server.py` (overflow-), `src/vision/overflow_monitor.py`, `tests/test_overflow_api.py`, `docs/overflow/logs/T-408b.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: API **5/5**; events+monitor **13/13** (primary `.venv`, cwd=worktree).
- Quyết định & lý do: Foam-style wiring ở routes/startup; không đụng foam/debris.
- Việc kế tiếp / blocker: Không.

## [T-309s] Synthetic classical MAE — 2026-12-04 14:45 UTC+7
- Trạng thái: DONE
- Làm gì: Đánh giá classical waterline + level math trên `datasets/overflow/synthetic/levels/` (sidecar GT); ghi số thật; không official test.
- File tạo/sửa: `scripts/overflow_eval_synthetic.py`, `docs/overflow/logs/T-309s.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: pairs=54 ok=54; MAE_pixel=58.0741; MAE_%=7.6745; mean_latency_ms≈26.0. Label: synthetic=true NOT official. Real MAE = **CHƯA ĐO**.
- Quyết định & lý do: Chỉ đo synthetic smoke; không dùng cho acceptance MAE.
- Việc kế tiếp / blocker: Cần GT thật để đo MAE official.

## [T-408b] persist_cb / events Windows fix — 2026-12-04 14:42 UTC+7
- Trạng thái: DONE (PASS)
- Làm gì: Fix WinError 32 / missing `main` trên Windows — unique tempfile DB+evidence, close conn + gc; sleep tránh EventLogger same-second REPLACE; thêm `main()` cho `test_overflow_events`; xác nhận server startup đã wire `event_logger` → `make_overflow_persist_cb`.
- File tạo/sửa: `tests/test_overflow_api.py`, `tests/test_overflow_events.py`, `docs/overflow/logs/T-408b.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: `test_overflow_api.main` **5/5 PASS**; `test_overflow_events.main` **7/7 PASS** (primary `.venv`, cwd=worktree).
- Quyết định & lý do: Không đụng foam/debris; production wire đã có sẵn ở `server.py` overflow-startup — chỉ cứng hóa test Windows.
- Việc kế tiếp / blocker: Không.

## [T-105F] FloodCam/USGS sample — 2026-12-04 14:35 UTC+7
- Trạng thái: DONE (OK)
- Làm gì: Tải mẫu FloodCam USGS (keep-list) — 68 frame demo committed, không full ~2 GB dump; ghi SOURCES.txt + T-105F.log.
- File tạo/sửa: `datasets/overflow/raw/floodcam_sample/` (frames×68, meta/, SOURCES.txt), `docs/overflow/logs/T-105F.log`, `datasets/overflow/DATA_SOURCES.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: 68 JPG + demo.csv; tổng 2,815,750 B (~2.7 MB); fail=0; không login/CAPTCHA.
- Quyết định & lý do: Dùng sample `data/usgs/demo/` trên GitHub (public domain); bỏ full S3 dump để ≤200 frames/≤500 MB.
- Việc kế tiếp / blocker: Không blocker; full 8,450 frames chỉ khi cần MAE gauge rộng.

## [T-207] Synthetic Level Generator — 2026-12-04 14:40 UTC+7
- Trạng thái: DONE
- Làm gì: Script paint/warp mực nước ở chiều cao đã biết từ `local_frames` + WWTP stills; sidecar `synthetic=true`; output không dùng làm official test.
- File tạo/sửa: `scripts/overflow_gen_synthetic_levels.py`, `datasets/overflow/synthetic/levels/` (54 jpg + 54 json + manifest), `docs/overflow/logs/T-207.log`, `docs/overflow/logs/DATA_COLLECTION_BOARD.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: sources=10; written=54; skipped=0; synthetic_true_ok=54/54; ~34.9 MB; cap 54 (30–60).
- Quyết định & lý do: Strip ROI paint/warp + GT `waterline_y`/`level_pct`; `official_test_set=false`.
- Việc kế tiếp / blocker: Không blocker; không đưa vào MAE acceptance.

## [T-706] Failsafe check fix — 2026-12-04 14:40 UTC+7
- Trạng thái: DONE
- Làm gì: Fix monitor: health soft-fault (dark/blur/occlusion) → `unknown`; không escalate ORB fail phụ thành `calibration_lost`. Drift hard shift vẫn `calibration_lost`.
- File tạo/sửa: `src/vision/overflow_monitor.py`, `scripts/overflow_failsafe_check.py`, `tests/test_overflow_failsafe.py`, `tests/test_overflow_monitor.py`, `docs/overflow/logs/T-706.log`, `docs/overflow/logs/T-706-results.json`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: `overflow_failsafe_check.py` PASS — cases 8/8, normal_under_fault=0, drift_calibration_lost=2, health_unknown=3, monitor_fault_ok=4.
- Quyết định & lý do: ORB insufficient matches trên khung tối/mờ là hệ quả health, không phải mất hiệu chuẩn thật.
- Việc kế tiếp / blocker: Không.

## [T-105R] Small water-seg sample (MaSTr1325) — 2026-12-04 14:40 UTC+7
- Trạng thái: DONE
- Làm gì: Tải subset MaSTr1325 (images+masks+imus 512×384) qua HTTPS trực tiếp, không login; ghi LICENSE; log T-105R.
- File tạo/sửa: `datasets/overflow/raw/water_seg_sample/` (3 zip + `LICENSE.md`), `docs/overflow/logs/T-105R.log`, `docs/overflow/JOURNAL.md`, `datasets/overflow/DATA_SOURCES.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: 24,757,775 B (~23.6 MB) ≤300 MB; zip OK (1325/1325/1326 entries). CC BY 4.0.
- Quyết định & lý do: Chọn MaSTr1325 vì direct download; ROSEBUD/WaterScenes bỏ qua (login/Drive risk). Không train (D-METHOD-A).
- Việc kế tiếp / blocker: Không; sample sẵn khi cần seg B.

## [T-701] Regression Guard — 2026-12-04 14:38 UTC+7
- Trạng thái: PASS (gate) — foam live CHƯA CHẠY (pytest)
- Làm gì: `git diff --name-only main` gate foam_*/debris_*; chạy foam tests primary venv; `py_compile` overflow; `node --check frontend/app.js`; ghi log thật.
- File tạo/sửa: `docs/overflow/logs/T-701.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Tracked diff = 6 allowed hooks only (gitignore, frontend×3, server.py, vision `__init__`). Forbidden foam_*/debris_* = none → PASS. `test_foam_onnx` 2/2 PASS (importlib). `test_live_foam_camera` CHƯA CHẠY — thiếu pytest. Debris tests N/A. py_compile 13/13 PASS; node --check PASS. Không push.
- Quyết định & lý do: Allowed hooks = gitignore + frontend + server.py + vision lazy `__init__` + requirements (unchanged). Không đụng foam_*/debris_* modules.
- Việc kế tiếp / blocker: Cài pytest vào primary venv nếu cần chạy lại live foam camera tests.

## [T-105S] Wet floor open sample — 2026-12-04 14:38 UTC+7
- Trạng thái: DONE
- Làm gì: Không bypass captcha Mendeley; audit 3 stagnant zips; lấy subset CC BY từ zip hợp lệ → `datasets/overflow/raw/wetfloor_open/` (150 ảnh + YOLO + LICENSE).
- File tạo/sửa: `datasets/overflow/raw/wetfloor_open/*`, `docs/overflow/logs/T-105S.log`, `docs/overflow/JOURNAL.md`, `datasets/overflow/DATA_SOURCES.md`
- Kết quả/số liệu: Zip nhỏ 36.5 MB / 4001 entries OK → sample 150 jpeg + 150 labels (~2.78 MB). Zip lớn 330 MB OK (giữ bulk). fJZUTl bị lock/incomplete → bỏ qua.
- Quyết định & lý do: Dùng zip local đã đủ thay vì Roboflow thiếu license hoặc tải lại Mendeley.
- Việc kế tiếp / blocker: User có thể xóa/hoàn tất fJZUTl; không blocker cho pilot wet-floor.

## [T-104b] Data collection wave 2 tracker — 2026-12-04 14:36 UTC+7
- Trạng thái: DONE
- Làm gì: Tạo board theo dõi collectors in-flight (không tải dữ liệu trong task này); ghi phase note wave 2 trên STATE.
- File tạo/sửa: `docs/overflow/logs/DATA_COLLECTION_BOARD.md`, `docs/overflow/STATE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Board liệt kê T-105W → `raw/wwtp_open/`; T-105F → `raw/floodcam_sample/`; T-105S → `raw/wetfloor_open/`; T-105R → `raw/water_seg_sample/`; T-105V → `raw/level_videos/` + `raw/level_video_frames/`; T-207 → `synthetic/levels/`.
- Quyết định & lý do: User yêu cầu chuẩn bị tracker ngay thay vì chờ collectors; T-104b chỉ docs.
- Việc kế tiếp / blocker: Đợi collectors đóng status trên board; clip thước thật vẫn là gap DoD.

## [T-503b] Calibration interaction polish — 2026-12-04 14:45 UTC+7
- Trạng thái: DONE
- Làm gì: Drag handle (pointer) + Arrow nudge (Shift=coarse) + hit ≥44px; freeze live best-effort từ `#live-video-stream` (same-origin); CORS → path fallback + note trên confirm; không pinch.
- File tạo/sửa: `frontend/app.js`, `frontend/styles.css`, `docs/overflow/logs/T-503b.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: `node --check frontend/app.js` PASS.
- Quyết định & lý do: Pointer Events thay click/touchend; không claim CORS fixed; pinch bỏ qua (refactor lớn).
- Việc kế tiếp / blocker: Upload reference bytes lên server; pinch nếu cần.

## [T-512] UX Auditor — 2026-12-04 14:48 UTC+7
- Trạng thái: DONE
- Làm gì: Audit overflow-* vs ux-audit / web-design-guidelines / anti-slop / labels / verbs / empty-states + UX_WIREFRAME; sửa violation rõ (contrast chip/labels, gauge overflow-x, empty events, bilingual field labels).
- File tạo/sửa: `frontend/styles.css`, `frontend/index.html`, `frontend/app.js`, `docs/overflow/logs/T-512-ux-audit.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: `node --check frontend/app.js` PASS. Không restyle toàn app; không push.
- Quyết định & lý do: Chỉ fix hard clear trong overflow-; screenshot/reduced-motion để residual.
- Việc kế tiếp / blocker: Optional visual re-check @375/1280.

## [T-601…T-606] Docs/Media pack — 2026-12-04 14:45 UTC+7
- Trạng thái: DONE
- Làm gì: Một pass docs+media: before/after overlay (local_frames), demo.mp4 15s rising→warn→alarm→unknown vignette, Mermaid L0–L5+calib, metrics placeholders từ T-301 thật, REPORT + OPERATOR_GUIDE trung thực CHƯA ĐO.
- File tạo/sửa: `scripts/overflow_make_docs_media.py`, `docs/overflow/media/*` (before/after/overlay_*.jpg, demo.mp4, metrics_latency.svg, metrics.md, SOURCE.txt), `docs/overflow/DIAGRAMS.md`, `docs/overflow/REPORT.md`, `docs/overflow/OPERATOR_GUIDE.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`, `docs/overflow/CODEMAP.md`
- Kết quả/số liệu: Media từ `local_frames/Video_Project_2_0000s.jpg`; latency chart = 18.485 ms (T-301). Real-level MAE / false-alarm/hour / sensitivity = **CHƯA ĐO**. Demo levels = scripted visualization, không GT.
- Quyết định & lý do: Không bịa metric; unknown vignette chỉ trong demo script (không đổi overlay production API).
- Việc kế tiếp / blocker: Đo MAE/false-alarm khi có nhãn; không blocker docs.

## [T-411] Backend Test Sweep — 2026-12-04 14:26 UTC+7
- Trạng thái: DONE (PASS)
- Làm gì: Quét toàn bộ `tests/test_overflow_*.py` (importlib, không bắt buộc pytest) + `py_compile` mọi `src/vision/overflow_*.py` và `src/api/overflow_routes.py`; ghi log thật; sửa leak patch API test.
- File tạo/sửa: `tests/test_overflow_api.py` (`_RestoringClient` restore `resolve_calibrations_dir`), `docs/overflow/logs/T-411.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile **13/13**; unit tests **82/82 PASS** (13 files). Lần đầu 81/82 do API patch không restore → `test_resolve_dir_from_yaml` FAIL; sau fix 82/82.
- Quyết định & lý do: Gap persist — `server.py` start monitor không truyền `persist_cb` → chưa nối `emit_overflow_event`/EventLogger; ghi follow-up, không wire nửa vời.
- Việc kế tiếp / blocker: Wire `persist_cb` → `emit_overflow_event` từ server startup (kiểu foam).

## [T-5xx] Overflow Frontend Panel (T-503…510 + T-513) — 2026-12-04 14:40 UTC+7
- Trạng thái: DONE (PARTIAL gaps logged)
- Làm gì: Panel Overview `overflow-*` (status/gauge/trend/events/settings/still-image) + wizard hiệu chuẩn 6 bước; poll `/api/vision/overflow/status`; POST image + calibration; VI/EN; empty CTA; explain unknown/calibration_lost.
- File tạo/sửa: `frontend/index.html`, `frontend/styles.css`, `frontend/app.js` (append-only overflow-), `docs/overflow/logs/T-5xx-frontend.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`, `docs/overflow/CODEMAP.md`
- Kết quả/số liệu: `node --check frontend/app.js` PASS.
- Quyết định & lý do: Một pass T-503…513 tránh conflict; wizard = page-surface tab (không modal); API `/api/vision/overflow/*` (T-409).
- Việc kế tiếp / blocker: Upload reference bytes thật lên server; drag-handle/pinch; CORS freeze live.

## [T-105] Priority Downloader (complete) — 2026-12-04 14:55 UTC+7
- Trạng thái: DONE
- Làm gì: Tải tối đa 4 KEEP ưu tiên (wet-floor + Wikimedia WWTP); skip `local_frames` đã có; không bypass CAPTCHA/login; ghi byte/file counts thật.
- File tạo/sửa: `datasets/overflow/raw/stagnant_water_wet_surface/*.zip`, `datasets/overflow/raw/berlin_ruhleben_aeration/`, `datasets/overflow/raw/dresden_kaditz_aeration/`, `datasets/overflow/raw/surface_aerator/`, `docs/overflow/logs/T-105.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: 4/4 nguồn OK; 6 file mới; 708,592,885 B. Stagnant: 3 zip (36,555,626 + 330,384,020 + 330,169,869) SHA256 khớp API, 16,023 zip entries. Wikimedia: 3 JPG (2,427,426 + 4,642,039 + 4,413,905). Skip local_frames×7 (T-106). BLOCKED=0.
- Quyết định & lý do: Mendeley public-files → S3 không cần login (CDN Cloudflare cookie ≠ CAPTCHA); fJZUTl tải lại sạch sau corrupt resume; bulk ROSEBUD/MaSTr/… trì hoãn (D-METHOD-A).
- Việc kế tiếp / blocker: Không blocker; raw đã gitignore; không commit large / không push.

## [T-105] Keep-list download closeout — 2026-12-04 14:30 UTC+7
- Trạng thái: PARTIAL
- Làm gì: Đóng T-105 không bypass captcha; poll zip ≤2 phút; ghi `T-105.log`; cập nhật DATA_SOURCES note + STATE; đảm bảo `datasets/overflow/raw/` gitignore + `.gitkeep`.
- File tạo/sửa: `docs/overflow/logs/T-105.log`, `datasets/overflow/DATA_SOURCES.md`, `datasets/overflow/raw/.gitkeep`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: raw 13 files / 535,692,386 B @ 14:30:22. OK: 3 Wikimedia JPG (11,483,370 B). Stagnant zips×3 incomplete — fJZUTl còn tăng (+39.4 MB/60s → 155,516,928 B). Keep bulk ROSEBUD/MaSTr/FloodCam/… chưa tải (D-METHOD-A). local_frames×7 = T-106 (1,752,442 B).
- Quyết định & lý do: PARTIAL — seed WWTP OK; wet-floor download không hoàn tất; seg bulk trì hoãn vì classical PRIMARY; không phá captcha Mendeley.
- Việc kế tiếp / blocker: User xử lý captcha/login Mendeley; hoàn tất/dedupe stagnant zips; seg bulk chỉ khi có nhu cầu MAE/METHOD flip.

## [T-502] Calibration Flow Designer — 2026-12-04 14:26 UTC+7
- Trạng thái: DONE
- Làm gì: Thiết kế UX wizard hiệu chuẩn (docs only): overflow → warn → low → strips → floor ROI → confirm; undo/draft; smart defaults; keyboard+touch; map POST `/api/vision/overflow/calibration` schema 1.0.
- File tạo/sửa: `docs/overflow/UX_CALIBRATION_FLOW.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: N/A (docs only). Skills: defaults, forms, labels, verbs, keyboard, surfaces.
- Quyết định & lý do: Surface = route wizard (multi-step ≥10s, không modal stack); `Continue`/`Next step` chỉ khi chrome hiện tên bước; Save luôn clickable; `floor_roi` default null/skip.
- Việc kế tiếp / blocker: UI implement theo doc; không blocker.

## [T-501] UX Pattern Designer — 2026-12-04 14:26 UTC+7
- Trạng thái: DONE
- Làm gì: Khóa Pattern 4 Dashboard panel section; wireframe Mermaid (status/gauge/trend/calib/events/settings); empty CTA «Vẽ vạch mực nước để bắt đầu»; ghi chú bilingual VI/EN; prefix `overflow-`. Không code.
- File tạo/sửa: `docs/overflow/UX_WIREFRAME.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: N/A (docs only).
- Quyết định & lý do: Panel trong Overview (giống foam/debris), không page Settings/Analytics riêng; empty giữ khung panel.
- Việc kế tiếp / blocker: Frontend implement theo wireframe; không blocker.

## [T-409] API Dev — 2026-12-04 14:35 UTC+7
- Trạng thái: DONE
- Làm gì: Router FastAPI overflow (status/calibration/monitor/image/overlay) kiểu foam; lỗi có cấu trúc `{error,message}`; hook `include_router` + startup monitor append-only trên `server.py`.
- File tạo/sửa: `src/api/overflow_routes.py`, `src/api/server.py` (overflow- only), `tests/test_overflow_api.py`, `docs/overflow/logs/T-409.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 4/4 TestClient tests PASS (importlib).
- Quyết định & lý do: Path `/api/vision/overflow/*` (khớp foam, không `/api/overflow` thuần SPEC); `graph/CODEMAP.md` thiếu → append hooks sau update_routes + sau foam startup; không đụng khối foam/debris.
- Việc kế tiếp / blocker: Không blocker; frontend có thể gọi API.

## [T-407] Monitor Dev — 2026-12-04 14:30 UTC+7
- Trạng thái: DONE
- Làm gì: Thread nền OverflowMonitor (lock như FoamMonitor): latest-frame, enable/disable, reset_source, snapshot; pipeline L0 health+drift → level engine + rules → floor tùy chọn → overlay; status dict cho API.
- File tạo/sửa: `src/vision/overflow_monitor.py`, `tests/test_overflow_monitor.py`, `docs/overflow/logs/T-407.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 6/6 unit tests PASS (mock frames/L0).
- Quyết định & lý do: get_frame ngoài lock + copy buffer; L0 fail → unknown/calibration_lost (không normal); persist_cb cho T-408; chưa hook server (T-409).
- Việc kế tiếp / blocker: T-409 API routes; monitor có thể gọi `emit_overflow_event` (T-408).

## [T-408] Event Integration Dev — 2026-12-04 14:21 UTC+7
- Trạng thái: DONE
- Làm gì: Helper phát sự kiện `water_level` theo SPEC (schema + evidence overlay JPEG + cooldown yaml); gọi `EventLogger.log_event` kiểu foam/debris; hàm standalone cho monitor.
- File tạo/sửa: `src/vision/overflow_events.py`, `tests/test_overflow_events.py`, `docs/overflow/logs/T-408.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 7/7 unit tests PASS (schema, cooldown, escalate, sqlite evidence).
- Quyết định & lý do: Không sửa foam/debris; `OverflowEventState` + `emit_overflow_event` tách khỏi monitor; `unknown`/`normal` không emit.
- Việc kế tiếp / blocker: Monitor gọi helper khi rule status emittable.

## [DOC] D-VENV + D-VISION-INIT — 2026-12-04 14:25 UTC+7
- Trạng thái: DONE
- Làm gì: Ghi `D-VENV` (primary `.venv` + cwd worktree) và `D-VISION-INIT` (lazy vision `__init__`) vào DECISIONS; cập nhật STATE một dòng.
- File tạo/sửa: `docs/overflow/DECISIONS.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: N/A (docs only).
- Quyết định & lý do: Khóa cách chạy test và hook lazy import sau T-405; không revert không có bằng chứng.
- Việc kế tiếp / blocker: Không.

## [T-405] Test unblock — 2026-12-04 14:24 UTC+7
- Trạng thái: DONE
- Làm gì: Gỡ lỗi shell pytest exit 2; làm lazy `src/vision/__init__.py` để import overflow không kéo foam/cv2; chạy lại T-405 bằng preferred venv + `importlib` (không bắt buộc pytest).
- File tạo/sửa: `src/vision/__init__.py`, `docs/overflow/logs/T-405.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: py_compile OK; `tests.test_overflow_rules` 8/8 PASS.
- Quyết định & lý do: Nguyên nhân = worktree `.venv` thiếu cv2 + eager foam import; prefer `Project-monitoring-model\.venv` + pattern `python -c import tests…`.
- Việc kế tiếp / blocker: Không blocker.

## [T-405] Rule Engine Dev — 2026-12-04 14:22 UTC+7
- Trạng thái: DONE
- Làm gì: Máy trạng thái mức nước với hysteresis, confirm_sec, cooldown, rate_warn và cờ floor_water tùy chọn; fail-safe unknown/calibration_lost.
- File tạo/sửa: `src/vision/overflow_rules.py`, `tests/test_overflow_rules.py`, `docs/overflow/logs/T-405.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 8/8 unit tests PASS (hysteresis + confirm + fail-safe).
- Quyết định & lý do: `confirm_sec = confirm_frames * interval_sec` (có thể override); fault áp ngay; chỉ thoát fault sau confirm; `unknown` không bao giờ `overflow_alarm`.
- Việc kế tiếp / blocker: Ghép vào monitor pipeline cùng Level Engine.

## [T-308] Wet-Floor / Out-of-Basin Dev — 2026-12-04 14:20 UTC+7
- Trạng thái: DONE
- Làm gì: So sánh floor ROI với ảnh reference khô; phát hiện vùng ướt tăng (absdiff + darkening); trả wet_area_pct + flag + confidence; tắt khi `floor_water.enabled=false` hoặc không có ROI; confirm_frames stateful.
- File tạo/sửa: `src/vision/overflow_floor.py`, `tests/test_overflow_floor.py`, `docs/overflow/logs/T-308.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 7/7 synthetic tests PASS; dùng `floor_water.*` trong `configs/overflow.yaml`.
- Quyết định & lý do: Classical CV nhẹ, không ML; puddle tối hơn nền → darken/absdiff; flag chỉ True sau `confirm_frames` hit liên tiếp.
- Việc kế tiếp / blocker: Không blocker; có thể nối flag vào rule engine (`floor_water` input).

## [T-410] Overlay Drawer — 2026-12-04 14:22 UTC+7
- Trạng thái: DONE
- Làm gì: Drawer thuần vẽ vạch overflow/warn/low, dải đo, thanh mực %, nhãn trạng thái lên bản sao khung hình; không mutate input.
- File tạo/sửa: `src/vision/overflow_overlay.py`, `tests/test_overflow_overlay.py`, `docs/overflow/logs/T-410.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 5/5 unit tests PASS (immutability, grayscale, status colors, missing strips, JPEG).
- Quyết định & lý do: Pure `draw_overflow_overlay(...)` + optional `encode_jpeg`; palette BGR khớp debris HUD.
- Việc kế tiếp / blocker: Nối vào monitor/API `/overlay`; không blocker.

## [T-402] Calibration Store Dev — 2026-12-04 14:20 UTC+7
- Trạng thái: DONE
- Làm gì: Store load/save calibration JSON theo SPEC 1.0 (per camera_id); validate geometry lines/strips/floor/reference; lỗi có cấu trúc; ghi atomic dưới `paths.calibrations_dir`.
- File tạo/sửa: `src/vision/overflow_calibration.py`, `configs/overflow.yaml`, `tests/test_overflow_calibration.py`, `docs/overflow/logs/T-402.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 7/7 unit tests PASS.
- Quyết định & lý do: ORB cache path optional; warn mean-y phải nằm giữa overflow và low; zero-span → `invalid_geometry_zero_span`, không silent normal.
- Việc kế tiếp / blocker: API POST/GET calibration và pipeline monitor dùng store này; không blocker.

## [T-404] Level Engine Dev — 2026-12-04 14:20 UTC+7
- Trạng thái: DONE
- Làm gì: Ghép waterline + calib math + temporal filter thành `OverflowLevelEngine.update(frame, calibration, cfg)` / module `update(...)` trả về kết quả có cấu trúc.
- File tạo/sửa: `src/vision/overflow_level.py`, `tests/test_overflow_level.py`, `docs/overflow/logs/T-404.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 6/6 unit tests PASS; sibling modules không sửa.
- Quyết định & lý do: Bất định → `unknown` / `calibration_lost` (không bịa `normal`); status band tạm từ thresholds (Rule Engine lo hysteresis).
- Việc kế tiếp / blocker: Không blocker; chờ Rule Engine / monitor loop dùng engine.

## [T-305] Temporal Filter Dev — 2026-12-04 14:15 UTC+7
- Trạng thái: DONE
- Làm gì: Làm mượt mức nước theo thời gian (median N), loại outlier sóng/bọt, tính tốc độ dâng/tụt pct/min.
- File tạo/sửa: `src/vision/overflow_temporal.py`, `configs/overflow.yaml` (`timing.smooth_window`), `tests/test_overflow_temporal.py`, `docs/overflow/logs/T-305.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 7/7 unit tests PASS; không sửa `overflow_level.py`.
- Quyết định & lý do: Rate dùng mẫu accepted (không smoothed) để không làm lệch tốc độ tuyến tính; outlier = MAD×3 hoặc ±12 pct so với median cửa sổ.
- Việc kế tiếp / blocker: Không blocker; chờ ghép vào pipeline monitor.

## [T-003] Journal Keeper — Journal Keeper — 2026-12-04 13:53 UTC+7
- Trạng thái: DONE
- Làm gì: Khởi tạo bộ tài liệu điều phối cho nhánh overflow gồm journal, trạng thái và quyết định thiết kế.
- File tạo/sửa: `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`, `docs/overflow/DECISIONS.md`
- Kết quả/số liệu: N/A
- Quyết định & lý do: Dùng JOURNAL làm lịch sử append-only để giữ dấu vết công việc và tránh mất ngữ cảnh giữa các task.
- Việc kế tiếp / blocker: Chuyển sang task kế tiếp theo bảng trạng thái; không có blocker.

## [T-005] Failure-Mode Analyst — 2026-12-04 13:53 UTC+7
- Trạng thái: DONE
- Làm gì: Lập danh mục failure mode cho camera cố định ngoài trời đo mức nước bể WWTP.
- File tạo/sửa: `docs/overflow/FAILURE_MODES.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: 15 failure mode; mỗi mode có cách phát hiện, trạng thái đầu ra và biện pháp giảm thiểu.
- Quyết định & lý do: Áp dụng R7 fail-safe; mọi bất định thành `unknown` hoặc `calibration_lost`, còn `overflow` phải có hysteresis, xác nhận nhiều frame và hybrid cross-check.
- Việc kế tiếp / blocker: Không có blocker; chờ task overflow tiếp theo.

## [T-004] Spec Writer — 2026-12-04 13:53 UTC+7
- Trạng thái: DONE
- Làm gì: Đặc tả trạng thái nghiệp vụ, calibration/runtime/event schema, API, cấu hình mặc định và tiêu chí nghiệm thu cho overflow monitor.
- File tạo/sửa: `docs/overflow/SPEC.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: SPEC không quá 100 dòng; khóa mục tiêu MAE ≤5%, sensitivity 100%, false alarm ≤1/h và CPU ≥1 FPS.
- Quyết định & lý do: Fail-safe bắt buộc bất định thành `unknown` hoặc `calibration_lost`; `unknown` không kích hoạt overflow alarm.
- Việc kế tiếp / blocker: `configs/overflow.yaml` chưa tồn tại; task triển khai cần mirror các defaults đã khóa trong SPEC.

## [T-000] Skill Scout — 2026-12-04 13:53 UTC+7
- DONE: mapped 24 installed overflow UI/UX skills; Ponytail and Graphify-out are missing, with documented fallbacks.

## [T-002c] Git Setup recovery via worktree — 2026-12-04 14:00 UTC+7
- Trạng thái: DONE
- Làm gì: Tạo worktree riêng cho overflow từ `main` mà không chuyển nhánh checkout chính.
- Worktree: `f:\04_Hcmut\261\261_Đồ án Đa ngành AIOT\hcmut_aiiot\.worktrees\overflow`
- Nhánh: `feat/overflow-detector`
- Thư mục: `docs/overflow/logs`, `docs/overflow/graph`, `docs/overflow/media`, `datasets/overflow/raw`, `models/overflow`, `tests/assets/overflow`, `scripts`
- Kết quả: Khôi phục tài liệu overflow đã được bảo toàn trong Git stash; checkout chính vẫn ở `feat/debris-detector`.
- Việc kế tiếp / blocker: Sẵn sàng cho PHASE 1; không có blocker.

## [T-002] Git Setup — Follow-up — 2026-12-04 13:58
- Trạng thái: BLOCKED
- Làm gì: Kiểm tra thiết lập Git cho nhánh `feat/overflow-detector`.
- Kết quả/số liệu: Workspace vẫn checkout `feat/debris-detector`; nhánh `feat/overflow-detector` đã được tạo rồi bị hoạt động đồng thời xoá; phần lớn thư mục overflow và các mục overflow trong `.gitignore` chưa có; không commit/push.
- Quyết định & lý do: Chọn phương án A — khôi phục bằng worktree riêng để không xung đột với công việc debris.
- Việc kế tiếp / blocker: T-002c khôi phục worktree `feat/overflow-detector`.

## [T-002b-FIX] Journal Correction — 2026-12-04
- Trạng thái: DONE
- Ghi chú: T-002b đã ghi nhầm trạng thái Git setup overflow vào `docs/debris`; các đoạn đó đã được gỡ và chuyển đúng sang `docs/overflow`.

## [T-106] Video Frame Extractor — 2026-12-04 14:05 UTC+7
- Trạng thái: DONE
- Làm gì: Trích frame JPEG 1 FPS từ video bể/WWTP hiện có; khử trùng lặp nguồn theo SHA-256.
- Nguồn: `data/videos/Video Project 2.mp4`; bản tại `Project-monitoring-model/data/videos/Video Project 2.mp4` giống hệt nên được bỏ qua.
- File tạo/sửa: `scripts/overflow_extract_frames.py`, `datasets/overflow/raw/local_frames/*.jpg`, `docs/overflow/logs/T-106.log`, `docs/overflow/JOURNAL.md`.
- Kết quả/số liệu: 1 video duy nhất, 6.967 giây, 30 FPS, 209 frame nguồn; trích 7/7 frame hợp lệ ở 1280x720, tổng 1,752,442 byte, 7 SHA-256 khác nhau.
- Quyết định & lý do: Dùng 1 FPS vì nguồn chỉ dài 6.967 giây; giữ đủ 7 mốc giây thay vì nhân bản hai file video trùng nội dung.
- Việc kế tiếp / blocker: Không có blocker; ảnh nằm trong vùng raw đã gitignore và không push.

## [T-107] Collection Guide Writer — 2026-12-04 14:05 UTC+7
- Trạng thái: DONE
- Làm gì: Viết hướng dẫn VI+EN để quay clip mức nước có thước/vạch chuẩn trong bể mô hình hoặc bể thật, bao gồm góc camera, điều kiện sáng/thời tiết và kiểm tra bàn giao.
- File tạo/sửa: `docs/overflow/COLLECT_GUIDE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Khóa quy tắc tên `level_<cm>_<cond>.mp4`, mẫu log mức thật theo thời gian và quy trình hai người gán nhãn độc lập theo R18.
- Quyết định & lý do: Giữ video gốc bất biến; mức không quan sát được phải là `unknown`; bất đồng nhãn phải được người thứ ba phân xử thay vì tự động lấy trung bình.
- Việc kế tiếp / blocker: Không có blocker; không sửa phạm vi foam/debris và không push.

## [ORCHESTRATOR] Phase 1 kickoff — 2026-12-04 14:04 UTC+7
- Trạng thái: IN PROGRESS
- Khởi động PHASE 1 với T-101, T-102, T-103, T-106, T-107 và T-301.
- Artifact dùng worktree `.worktrees/overflow` trên `feat/overflow-detector`; checkout debris chính không thay đổi.
- Quyết định `D-GIT-WT` đã khóa.

## [T-101] Dataset Researcher A — 2026-12-04 14:04 UTC+7
- Trạng thái: DONE
- Làm gì: Khảo sát 13 bộ dữ liệu công khai có mask phân đoạn nước ở sông, hồ, đô thị hoặc công trình nước; đối chiếu nguồn, giấy phép, quy mô và độ phù hợp với camera cố định ngoài trời tại bể WWTP.
- File tạo/sửa: `docs/overflow/logs/T-101-datasets.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Giữ ưu tiên ROSEBUD và MaSTr1325; giữ có điều kiện WaterDataset, WaterScenes và AFID; không tải dữ liệu.
- Quyết định & lý do: Chọn ROSEBUD làm pilot vì CC0, mask nhị phân sẵn có và góc nhìn gần mặt nước; mọi bộ không có giấy phép dữ liệu rõ ràng bị loại hoặc chờ xác minh.
- Việc kế tiếp / blocker: Chưa có bộ công khai khớp trực tiếp bể WWTP có bọt và thành bê tông; cần bộ mask nhỏ từ camera tại chỗ trước khi nghiệm thu.

## [T-102] Dataset Researcher B — 2026-12-04 14:04 UTC+7
- Trạng thái: DONE
- Làm gì: Khảo sát nguồn công khai trên Roboflow Universe, Kaggle và GitHub cho flood, thước đo mực nước, sàn ướt và vũng nước phục vụ phát hiện nước tràn ra lối đi.
- File tạo/sửa: `docs/overflow/logs/T-102-datasets.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Sàng lọc 11 bộ dữ liệu; shortlist chính gồm Stagnant Water and Wet Surface (1.976 ảnh, CC BY 4.0) và FloodCam/USGS (~8.450 frame, public domain); Mila Simulated Floods và Guardrail And Flod chỉ giữ làm nguồn bổ trợ.
- Quyết định & lý do: Loại các nguồn Roboflow/Kaggle không nêu giấy phép cụ thể dù phù hợp miền; loại FloodNet và Louisiana Flood do góc nhìn aerial/satellite lệch xa camera cố định tại lối đi.
- Việc kế tiếp / blocker: Chưa tải dữ liệu; trước khi tải cần kiểm tra lại license trực tiếp, provenance và chống rò rỉ giữa các frame/ảnh augmentation. Không có blocker.

## [T-103] Dataset Researcher C — 2026-12-04 14:05 UTC+7
- Trạng thái: DONE
- Làm gì: Kiểm kê ảnh/video cục bộ trong worktree overflow và `Project-monitoring-model`; nghiên cứu nguồn ảnh thật bể xử lý nước thải/bể sục khí có điều khoản sử dụng rõ ràng.
- File tạo/sửa: `docs/overflow/logs/T-103-datasets.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: 1 ảnh bể sục khí có bọt thật, 1 fixture tổng hợp và 1 video mẫu trong worktree; 2 overlay runtime bổ sung ở repo chính; 7 ứng viên ảnh ngoài từ Wikimedia/NARA với CC0, public domain hoặc Creative Commons.
- Quyết định & lý do: Chỉ ghi nguồn, chưa tải/chỉnh sửa ảnh; ưu tiên trang file gốc có metadata giấy phép và đánh dấu các dataset không có giấy phép công khai là chưa được phép ingest.
- Việc kế tiếp / blocker: Cần kiểm tra trực quan sun/shade/foam khi tải thủ công, xác minh provenance của `be_1.png` và nội dung/license video mẫu; `ffprobe` chưa được cài.

## [LAYOUT-AUDIT] Overflow worktree root — 2026-12-04 14:07 UTC+7
- Trạng thái: DONE
- Kết quả: Parent `hcmut_aiiot` không phải Git root. Primary checkout root là `Project-monitoring-model`; overflow checkout root là `.worktrees/overflow`.
- Worktree overflow là checkout đầy đủ, không dùng sparse checkout; vì vậy không có và không cần thư mục `Project-monitoring-model` lồng bên trong.
- Canonical root cho mọi overflow agent: `f:\04_Hcmut\261\261_Đồ án Đa ngành AIOT\hcmut_aiiot\.worktrees\overflow`.
- `T-101-datasets.md` nằm đúng tại `docs/overflow/logs/` trong canonical root; code overflow phải nằm tại `src/vision/overflow_*.py` trong cùng root.
- Rủi ro: ghi vào `Project-monitoring-model` sẽ làm thay đổi checkout/nhánh debris và tách artifact khỏi nhánh `feat/overflow-detector`.

## [T-104] License Auditor — 2026-12-04 14:08 UTC+7
- Trạng thái: DONE
- Làm gì: Gộp T-101/T-102/T-103 thành bảng nguồn dữ liệu; loại giấy phép không rõ/cấm; ghi chú 7 frame local từ T-106.
- File tạo/sửa: `datasets/overflow/DATA_SOURCES.md`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: keep 14, drop 23; không tải dữ liệu; không đụng foam/debris code; không push.
- Quyết định & lý do: Chỉ giữ nguồn có giấy phép dữ liệu tường minh (CC0/CC BY/NC/NC-SA/PD/CDLA rõ hoặc nội bộ T-106); WaterDataset và Wikimedia dual-license chưa pin bị drop.
- Việc kế tiếp / blocker: Không có blocker; trước khi tải cần re-check license live và pin SPDX cho từng file Wikimedia.

## [LAYOUT-AUDIT-RETRY] Overflow worktree — 2026-12-04 14:09 UTC+7
- Trạng thái: DONE
- Xác nhận lại: `.worktrees/overflow` = full git worktree của repo `Project-monitoring-model`, nhánh `feat/overflow-detector`; không sparse; không chứa thư mục lồng `Project-monitoring-model`.
- Canonical root: `f:\04_Hcmut\261\261_Đồ án Đa ngành AIOT\hcmut_aiiot\.worktrees\overflow`.
- Docs: `docs/overflow/` (T-101 tại `docs/overflow/logs/T-101-datasets.md`); code: `src/vision/overflow_*.py`.
- Rủi ro: agents ghi vào `Project-monitoring-model` (checkout debris) hoặc parent `hcmut_aiiot` → lệch nhánh/artifact; bản `docs/overflow` trong checkout debris là stale/partial — bỏ qua.

## [LAYOUT-CANONICAL] Lock D-ROOT — 2026-12-04 14:09 UTC+7
- Trạng thái: DONE
- Khóa `D-ROOT`: canonical root ALL overflow = `.worktrees\overflow` (full checkout Project-monitoring-model / `feat/overflow-detector`).
- NEVER ghi overflow vào primary `Project-monitoring-model` khi đang `feat/debris-detector`.
- Lý do: layout audit 2026-04-04. File: `DECISIONS.md`, `STATE.md`.

## [T-301] Baseline A classical CV — 2026-12-04 14:10 UTC+7
- Trạng thái: DONE
- Làm gì: Hoàn thiện baseline classical CV đo waterline trong strip (gradient cột + tương phản wet/dry + median + confidence); config SPEC; fixture tổng hợp; benchmark local.
- File tạo/sửa: `src/vision/overflow_waterline.py`, `configs/overflow.yaml`, `scripts/overflow_benchmark_classical.py`, `tests/test_overflow_waterline.py`, `tests/assets/overflow/synthetic_y_*`, `docs/overflow/logs/T-301.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 6/6 unit tests PASS; benchmark 10 ảnh, mean_latency_ms≈18.5; synthetic MAE 0.000; MAE mức thật = CHƯA ĐO (không GT).
- Quyết định & lý do: Dùng venv primary (opencv/numpy/yaml sẵn); lỗi xử lý trả `error` có cấu trúc, không silent normal; fixture `synthetic=true`.
- Việc kế tiếp / blocker: Không blocker; cần nhãn GT mức nước để đo MAE thật.

## [T-301-QG] Quality gate — classical PRIMARY — 2026-12-04 14:13 UTC+7
- Trạng thái: DONE
- Làm gì: Ghi nhận quality gate sau T-301; khóa method PRIMARY và hoãn segmentation B.
- File tạo/sửa: `docs/overflow/DECISIONS.md`, `docs/overflow/STATE.md`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: Baseline A works — 6/6 tests; ~18.5 ms/frame; real-level MAE = CHƯA ĐO.
- Quyết định & lý do: `D-METHOD-A` LOCKED — method `classical` PRIMARY; segmentation B deferred until real-level MAE measured; không flip PRIMARY nếu chưa có bằng chứng đo mới.
- Việc kế tiếp / blocker: Đo MAE mức thật (cần GT); không mở Baseline B trước đó.

## [T-307] Frame-Quality Gate Dev — 2026-12-04 14:15 UTC+7
- Trạng thái: DONE
- Làm gì: Cổng chất lượng khung — độ sáng, Laplacian blur, heuristic che dải đo; fail → `unknown`, không bao giờ `normal`.
- File tạo/sửa: `src/vision/overflow_health.py`, `configs/overflow.yaml` (health.* frame-quality), `tests/test_overflow_health.py`, `docs/overflow/logs/T-307.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 6/6 tests PASS (ok/dark/blur/occluded/invalid + yaml keys).
- Quyết định & lý do: API `assess_frame_health` + metric helpers giữ hẹp cho T-406 mở rộng (drift/age facade) sau; ngưỡng lấy từ `health.min_brightness` / `max_blur_laplacian_below` / `max_occlusion_pct`.
- Việc kế tiếp / blocker: Không blocker; không foam/debris; không push.

## [T-306] Camera-drift detector — 2026-12-04 14:20 UTC+7
- Trạng thái: DONE
- Làm gì: ORB match vs ảnh calibration; median displacement → `calibration_lost` khi vượt `health.max_drift_px`; fixture dịch khung hình; unit test.
- File tạo/sửa: `src/vision/overflow_drift.py`, `configs/overflow.yaml`, `docs/overflow/SPEC.md`, `tests/test_overflow_drift.py`, `tests/assets/overflow/drift_*`, `docs/overflow/logs/T-306.log`, `docs/overflow/JOURNAL.md`, `docs/overflow/STATE.md`
- Kết quả/số liệu: py_compile OK; 6/6 tests PASS; mild≈3.6px → ok; hard≈21.6px → calibration_lost.
- Quyết định & lý do: `max_drift_px: 8.0`; thiếu match / low inlier / vượt ngưỡng đều `calibration_lost` + `error` có cấu trúc, không silent normal.
- Việc kế tiếp / blocker: Không blocker; có thể nối health check vào pipeline monitor.

## [T-304] Calibration Math Dev — 2026-12-04 14:13 UTC+7
- Trạng thái: DONE
- Làm gì: Thêm math map waterline pixel `y` → `level_pct` (và optional `cm`) giữa `low_line` và `overflow_line`; hỗ trợ inverted image y; từ chối geometry lỗi bằng `error` có cấu trúc; stub homography khi strip nghiêng.
- File tạo/sửa: `src/vision/overflow_calib_math.py`, `tests/test_overflow_level_math.py`, `docs/overflow/logs/T-304.log`, `docs/overflow/JOURNAL.md`
- Kết quả/số liệu: py_compile OK; 7/7 unit tests PASS; `overflow_waterline` regression OK; không sửa foam/debris; không push.
- Quyết định & lý do: Tách module `overflow_calib_math.py` để không đụng estimator classical; công thức `100*(low_y-y)/(low_y-overflow_y)` giữ đúng khi camera lật.
- Việc kế tiếp / blocker: Nối mapping vào pipeline monitor sau khi có calibration JSON runtime; không blocker.

## [T-105W] wwtp_open inventory close — 2026-12-04 15:03 UTC+7
- Trạng thái: DONE (PARTIAL)
- Làm gì: Chốt inventory \wwtp_open\ — không tải thêm; dừng retry Wikimedia Commons.
- Kết quả/số liệu: **37/40** images on disk; **7** fails HTTP 429 (rate limit).
- Quyết định & lý do: Stop further Commons retries — 429 persistent; inventory đủ dùng offline.
- Việc kế tiếp / blocker: Không retry Commons; không download thêm cho T-105W.

## [T-705] Overflow sensitivity demo/synth — 2026-12-04 15:21 UTC+7
- Trạng thái: DONE (PASS synth/demo) — real plant CHƯA ĐO
- Làm gì: Đo cross→alarm_sec trên synthetic ramp + demo.mp4 scripted levels (confirm_sec aware); ghi T-705.log REAL seconds.
- File: `scripts/overflow_sensitivity_check.py`, `docs/overflow/logs/T-705.log`, `docs/overflow/logs/T-705-results.json`
- Kết quả: synthetic cross→alarm=**2.250s**; demo_scripted=**2.300s**; demo@interval=**2.250s**; confirm_sec=2.250; budget=5.250; 3/3 within budget. LABEL=synthetic/demo — NOT real plant.
- Quyết định: Không claim SPEC A2; không push.
- Việc kế tiếp: T-108 GT / T-707 real clips khi có ruler.
