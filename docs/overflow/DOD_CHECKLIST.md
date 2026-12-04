# Overflow — Definition of Done Checklist (T-708)

**Mission:** §10 DEFINITION OF DONE (orchestrator mission)  
**Canonical root:** `.worktrees/overflow` · **Branch:** `feat/overflow-detector`  
**Review date:** 2026-12-04 16:16 UTC+7  
**Verdict:** **DoD NOT MET** — ship-ready engineering path exists; **acceptance metrics on real data remain open.** T-108 PROXY ≠ official dual-annotator ruler GT. Plant MAE (A1) still **CHƯA ĐO**.

Status vocabulary: `PASS` | `PARTIAL` | `FAIL` | `CHƯA ĐO`

---

## Dữ liệu & đánh giá

| # | Mission §10 item | Status | Evidence | Notes |
|---|---|---|---|---|
| D1 | `DATA_SOURCES.md` đủ nguồn + license | **PARTIAL** | `datasets/overflow/DATA_SOURCES.md`; T-104 / T-105*.log; board | License audit present (keep/drop). Bulk KEEP downloads still incomplete / captcha-limited (T-105 PARTIAL history). |
| D2 | Ground truth test: **2 người gán độc lập** + đối chiếu | **FAIL** | T-108 PROXY: 46 frames, agree=6 conflict=37 missing=3, `needs_ruler=true`; `level_frames_gt.json`; T-105V.log | PROXY heuristic A/B only — **not** ruler GT. Dual-annotator stays **FAIL/PARTIAL** until COLLECT_GUIDE / Zenodo ruler. |
| D3 | Kiểm tra rò rỉ = **0 trùng** (train/test) | **CHƯA ĐO** | — | No official train/test split with leak audit logged. |
| D4 | Tập test **chỉ dữ liệu thật** | **FAIL** | T-207 / T-309s / T-312 (synthetic); T-105V clips without GT | Only measured MAE is **synthetic** (`synthetic=true`). Real clips exist but unlabeled → not an official test set. |

---

## Thuật toán

| # | Mission §10 item | Status | Evidence | Notes |
|---|---|---|---|---|
| A1 | MAE mực nước **≤ 5%** trên **video thật** | **CHƯA ĐO** | T-301.log; T-309s.log; T-312.log; REPORT.md; media/metrics.md | Synth AFTER T-312: MAE_%=**0.3118** (n=54) — **NOT official**. Real-level MAE blocked until COLLECT_GUIDE ruler clips or Zenodo GT. |
| A2 | Độ nhạy tràn thật = **100%**; phản hồi ≤ `confirm_sec`+3s | **PARTIAL** | T-705.log; T-705-results.json; REPORT.md; media/metrics.md | Synth/demo cross→`alarm_overflow` **2.250–2.300 s** within confirm_sec+3 (**PASS timing**). Real plant sensitivity still **CHƯA ĐO** (no labeled overflow clip). |
| A3 | Báo giả **≤ 1/giờ** (sau smooth + hysteresis) | **PARTIAL** → closer | T-704c.log; T-704b.log; T-704.log; REPORT.md | **T-704c** (canonical): FA/h=**0.0** / 0.125 h on ORB-stable VP2 `[0,108)`; normal=**99.5%** (597/600); unk+calib=**0.005**. Prior: T-704b same numbers (calibrated strip); T-704 0.0/h / 0.5 h but fault-dominated. **Closer** to SPEC on stable segment — **still not** plant multi-hour soak → SPEC not closed. |
| A4 | Lệch cam / che dải / tối → `calibration_lost`/`unknown`; **0 × `normal`** | **PASS** | T-706.log; T-706-results.json; `tests/test_overflow_failsafe.py` | 8/8 cases; `normal_under_fault=0`. Unit/injected — not field soak. |
| A5 | ms/frame ghi thật; đủ **≥ 1 FPS** trên CPU (kể cả overlay) | **PARTIAL** | T-301 (~18.5 ms classical); T-312 (~23.5 ms); T-704 (VP2 ~183.7 ms; livephoto ~44.8 ms) | Classical alone ≫ 1 FPS. Full monitor path timed in T-704 — still partial vs dedicated live soak. |

---

## Backend

| # | Mission §10 item | Status | Evidence | Notes |
|---|---|---|---|---|
| B1 | `tests/test_overflow_*.py` pass; `py_compile` sạch | **PASS** | T-411.log (82/82 + 13/13 py_compile); T-312 waterline 6/6; T-408b API 5/5 + events/monitor 13/13; T-706 failsafe 3/3 | Post-T-312 full re-sweep may continue separately; logged unit evidence remains green. |
| B2 | API: status / calibration / monitor / image / overlay; lỗi có cấu trúc | **PASS** | T-702.log (7/7); TestClient + prior live HTTP | Structured errors (`calibration_not_found`, `missing_camera_id`). |
| B3 | Sự kiện SQLite + ảnh bằng chứng; hiệu chuẩn lưu & nạp lại sau restart | **PARTIAL** | T-408b.log (persist_cb → emit + EventLogger unit); `tests/test_overflow_calibration.py` save/load; T-411 noted gap then closed by T-408b | Unit/wiring proven. **No logged process-kill restart soak** proving calib reload + live SQLite emit in production loop. |

---

## Frontend

| # | Mission §10 item | Status | Evidence | Notes |
|---|---|---|---|---|
| F1 | Calib usable (chuột/phím/cảm ứng); gauge + chart + status + events + settings; song ngữ; 375–1280 không tràn | **PARTIAL** | T-5xx-frontend.log; T-702 UI snapshot `#overflow-panel`; T-512-ux-audit.md | Panel + 6-step wizard + VI/EN present. Gaps: pinch/drag incomplete; freeze may fail CORS; 375/1280 screenshots unproven (T-512). |
| F2 | `ux-audit` không còn vi phạm nghiêm trọng; `node --check app.js` sạch | **PARTIAL** | T-512-ux-audit.md; T-5xx-frontend.log | Serious contrast/overflow-x/empty/labels **fixed**. Residuals: reduced-motion unproven; no browser screenshot proof. `node --check` **PASS**. |

---

## An toàn phạm vi

| # | Mission §10 item | Status | Evidence | Notes |
|---|---|---|---|---|
| S1 | `git diff --name-only main` không chứa foam/debris ngoài hook tối thiểu; module khác vẫn pass | **PARTIAL** | JOURNAL [T-701]; T-701.log | Diff gate: allowed hooks only; forbidden foam_*/debris_* = none (**PASS**). `test_foam_onnx` 2/2 PASS. `test_live_foam_camera` **CHƯA CHẠY** (missing pytest) → overall PARTIAL. |

---

## Tài liệu & Media

| # | Mission §10 item | Status | Evidence | Notes |
|---|---|---|---|---|
| M1 | REPORT / OPERATOR / COLLECT / FAILURE_MODES + ảnh + demo + sơ đồ + biểu đồ từ số liệu thật | **PARTIAL** | `docs/overflow/REPORT.md`, `OPERATOR_GUIDE.md`, `COLLECT_GUIDE.md`, `FAILURE_MODES.md`, `DIAGRAMS.md`, `media/*`, `media/metrics.md` | Pack present. Latency chart from real T-301. Demo overlay levels are **scripted**, not measured plant GT. Honest CHƯA ĐO metrics documented. |
| M2 | `JOURNAL.md` & `STATE.md` đầy đủ đến task cuối | **PASS** | this review updates both for T-708 | Append-only journal; STATE tracks wave2 + DoD blockers. |

---

## Báo cáo cuối (§10 closing deliverable)

| # | Item | Status | Notes |
|---|---|---|---|
| R1 | Báo cáo ≤40 dòng: đã làm / số thật / chưa đạt / việc user cần làm | **PARTIAL** | `REPORT.md` + this checklist. **Cannot close mission** until A1 + A2-plant + A3 + D2–D4 close. User still needs COLLECT_GUIDE ruler clips, plant overflow labels, then decide push. |

---

## Scorecard summary

| Bucket | PASS | PARTIAL | FAIL | CHƯA ĐO |
|---|---:|---:|---:|---:|
| Dữ liệu (D1–D4) | 0 | 1 | 2 | 1 |
| Thuật toán (A1–A5) | 1 | 3 (A3 closer) | 0 | 1 (A1 plant MAE) |
| Backend (B1–B3) | 2 | 1 | 0 | 0 |
| Frontend (F1–F2) | 0 | 2 | 0 | 0 |
| Scope (S1) | 0 | 1 | 0 | 0 |
| Docs (M1–M2, R1) | 1 | 2 | 0 | 0 |
| **Total checklist rows** | **4** | **10** | **2** | **2** |

Post–T-704c: totals **unchanged** (A3 stays PARTIAL, not PASS). A3 evidence quality **improved** (normal 99.5% on stable segment) but plant FA soak still open. **A1 plant MAE = CHƯA ĐO** (synth 0.3118 ≠ official).

**Hard blockers to claim DoD:** real plant MAE (A1 **CHƯA ĐO**), **plant** overflow sensitivity 100% (A2 residual), **plant** multi-hour FA/h (A3 residual — T-704c 0.0/h + normal 99.5% on short stable VP2 only), dual-annotation GT + leak-free real-only test set (D2–D4).

**What is already solid:** classical PRIMARY path + fail-safe unit proof (A4), backend tests/API smoke (B1–B2), docs honesty, scope hooks discipline (diff gate), synth/demo alarm timing within confirm+3s (T-705), T-704c calibrated+ORB-stable soak logged.

**Do not treat** synthetic MAE_% 0.3118 (T-312), fail-safe unit 0-normal (T-706), T-705 synth/demo cross→alarm **2.25–2.30 s**, **or** T-704c short stable-pose **0.0 /h** **as** field acceptance.
