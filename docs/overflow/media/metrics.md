# Overflow metrics placeholders (T-604)

> Chỉ số đã đo từ log thật. Không điền số giả. Chart: [`metrics_latency.svg`](metrics_latency.svg).

| Metric | Value | Source | Notes |
|---|---|---|---|
| Classical mean latency | **≈18.5 ms/frame** | `docs/overflow/logs/T-301.log` | Benchmark 10 images, failed=0 |
| Synthetic MAE % (T-312) | **0.3118 %** | `docs/overflow/logs/T-312.log` | n=54; was T-309s **7.6745**; NOT official / not SPEC |
| Synthetic MAE px (T-312) | **2.29 px** | T-312.log | was T-309s **58.07**; same 54 pairs |
| Synthetic eval latency (T-312) | **~23.5 ms/frame** | T-312.log | Classical on synthetic levels |
| Real-level MAE % | **CHƯA ĐO** | — | No GT on `local_frames` / plant video |
| Fail-safe: `normal` under fault | **0** | T-706 | Unit/injected fault |
| False overflow alarm / hour | **0.0 /h** (PARTIAL) | T-704.log; T-704b.log | T-704: 0 alerts / **0.5 h** but unk=1701+calib=699. T-704b calibrated: 0 alerts / **0.125 h**; normal=99.5%; unk+calib=**0.005** — **not** plant acceptance |
| Overflow sensitivity (plant / A2) | **CHƯA ĐO** | — | SPEC 100% on labeled plant still open |
| Synth/demo cross→alarm (T-705) | **2.250–2.300 s** | `docs/overflow/logs/T-705.log` | within confirm_sec+3 (budget 5.250); 3/3; **NOT real plant** |
| End-to-end FPS (≥1) | **PARTIAL** | T-704 VP2 ~183.7 ms / livephoto ~44.8 ms | Classical-alone T-301 ~18.5 ms; soak includes overlay I/O |

Acceptance from SPEC remains unmet until **real-level** MAE ≤5%, **plant** sensitivity 100%, and a calibrated plant FA soak (not default-strip / mostly-unknown) confirm ≤1/hour. T-312 / T-705 synthetic·demo numbers do **not** close that gap (NOT official).
