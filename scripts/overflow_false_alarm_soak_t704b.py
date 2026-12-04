"""T-704b — False-alarm soak WITH real strip calibration (VP tank view).

Calibrates measurement strip + overflow/warn/low lines on
``datasets/overflow/raw/local_frames`` so OverflowLevelEngine returns mostly
``normal`` with confidence ≥ min_confidence. Then soaks Video Project 2 by
looping the ORB-stable prefix (scene cut ~frame 109 otherwise dominates
``calibration_lost`` — reported honestly if it appears).

Unknown / calibration_lost are NOT counted as false overflow.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.vision.overflow_drift import estimate_camera_drift  # noqa: E402
from src.vision.overflow_level import OverflowLevelEngine  # noqa: E402
from src.vision.overflow_monitor import OverflowMonitor  # noqa: E402

TZ = timezone(timedelta(hours=7))
VIDEO = ROOT / "data" / "videos" / "Video Project 2.mp4"
STILLS = ROOT / "datasets" / "overflow" / "raw" / "local_frames"
LOG_PATH = ROOT / "docs" / "overflow" / "logs" / "T-704b.log"
JSON_PATH = ROOT / "docs" / "overflow" / "logs" / "T-704b-results.json"
CFG_PATH = ROOT / "configs" / "overflow.yaml"
CALIB_OUT = ROOT / "data" / "overflow" / "calibrations" / "soak-t704b-vp2.json"

# Waterline-search best strip on local_frames (n_hi=5/7, mean_c≈0.70, occ=0).
STRIP = (0.50, 0.64, 0.30, 0.80)  # x0, x1, y0, y1
# Lines bracket waterline ~y=0.35 → level_pct ~65% (below warn 75).
OVERFLOW_Y, WARN_Y, LOW_Y = 0.10, 0.28, 0.82
MAX_FRAMES = 600
ALARM_STATUSES = ("alarm_overflow", "alarm_low", "warn")
FAULT_STATUSES = ("unknown", "calibration_lost")


def _now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %z")


def _imread(path: Path) -> Optional[np.ndarray]:
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _make_calib(width: int, height: int, camera_id: str = "soak-t704b-vp2") -> dict[str, Any]:
    x0, x1, y0, y1 = STRIP
    return {
        "schema_version": "1.0",
        "camera_id": camera_id,
        "image_size": {"width": int(width), "height": int(height)},
        "overflow_line": [[0.08, OVERFLOW_Y], [0.92, OVERFLOW_Y]],
        "warn_line": [[0.08, WARN_Y], [0.92, WARN_Y]],
        "low_line": [[0.08, LOW_Y], [0.92, LOW_Y]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
                "top_pct": 100.0,
                "bottom_pct": 0.0,
            }
        ],
        "floor_roi": None,
        "reference": {"image_path": "data/overflow/reference.jpg"},
    }


def _load_video_frames(path: Path) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0) or 1.0
    frames: list[np.ndarray] = []
    while True:
        ok, fr = cap.read()
        if not ok or fr is None:
            break
        frames.append(fr)
    cap.release()
    if not frames:
        raise RuntimeError(f"empty video {path}")
    return frames, fps


def _stable_end(frames: list[np.ndarray], ref: np.ndarray, *, max_drift_px: float) -> int:
    """Exclusive end of first contiguous ORB-ok segment vs reference."""
    end = 1
    for i in range(1, len(frames)):
        d = estimate_camera_drift(
            frames[i],
            ref,
            max_drift_px=float(max_drift_px),
            orb_min_matches=20,
        )
        if d.status != "ok":
            break
        end = i + 1
    return max(end, 1)


def _per_hour(count: int, duration_sec: float) -> Optional[float]:
    if duration_sec <= 0:
        return None
    return round(count / (duration_sec / 3600.0), 4)


def _confirm_stills(cfg: dict[str, Any]) -> dict[str, Any]:
    """Level-engine confirm on local_frames (no confirm_frames debounce)."""
    min_conf = float((cfg.get("measure") or {}).get("min_confidence", 0.60))
    paths = sorted(STILLS.glob("*.jpg")) + sorted(STILLS.glob("*.png"))
    eng = OverflowLevelEngine()
    rows: list[dict[str, Any]] = []
    n_normal = 0
    for p in paths:
        img = _imread(p)
        if img is None:
            continue
        h, w = img.shape[:2]
        # Fresh engine state per still — avoid temporal bleed across line probes.
        eng = OverflowLevelEngine()
        out = eng.update(img, _make_calib(w, h), cfg)
        if hasattr(out, "to_dict"):
            out = out.to_dict()
        st = str(out.get("status") or "unknown")
        conf = out.get("confidence")
        lp = out.get("level_pct")
        err = out.get("error")
        good = st == "normal" and isinstance(conf, (int, float)) and float(conf) >= min_conf
        n_normal += int(good)
        rows.append(
            {
                "name": p.name,
                "status": st,
                "confidence": None if conf is None else round(float(conf), 4),
                "level_pct": None if lp is None else round(float(lp), 4),
                "error": err,
                "normal_ge_min_conf": good,
            }
        )
    return {
        "n_normal_ge_min_conf": n_normal,
        "n_total": len(rows),
        "min_confidence": min_conf,
        "strip": list(STRIP),
        "lines": [OVERFLOW_Y, WARN_Y, LOW_Y],
        "rows": rows,
    }


def run(*, max_frames: int = MAX_FRAMES) -> dict[str, Any]:
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    interval = float((cfg.get("timing") or {}).get("interval_sec", 0.75))
    confirm = _confirm_stills(cfg)

    frames, fps = _load_video_frames(VIDEO)
    max_drift = float((cfg.get("health") or {}).get("max_drift_px", 8.0))
    stable_end = _stable_end(frames, frames[0], max_drift_px=max_drift)
    stable = frames[:stable_end]
    step = max(1, int(round(interval * fps)))
    if len(stable) >= 8:
        step = min(step, max(1, len(stable) // 8))
    indices = list(range(0, len(stable), step)) or [0]

    h, w = frames[0].shape[:2]
    calib = _make_calib(w, h)
    CALIB_OUT.parent.mkdir(parents=True, exist_ok=True)
    CALIB_OUT.write_text(json.dumps(calib, indent=2) + "\n", encoding="utf-8")

    mon = OverflowMonitor()
    mon.set_log_event(False)
    mon.set_calibration(calib, reference_bgr=frames[0].copy())

    hist: Counter[str] = Counter()
    entries: Counter[str] = Counter()
    err_hist: Counter[str] = Counter()
    prev: Optional[str] = None
    overflow_edges = 0
    prev_oa = False
    fault_frames = 0
    latencies: list[float] = []
    levels: list[float] = []
    frames_fed = 0
    media_ts = 0.0
    loop = 0
    t0 = time.perf_counter()

    while frames_fed < max_frames:
        for fi in indices:
            if frames_fed >= max_frames:
                break
            out = mon.analyze_frame(stable[fi], cfg=cfg, timestamp=media_ts, persist=False)
            status = str(out.get("status") or "unknown")
            hist[status] += 1
            err_hist[str(out.get("error") or "none")] += 1
            if prev is None or status != prev:
                entries[status] += 1
            oa = bool(out.get("overflow_alarm"))
            if oa and not prev_oa:
                overflow_edges += 1
            prev_oa = oa
            if status in FAULT_STATUSES:
                fault_frames += 1
            lat = out.get("latency_ms")
            if isinstance(lat, (int, float)):
                latencies.append(float(lat))
            lp = out.get("level_pct")
            if isinstance(lp, (int, float)):
                levels.append(float(lp))
            prev = status
            frames_fed += 1
            media_ts += interval
        loop += 1
        if loop > max_frames + 5:
            break

    duration = float(frames_fed) * interval
    hours = duration / 3600.0
    normal_n = int(hist.get("normal", 0))
    unk = int(hist.get("unknown", 0))
    cl = int(hist.get("calibration_lost", 0))
    fault_frac = (unk + cl) / frames_fed if frames_fed else 0.0
    normal_frac = normal_n / frames_fed if frames_fed else 0.0

    return {
        "task": "T-704b",
        "label": "false_alarm_soak_calibrated_strip",
        "assumption": (
            "VP2 ORB-stable prefix looped; presumed NORMAL (no overflow GT). "
            "Strip+lines tuned on local_frames for mostly normal@min_confidence. "
            "Alert enters = FA candidates; unknown/calib_lost reported separately."
        ),
        "calib": {
            "strip_roi_norm": list(STRIP),
            "overflow_y": OVERFLOW_Y,
            "warn_y": WARN_Y,
            "low_y": LOW_Y,
            "calib_path": str(CALIB_OUT.relative_to(ROOT)),
            "max_drift_px": max_drift,
            "stable_frame_end_exclusive": stable_end,
            "sample_indices": indices,
            "sample_step": step,
            "note": (
                "strip from waterline grid-search on local_frames; "
                "lines place level~65% (normal band); soak loops ORB-stable "
                "segment only (VP2 scene cut otherwise → calib_lost)"
            ),
        },
        "local_frames_confirm": confirm,
        "video": str(VIDEO.relative_to(ROOT)),
        "interval_sec": interval,
        "frames_fed": frames_fed,
        "loops": loop,
        "media_duration_sec": round(duration, 3),
        "wall_clock_sec": round(time.perf_counter() - t0, 3),
        "hours": round(hours, 6),
        "status_hist": dict(hist),
        "entries": {k: entries[k] for k in sorted(entries)},
        "error_hist_top": dict(err_hist.most_common(8)),
        "overflow_alarm_edges": overflow_edges,
        "fault_frames": fault_frames,
        "unknown_frames": unk,
        "calibration_lost_frames": cl,
        "unknown_plus_calib_lost_fraction": round(fault_frac, 4),
        "normal_fraction": round(normal_frac, 4),
        "mean_latency_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "mean_level_pct": round(sum(levels) / len(levels), 3) if levels else None,
        "false_overflow_per_hour": _per_hour(entries.get("alarm_overflow", 0), duration),
        "false_alarm_low_per_hour": _per_hour(entries.get("alarm_low", 0), duration),
        "false_warn_per_hour": _per_hour(entries.get("warn", 0), duration),
        "false_any_alert_enters_per_hour": _per_hour(
            sum(entries.get(s, 0) for s in ALARM_STATUSES), duration
        ),
        "prior_t704_note": (
            "T-704 default strip: 0 alert enters / 0.251h but unknown=916 "
            "calib_lost=276 (strip_occluded dominant) — not fair SPEC claim."
        ),
    }


def _write(result: dict[str, Any]) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = result["calib"]
    conf = result["local_frames_confirm"]
    lines = [
        f"T-704b false-alarm soak (calibrated strip) — {_now()}",
        f"assumption: {result['assumption']}",
        (
            f"calib strip_roi={c['strip_roi_norm']} "
            f"overflow/warn/low_y={c['overflow_y']}/{c['warn_y']}/{c['low_y']} "
            f"stable_end={c['stable_frame_end_exclusive']} step={c['sample_step']} "
            f"n_sample_idx={len(c['sample_indices'])}"
        ),
        (
            f"local_frames_confirm normal_ge_min_conf="
            f"{conf['n_normal_ge_min_conf']}/{conf['n_total']} "
            f"(min_confidence={conf['min_confidence']})"
        ),
        (
            f"interval_sec={result['interval_sec']} frames={result['frames_fed']} "
            f"media_duration_sec={result['media_duration_sec']} hours={result['hours']} "
            f"wall_clock_sec={result['wall_clock_sec']} loops={result['loops']}"
        ),
        f"video={result['video']}",
        f"status_hist={result['status_hist']}",
        (
            f"entries={result['entries']} overflow_alarm_edges={result['overflow_alarm_edges']} "
            f"fault_frames={result['fault_frames']}"
        ),
        (
            f"unknown={result['unknown_frames']} calib_lost={result['calibration_lost_frames']} "
            f"unknown+calib_lost_fraction={result['unknown_plus_calib_lost_fraction']} "
            f"normal_fraction={result['normal_fraction']}"
        ),
        f"mean_latency_ms={result['mean_latency_ms']} mean_level_pct={result['mean_level_pct']}",
        f"false_overflow_per_hour={result['false_overflow_per_hour']}",
        f"false_alarm_low_per_hour={result['false_alarm_low_per_hour']}",
        f"false_warn_per_hour={result['false_warn_per_hour']}",
        f"false_any_alert_enters_per_hour={result['false_any_alert_enters_per_hour']}",
        f"error_hist_top={result['error_hist_top']}",
        f"prior: {result['prior_t704_note']}",
        (
            "caveat: short soak on ORB-stable VP2 prefix; SPEC ≤1/h still PARTIAL "
            "vs operator plant trial."
        ),
        f"results_json: {JSON_PATH.relative_to(ROOT).as_posix()}",
        "",
    ]
    text = "\n".join(lines)
    LOG_PATH.write_text(text, encoding="utf-8")
    JSON_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(text)


def main() -> int:
    max_frames = MAX_FRAMES
    if len(sys.argv) > 1:
        max_frames = int(sys.argv[1])
    result = run(max_frames=max_frames)
    _write(result)
    confirm = result["local_frames_confirm"]
    if confirm["n_normal_ge_min_conf"] < max(1, confirm["n_total"] // 2):
        print("ERROR: strip calib failed stills confirm (need mostly normal)", file=sys.stderr)
        return 2
    if result["frames_fed"] == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
