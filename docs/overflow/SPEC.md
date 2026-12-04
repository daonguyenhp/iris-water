# Overflow Monitor Specification

## Scope and invariants
- Fixed-camera, user-calibrated water-level monitoring; measurement strips are the geometric reference.
- Processing, evidence, and storage remain on-premises.
- Fail-safe invariant: uncertainty is never reported as `normal`.
- `unknown` is observable/processable uncertainty and does **not** trigger an overflow alarm.
- `calibration_lost` means the scene no longer matches calibration and is never `normal`.

## Business states
| Status | Meaning | Overflow alarm |
|---|---|---|
| `normal` | Valid level between low and warn thresholds | No |
| `warn` | Valid level at/above warn and below overflow | No |
| `alarm_overflow` | Valid level at/above overflow after timing rules | Yes |
| `alarm_low` | Valid level at/below low after timing rules | No |
| `unknown` | Measurement/confidence insufficient | No |
| `calibration_lost` | Reference/geometry health check failed | No; raise calibration fault |

## Calibration JSON
Coordinates are normalized `[x, y]` in `[0,1]`; lines are two-point arrays and ROIs are polygons.
```json
{
  "schema_version": "1.0",
  "camera_id": "wwtp-camera-01",
  "image_size": {"width": 1920, "height": 1080},
  "overflow_line": [[0.10, 0.25], [0.90, 0.25]],
  "warn_line": [[0.10, 0.38], [0.90, 0.38]],
  "low_line": [[0.10, 0.82], [0.90, 0.82]],
  "measurement_strips": [
    {"id": "strip-1", "roi": [[0.08,0.20],[0.18,0.20],[0.18,0.90],[0.08,0.90]], "top_pct": 100, "bottom_pct": 0}
  ],
  "floor_roi": null,
  "reference": {"image_path": "data/overflow/reference.jpg", "orb_descriptors_path": "data/overflow/reference_orb.npz"}
}
```
`floor_roi` is optional. `reference` must provide a reference image; persisted ORB descriptors are optional and regenerable.

## Runtime result and event JSON
```json
{
  "level_pct": 73.4,
  "rate": 1.8,
  "confidence": 0.91,
  "status": "warn",
  "latency_ms": 84.2,
  "error": null
}
```
`rate` is percentage-points/minute. On processing failure, set `status` to `unknown` or
`calibration_lost`, keep `error`, and never substitute a normal result.
```json
{
  "event_id": "overflow-20261204-000001",
  "source": "wwtp-camera-01",
  "timestamp": "2026-12-04T13:53:00+07:00",
  "event_type": "water_level",
  "result": {"level_pct": 73.4, "rate": 1.8, "confidence": 0.91, "status": "warn"},
  "evidence_path": "data/overflow/evidence/overflow-20261204-000001.jpg"
}
```

## API
- `GET /api/overflow/status` — latest result, monitor health, and calibration availability.
- `GET /api/overflow/calibration` — current calibration.
- `POST /api/overflow/calibration` — validate and atomically replace calibration.
- `POST /api/overflow/monitor` — enable/disable monitoring and event logging.
- `POST /api/overflow/image` — analyze one uploaded image and return a runtime result.
- `GET /api/overflow/overlay` — latest annotated JPEG; `404` when unavailable.

## Default configuration (`configs/overflow.yaml`)
These are the canonical defaults to mirror under the named YAML groups:
- `levels`: `overflow_pct: 90`, `warn_pct: 75`, `low_pct: 10`.
- `timing`: `confirm_frames: 3`, `clear_frames: 5`, `cooldown_sec: 60`, `interval_sec: 0.75`.
- `rate`: `window_sec: 30`, `warn_pct_per_min: 5.0`.
- `hysteresis`: `level_pct: 3.0`.
- `measure`: `min_confidence: 0.60`, `strip_min_valid: 1`, `smoothing_window: 5`.
- `health`: `orb_min_matches: 20`, `orb_min_inlier_ratio: 0.40`, `max_drift_px: 8.0`, `max_frame_age_sec: 5`.
- `floor_water`: `enabled: false`, `min_coverage_pct: 5.0`, `confirm_frames: 3`.

## Acceptance criteria
- Dataset/evaluation report demonstrates water-level MAE `<= 5%`.
- Overflow test set sensitivity is `100%`; measured false overflow alarms are `<= 1/hour`.
- Fault injection proves uncertain inputs never become `normal` and `unknown` never raises overflow.
- Reference displacement/occlusion produces `calibration_lost`.
- End-to-end CPU benchmark, including overlay generation, sustains `>= 1 FPS`.
- API contract tests cover calibration validation, all states, evidence paths, and errors.
