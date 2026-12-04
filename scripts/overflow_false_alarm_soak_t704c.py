"""T-704c — FA soak with VP2 first-frame ORB reference (fixes T-704b calib_lost).

Saves first Video Project 2 frame as reference image + ORB descriptors, locks
strip [0.55,0.65]x[0.30,0.65] (T-704b lines), runs ≤600-frame presumed-normal
soak. Drift uses proper same-camera reference (no max_drift bypass).
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Optional

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.vision.overflow_drift import estimate_camera_drift  # noqa: E402
from src.vision.overflow_monitor import OverflowMonitor  # noqa: E402

TZ = timezone(timedelta(hours=7))
VIDEO = ROOT / "data" / "videos" / "Video Project 2.mp4"
REF_JPG = ROOT / "data" / "overflow" / "reference_t704c.jpg"
REF_ORB = ROOT / "data" / "overflow" / "reference_t704c_orb.npz"
LOG_PATH = ROOT / "docs" / "overflow" / "logs" / "T-704c.log"
JSON_PATH = ROOT / "docs" / "overflow" / "logs" / "T-704c-results.json"
CFG_PATH = ROOT / "configs" / "overflow.yaml"

# Prefer task strip; lines reuse T-704b heuristic.
STRIP = (0.55, 0.65, 0.30, 0.65)  # x0,x1,y0,y1
OVERFLOW_Y, WARN_Y, LOW_Y = 0.22, 0.34, 0.62
MAX_FRAMES = 600
ALARM_STATUSES = ("alarm_overflow", "alarm_low", "warn")
FAULT_STATUSES = ("unknown", "calibration_lost")


def _stable_end(frames: list[np.ndarray], ref: np.ndarray, *, max_drift_px: float) -> int:
    """Exclusive end index of first contiguous ORB-ok segment vs reference.

    VP2 cuts scene ~frame 109; soaking past the cut yields insufficient_orb_matches
    even with a correct first-frame reference (T-704b failure mode).
    """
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


def _now() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S %z")


def _make_calib(width: int, height: int) -> dict[str, Any]:
    x0, x1, y0, y1 = STRIP
    return {
        "schema_version": "1.0",
        "camera_id": "soak-t704c-vp2",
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
        "reference": {
            "image_path": "data/overflow/reference_t704c.jpg",
            "orb_descriptors_path": "data/overflow/reference_t704c_orb.npz",
        },
    }


def _save_reference(frame: np.ndarray) -> dict[str, Any]:
    REF_JPG.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", frame)
    if not ok:
        raise RuntimeError("imencode reference failed")
    buf.tofile(str(REF_JPG))
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    orb = cv2.ORB_create(nfeatures=800)
    kp, des = orb.detectAndCompute(gray, None)
    pts = (
        np.asarray([k.pt for k in kp], dtype=np.float32)
        if kp
        else np.zeros((0, 2), dtype=np.float32)
    )
    np.savez_compressed(
        str(REF_ORB),
        descriptors=des if des is not None else np.zeros((0, 32), dtype=np.uint8),
        keypoints=pts,
        n_keypoints=np.asarray([len(kp) if kp else 0], dtype=np.int32),
    )
    return {
        "image_path": str(REF_JPG.relative_to(ROOT)),
        "orb_path": str(REF_ORB.relative_to(ROOT)),
        "n_keypoints": int(len(kp) if kp else 0),
        "shape": list(frame.shape),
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


def _per_hour(count: int, duration_sec: float) -> Optional[float]:
    if duration_sec <= 0:
        return None
    return round(count / (duration_sec / 3600.0), 4)


def run(*, max_frames: int = MAX_FRAMES) -> dict[str, Any]:
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    interval = float((cfg.get("timing") or {}).get("interval_sec", 0.75))
    frames, fps = _load_video_frames(VIDEO)
    max_drift = float((cfg.get("health") or {}).get("max_drift_px", 8.0))
    ref_meta = _save_reference(frames[0])
    stable_end = _stable_end(frames, frames[0], max_drift_px=max_drift)
    stable = frames[:stable_end]
    step = max(1, int(round(interval * fps)))
    # Prefer denser sampling inside the stable pose so clear_frames can settle.
    if len(stable) >= 8:
        step = min(step, max(1, len(stable) // 8))
    indices = list(range(0, len(stable), step)) or [0]

    h, w = frames[0].shape[:2]
    calib = _make_calib(w, h)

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
            out = mon.analyze_frame(
                stable[fi], cfg=cfg, timestamp=media_ts, persist=False
            )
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

    duration = media_ts  # last advance already counted
    # media_ts after N frames = N * interval; duration of soak coverage
    duration = float(frames_fed) * interval
    hours = duration / 3600.0
    normal_n = int(hist.get("normal", 0))
    unk = int(hist.get("unknown", 0))
    cl = int(hist.get("calibration_lost", 0))
    fault_frac = (unk + cl) / frames_fed if frames_fed else 0.0
    normal_frac = normal_n / frames_fed if frames_fed else 0.0
    fo = _per_hour(entries.get("alarm_overflow", 0), duration)
    fl = _per_hour(entries.get("alarm_low", 0), duration)
    fw = _per_hour(entries.get("warn", 0), duration)
    any_a = _per_hour(sum(entries.get(s, 0) for s in ALARM_STATUSES), duration)

    result = {
        "task": "T-704c",
        "label": "false_alarm_soak_vp2_self_reference_orb",
        "assumption": (
            "VP2 loop presumed NORMAL; first VP2 frame saved as ORB reference. "
            "Alert enters = FA candidates. No ruler GT. Drift enabled (proper ref)."
        ),
        "calib": {
            "strip_roi_norm": list(STRIP),
            "overflow_y": OVERFLOW_Y,
            "warn_y": WARN_Y,
            "low_y": LOW_Y,
            "reference": ref_meta,
            "max_drift_px": max_drift,
            "stable_frame_end_exclusive": stable_end,
            "sample_indices": indices,
            "sample_step": step,
            "note": (
                "same-camera first-frame ref; drift ENABLED; "
                "soak loops only ORB-stable segment before scene cut"
            ),
        },
        "video": str(VIDEO.relative_to(ROOT)),
        "interval_sec": interval,
        "frames_fed": frames_fed,
        "loops": loop,
        "media_duration_sec": round(duration, 3),
        "wall_clock_sec": round(time.perf_counter() - t0, 3),
        "status_hist": dict(hist),
        "entries": {k: entries[k] for k in sorted(entries)},
        "error_hist_top": dict(err_hist.most_common(8)),
        "overflow_alarm_edges": overflow_edges,
        "fault_frames": fault_frames,
        "unknown_plus_calib_lost_fraction": round(fault_frac, 4),
        "normal_fraction": round(normal_frac, 4),
        "mean_latency_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "mean_level_pct": round(sum(levels) / len(levels), 3) if levels else None,
        "false_overflow_per_hour": fo,
        "false_alarm_low_per_hour": fl,
        "false_warn_per_hour": fw,
        "false_any_alarmish_per_hour": any_a,
        "hours": round(hours, 6),
    }
    return result


def _write(result: dict[str, Any]) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    c = result["calib"]
    lines = [
        f"T-704c false-alarm soak (VP2 self-ref ORB) — {_now()}",
        f"assumption: {result['assumption']}",
        (
            f"calib strip_roi={c['strip_roi_norm']} "
            f"overflow/warn/low_y={c['overflow_y']}/{c['warn_y']}/{c['low_y']} "
            f"ref={c['reference']['image_path']} orb_kp={c['reference']['n_keypoints']} "
            f"max_drift_px={c['max_drift_px']} (enabled) "
            f"stable_end={c['stable_frame_end_exclusive']} step={c['sample_step']} "
            f"n_sample_idx={len(c['sample_indices'])}"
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
            f"unknown+calib_lost_fraction={result['unknown_plus_calib_lost_fraction']} "
            f"normal_fraction={result['normal_fraction']}"
        ),
        f"mean_latency_ms={result['mean_latency_ms']} mean_level_pct={result['mean_level_pct']}",
        f"false_overflow_per_hour={result['false_overflow_per_hour']}",
        f"false_alarm_low_per_hour={result['false_alarm_low_per_hour']}",
        f"false_warn_per_hour={result['false_warn_per_hour']}",
        f"false_any_alarmish_per_hour={result['false_any_alarmish_per_hour']}",
        f"error_hist_top={result['error_hist_top']}",
        (
            "caveat: short soak (≤600 fr); first-frame ORB ref fixes T-704b "
            "insufficient_orb_matches; SPEC ≤1/h still PARTIAL vs plant."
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
    max_frames = min(max_frames, MAX_FRAMES)
    result = run(max_frames=max_frames)
    _write(result)
    if result["frames_fed"] == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
