# Overflow Decisions

## Locked design direction

Trạng thái: **LOCKED**

- Camera cố định (fixed-camera) để giữ hình học quan sát ổn định.
- Người dùng thực hiện hiệu chuẩn (user calibration) trước khi đo.
- Dùng dải đo (measurement strip) làm tham chiếu trực quan và quy đổi mức nước.
- Xác định đường mặt nước (waterline) bằng phương pháp classical/hybrid.
- Fail-safe: khi không chắc chắn, kết quả phải là `unknown`; khi mất hiệu chuẩn, kết quả phải là `calibration_lost`.
- `unknown` và `calibration_lost` tuyệt đối không được báo là `normal`.

Lý do: ưu tiên kết quả có thể kiểm chứng, vận hành on-prem và không che giấu trạng thái bất định thành trạng thái bình thường.

## T-000 skill fallbacks

- Ponytail is missing: use project rules §1 for orchestration guidance.
- Graphify-out is missing: use the CODEMAP script for code mapping.

## D-ROOT — Canonical overflow root

Trạng thái: **LOCKED**

- Canonical root for ALL overflow work is `.worktrees\overflow` (full checkout of Project-monitoring-model on `feat/overflow-detector`).
- Full path: `f:\04_Hcmut\261\261_Đồ án Đa ngành AIOT\hcmut_aiiot\.worktrees\overflow`.
- NEVER write overflow code/docs into primary `...\hcmut_aiiot\Project-monitoring-model` while it is on `feat/debris-detector`.

Lý do: layout audit 2026-04-04.

## D-GIT-WT — Dedicated overflow worktree

Trạng thái: **LOCKED**

- Phát triển overflow trên worktree riêng tại `f:\04_Hcmut\261\261_Đồ án Đa ngành AIOT\hcmut_aiiot\.worktrees\overflow`.
- Worktree dùng nhánh `feat/overflow-detector` tạo từ `main`.

Lý do: công việc debris đang chạy song song trên checkout chính; worktree riêng tránh chuyển nhánh hoặc làm xáo trộn thay đổi debris.

## D-METHOD-A — Classical PRIMARY (quality gate)

Trạng thái: **LOCKED**

- Method `classical` (Baseline A / T-301) is **PRIMARY**.
- Evidence: 6/6 unit tests PASS; mean latency ≈18.5 ms/frame; synthetic MAE 0.000; real-level MAE = **CHƯA ĐO**.
- Segmentation Baseline B stays **deferred** until real-level MAE is measured.
- Do **not** flip PRIMARY away from classical without new measured evidence.

Lý do: quality gate — ship the working classical path; no method flip on unmeasured real MAE.

## D-VENV — Primary venv for overflow tests

Trạng thái: **LOCKED**

- Run overflow tests with primary `Project-monitoring-model\.venv` (has cv2).
- cwd = worktree (`.worktrees\overflow`).
- Worktree `.venv` is incomplete (missing cv2); do not rely on it for vision tests.

Lý do: T-405 unblock — worktree venv lacks OpenCV; primary checkout venv already has cv2.

## D-VISION-INIT — Lazy `src/vision/__init__.py`

Trạng thái: **LOCKED**

- `src/vision/__init__.py` uses lazy `__getattr__` so importing overflow tests does not eagerly load foam/cv2.
- Allowed shared hook with other vision modules.
- Do **not** revert to eager imports without evidence that lazy loading breaks a real consumer.

Lý do: T-405 — eager foam import pulled cv2 and blocked overflow unit tests under incomplete worktree venv.

## D-LAZY-PKG — Lazy `src/utils` + `src/api` `__init__`

Trạng thái: **LOCKED**

- `src/utils/__init__.py` and `src/api/__init__.py` use lazy `__getattr__` so the offline/ssl harness does not hit `TypeError` (ssl seeing a patched `socket.socket`).
- Shared package-init hook pattern with `D-VISION-INIT`.
- Do **not** revert to eager imports without evidence that lazy loading breaks a real consumer.

Lý do: T-707-import-fix — eager utils/api init pulled torch/asyncio/fastapi → ssl under offline socket patch.
