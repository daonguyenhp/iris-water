# Overflow Operator Guide (T-606)

On-prem WWTP water-level monitor. Fixed camera + user calibration. Processing stays local.

## Quick start

1. Open Overview → **Overflow / mực nước** panel.  
2. If empty: use CTA **Vẽ vạch mực nước để bắt đầu** → calibration wizard.  
3. Enable monitor after a successful Save.  
4. Watch status badge + gauge; events appear under water-level history.

APIs (internal): `/api/vision/overflow/{status,calibration,monitor,image,overlay}`.

## Calibration (wizard 6 steps)

Order matters (Y down: overflow above warn above low):

1. **Overflow line** — rim / spill threshold.  
2. **Warn line** — early warning; mean-y between overflow and low.  
3. **Low line** — dry / low-level threshold.  
4. **Measurement strip(s)** — ≥1 vertical ROI on the staff/wall band (`top_pct`/`bottom_pct`).  
5. **Floor ROI** — optional wet-floor polygon, or **Skip**.  
6. **Confirm** — camera id, reference freeze/upload → **Save calibration**.

Tips:

- Prefer a sharp, well-lit freeze with the strip visible.  
- After camera bump or mount move → **recalibrate**; do not trust old geometry.  
- Destructive replace asks: **Replace calibration for '{camera_id}'?**

Schema: SPEC Calibration JSON `1.0` (normalized coordinates).

## Thresholds & timing (defaults)

From `configs/overflow.yaml` (tunable; restart/reload per deploy practice):

| Knob | Default | Meaning |
|---|---|---|
| `levels.overflow_pct` | 90 | Enter overflow band |
| `levels.warn_pct` | 75 | Enter warn band |
| `levels.low_pct` | 10 | Enter low band |
| `hysteresis.level_pct` | 3.0 | Exit band offset |
| `timing.confirm_frames` | 3 | Frames before escalate |
| `timing.clear_frames` | 5 | Frames before clear |
| `timing.cooldown_sec` | 60 | Alarm re-arm cool-down |
| `measure.min_confidence` | 0.60 | Below → treat as uncertain |
| `rate.warn_pct_per_min` | 5.0 | Fast-rise warn flag |

Do not lower `confirm_frames` / raise sensitivity in production without a measured false-alarm soak (**CHƯA ĐO** today).

## Status meanings

| Status | Operator action | Overflow alarm? |
|---|---|---|
| `normal` | Monitor only | No |
| `warn` | Check basin / inflow | No |
| `alarm_overflow` | Follow plant overflow SOP | **Yes** |
| `alarm_low` | Check dry-run / outlet | No |
| `unknown` | Inspect view; wait or clean lens; **do not treat as safe normal** | No |
| `calibration_lost` | Recalibrate; check mount / reference | No (calib fault) |

## Unknown & calibration_lost handling

- **Fail-safe:** uncertainty is never reported as `normal`.  
- **`unknown`:** measurement/confidence insufficient (blur, glare, foam, strip occlusion, soft health fail). Observable; **does not** raise overflow. Clear when confidence recovers.  
- **`calibration_lost`:** missing calib, missing reference, or hard camera drift vs reference. Block level trust until recalibration.  
- Overlay may show gray HUD / vignette in demos for `unknown` — treat as “no valid level,” not “level OK.”

## Day-to-day checks

- Reference image still matches scene (no big pan/zoom).  
- Strip ROI still covers the gauge band.  
- Events show evidence JPEG path when alarms fire.  
- If status sticks on `unknown`: clean lens, lighting, then recalibrate if needed.

## What is not proven yet

Real-level MAE, false-alarm/hour, and labeled sensitivity remain **CHƯA ĐO** (see `REPORT.md`, `media/metrics.md`). Operate with plant SOP backup until those are measured.
