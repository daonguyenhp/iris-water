# Overflow Diagrams (T-603)

> Mermaid only. Layers match `OverflowMonitor` pipeline (`src/vision/overflow_monitor.py`).

## L0–L5 runtime pipeline

```mermaid
flowchart TD
  Frame[Camera / POST image frame] --> L0
  Calib[Calibration JSON 1.0] --> L0
  Ref[Reference image ORB] --> L0

  subgraph L0["L0 — Health + drift gate"]
    H[assess_frame_health]
    D[estimate_camera_drift]
    H --> Gate{health OK AND drift OK?}
    D --> Gate
  end

  Gate -->|no| FailSafe[status = unknown / calibration_lost<br/>never normal]
  Gate -->|yes| L1

  subgraph L14["L1–L4 — Level path"]
    L1[L1 waterline classical strip]
    L2[L2 y → level_pct calib math]
    L3[L3 temporal median + rate]
    L4[L4 rule engine hysteresis / confirm / cooldown]
    L1 --> L2 --> L3 --> L4
  end

  L4 --> L5
  subgraph L5["L5 — Optional floor water"]
    F[FloorWaterDetector if floor_water.enabled]
  end

  L5 --> Overlay[draw_overflow_overlay]
  Overlay --> API[API status + JPEG overlay + water_level event]
  FailSafe --> Overlay
```

### Layer map

| Layer | Module | Role |
|---|---|---|
| L0 | `overflow_health`, `overflow_drift` | Frame quality + camera pose vs reference |
| L1 | `overflow_waterline` | Classical strip waterline `y` |
| L2 | `overflow_calib_math` / level engine | Map `y` → `level_pct` |
| L3 | `overflow_temporal` | Median smooth + rate (pp/min) |
| L4 | `overflow_rules` | States + confirm/clear/cooldown; overflow alarm |
| L5 | `overflow_floor` | Optional wet-floor flag (default off) |

Fail-safe: L0 fail or missing calib → `unknown` / `calibration_lost`. Uncertainty is never reported as `normal`. `unknown` never raises overflow alarm.

## Calibration wizard flow

```mermaid
flowchart LR
  S1[1 overflow_line] --> S2[2 warn_line]
  S2 --> S3[3 low_line]
  S3 --> S4[4 measurement_strips ≥1]
  S4 --> S5[5 floor_roi optional / skip]
  S5 --> S6[6 confirm + Save]
  S6 --> POST["POST /api/vision/overflow/calibration"]
  POST -->|invalid| Err[Focus first error step]
  POST -->|ok| Live[Monitor uses new geometry]
```

Coordinates: normalized `[x,y] ∈ [0,1]`; image Y grows downward (overflow above warn above low).

## Business states

```mermaid
stateDiagram-v2
  [*] --> normal
  normal --> warn: level ≥ warn_pct
  warn --> alarm_overflow: level ≥ overflow_pct + confirm
  alarm_overflow --> warn: clear hysteresis
  warn --> normal: clear
  normal --> alarm_low: level ≤ low_pct + confirm
  alarm_low --> normal: clear
  normal --> unknown: low confidence / L0 soft fail
  warn --> unknown: measurement insufficient
  unknown --> normal: valid again
  [*] --> calibration_lost: missing calib / hard drift
  calibration_lost --> [*]: recalibrate
```
