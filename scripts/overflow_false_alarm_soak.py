"""T-704 — False-alarm soak on local/normal tank footage (no ruler GT).

Runs OverflowMonitor.analyze_frame on assumed-normal media with a default
measurement strip + first-frame reference. Counts warn / alarm_overflow /
alarm_low status *entries*; unknown / calibration_lost are logged separately
and are NOT counted as false overflow.

Duration = sum of media timestamps actually fed (looped clips). Rates are
FA / hour = entries / (duration_sec / 3600). No invented numbers.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator, Optional
from zoneinfo import ZoneInfo

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.vision.overflow_monitor import OverflowMonitor  # noqa: E402

CFG_PATH = ROOT / "configs" / "overflow.yaml"
LOG_PATH = ROOT / "docs" / "overflow" / "logs" / "T-704.log"
JSON_PATH = ROOT / "docs" / "overflow" / "logs" / "T-704-results.json"

# Assumed-normal sources (exclude scripted docs demo).
VIDEO_SOURCES = [
    ROOT / "data" / "videos" / "Video Project 2.mp4",
    ROOT / "datasets" / "overflow" / "raw" / "level_videos" / "01_livephoto_water_tank.mp4",
]
STILL_DIRS = [
    ROOT / "datasets" / "overflow" / "raw" / "local_frames",
    ROOT
    / "datasets"
    / "overflow"
    / "raw"
    / "level_video_frames"
    / "01_livephoto_water_tank",
    ROOT
    / "datasets"
    / "overflow"
    / "raw"
    / "level_video_frames"
    / "local_video_project_2",
]
# Scripted rising-level demo — must not enter false-alarm aggregate.
SKIP_NAME_FRAGMENTS = ("local_docs_demo", "demo.mp4")

ALARM_STATUSES = ("alarm_overflow", "alarm_low", "warn")
FAULT_STATUSES = ("unknown", "calibration_lost")

DEFAULT_TARGET_SEC = 900.0  # 15 min media-time soak via loop


@dataclass
class SourceResult:
    name: str
    kind: str  # video | stills
    path: str
    frames_fed: int
    media_duration_sec: float
    loops: int
    status_hist: dict[str, int]
    entries: dict[str, int]  # transitions into status
    overflow_alarm_edges: int
    fault_frames: int
    error_hist: dict[str, int]
    mean_latency_ms: float
    mean_level_pct: Optional[float]
    notes: str = ""


@dataclass
class SoakSummary:
    task: str = "T-704"
    label: str = "false_alarm_soak_normal_footage"
    assumption: str = (
        "Footage treated as NORMAL (no labeled overflow); "
        "any alarm_overflow/alarm_low/warn entry = false alarm candidate. "
        "Default strip calib (docs proportions); first frame = ORB reference. "
        "No ruler GT."
    )
    interval_sec: float = 0.0
    target_sec: float = 0.0
    wall_clock_sec: float = 0.0
    sources: list[SourceResult] = field(default_factory=list)
    # Aggregate over video sources only (stills reported separately; avoid double-count).
    agg_frames: int = 0
    agg_duration_sec: float = 0.0
    agg_status_hist: dict[str, int] = field(default_factory=dict)
    agg_entries: dict[str, int] = field(default_factory=dict)
    agg_overflow_alarm_edges: int = 0
    agg_fault_frames: int = 0
    agg_error_hist: dict[str, int] = field(default_factory=dict)
    false_overflow_per_hour: Optional[float] = None
    false_alarm_low_per_hour: Optional[float] = None
    false_warn_per_hour: Optional[float] = None
    false_any_alarmish_per_hour: Optional[float] = None
    stills_frames: int = 0
    stills_duration_sec: float = 0.0
    stills_entries: dict[str, int] = field(default_factory=dict)


def _now_local() -> str:
    return datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).strftime("%Y-%m-%d %H:%M:%S %Z")


def _imread(path: Path) -> Optional[np.ndarray]:
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _default_calib(width: int, height: int, camera_id: str) -> dict[str, Any]:
    """Reasonable vertical strip on left tank wall (docs/media proportions)."""
    return {
        "schema_version": "1.0",
        "camera_id": camera_id,
        "image_size": {"width": int(width), "height": int(height)},
        "overflow_line": [[0.08, 0.28], [0.92, 0.28]],
        "warn_line": [[0.08, 0.40], [0.92, 0.40]],
        "low_line": [[0.08, 0.78], [0.92, 0.78]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [
                    [0.10, 0.22],
                    [0.18, 0.22],
                    [0.18, 0.88],
                    [0.10, 0.88],
                ],
                "top_pct": 100.0,
                "bottom_pct": 0.0,
            }
        ],
        "floor_roi": None,
        "reference": {"image_path": "data/overflow/reference.jpg"},
    }


def _should_skip(path: Path) -> bool:
    low = path.as_posix().lower()
    return any(frag in low for frag in SKIP_NAME_FRAGMENTS)


def _load_video_frames(path: Path) -> tuple[list[np.ndarray], float]:
    """Decode all frames once; return (frames, fps)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open video: {path}")
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
    if fps <= 1e-6:
        fps = 1.0
    frames: list[np.ndarray] = []
    while True:
        ok, fr = cap.read()
        if not ok or fr is None:
            break
        frames.append(fr)
    cap.release()
    if not frames:
        raise RuntimeError(f"empty video: {path}")
    return frames, fps


def _iter_video_samples(
    path: Path,
    *,
    interval_sec: float,
    target_sec: float,
) -> Iterator[tuple[np.ndarray, float, int]]:
    """Yield (frame, media_ts, loop_idx) sampled at interval_sec; loop to target_sec."""
    frames, fps = _load_video_frames(path)
    step = max(1, int(round(interval_sec * fps)))
    indices = list(range(0, len(frames), step))
    if not indices:
        indices = [0]
    media_ts = 0.0
    loop = 0
    while media_ts < target_sec:
        for fi in indices:
            if media_ts >= target_sec:
                break
            yield frames[fi], media_ts, loop
            media_ts += interval_sec
        loop += 1
        if loop > int(target_sec / interval_sec) + 5:
            break


def _iter_stills(
    directory: Path,
    *,
    interval_sec: float,
) -> Iterator[tuple[np.ndarray, float, int]]:
    paths = sorted(directory.glob("*.jpg")) + sorted(directory.glob("*.png"))
    paths = [p for p in paths if not _should_skip(p)]
    for i, p in enumerate(paths):
        img = _imread(p)
        if img is None:
            continue
        yield img, i * interval_sec, 0


def _run_source(
    *,
    name: str,
    kind: str,
    path: Path,
    frames_iter: Iterator[tuple[np.ndarray, float, int]],
    cfg: dict[str, Any],
    camera_id: str,
) -> SourceResult:
    mon = OverflowMonitor()
    mon.set_log_event(False)
    hist: Counter[str] = Counter()
    entries: Counter[str] = Counter()
    err_hist: Counter[str] = Counter()
    prev: Optional[str] = None
    overflow_edges = 0
    prev_overflow_alarm = False
    fault_frames = 0
    latencies: list[float] = []
    levels: list[float] = []
    frames_fed = 0
    last_ts = 0.0
    max_loop = 0
    calib_set = False

    for frame, ts, loop in frames_iter:
        if not calib_set:
            h, w = frame.shape[:2]
            mon.set_calibration(
                _default_calib(w, h, camera_id),
                reference_bgr=frame.copy(),
            )
            calib_set = True
        out = mon.analyze_frame(frame, cfg=cfg, timestamp=ts, persist=False)
        status = str(out.get("status") or "unknown")
        hist[status] += 1
        err_hist[str(out.get("error") or "none")] += 1
        if prev is None or status != prev:
            entries[status] += 1
        oa = bool(out.get("overflow_alarm"))
        if oa and not prev_overflow_alarm:
            overflow_edges += 1
        prev_overflow_alarm = oa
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
        last_ts = ts
        max_loop = max(max_loop, loop)

    duration = last_ts + float((cfg.get("timing") or {}).get("interval_sec", 0.75)) if frames_fed else 0.0
    mean_lat = sum(latencies) / len(latencies) if latencies else 0.0
    mean_lvl = sum(levels) / len(levels) if levels else None
    notes = ""
    if not calib_set:
        notes = "no_frames"
    elif frames_fed == 0:
        notes = "empty"
    rel = str(path)
    try:
        rel = str(path.relative_to(ROOT))
    except ValueError:
        pass
    return SourceResult(
        name=name,
        kind=kind,
        path=rel,
        frames_fed=frames_fed,
        media_duration_sec=round(duration, 3),
        loops=max_loop + 1 if frames_fed else 0,
        status_hist=dict(hist),
        entries={k: entries[k] for k in sorted(entries)},
        overflow_alarm_edges=overflow_edges,
        fault_frames=fault_frames,
        error_hist=dict(err_hist),
        mean_latency_ms=round(mean_lat, 3),
        mean_level_pct=None if mean_lvl is None else round(mean_lvl, 3),
        notes=notes,
    )


def _per_hour(count: int, duration_sec: float) -> Optional[float]:
    if duration_sec <= 0:
        return None
    return round(count / (duration_sec / 3600.0), 4)


def run(*, target_sec: float = DEFAULT_TARGET_SEC) -> SoakSummary:
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    interval = float((cfg.get("timing") or {}).get("interval_sec", 0.75))
    summary = SoakSummary(interval_sec=interval, target_sec=target_sec)
    t0 = time.perf_counter()

    for vp in VIDEO_SOURCES:
        if not vp.is_file() or _should_skip(vp):
            continue
        res = _run_source(
            name=vp.stem,
            kind="video",
            path=vp,
            frames_iter=_iter_video_samples(vp, interval_sec=interval, target_sec=target_sec),
            cfg=cfg,
            camera_id=f"soak-{vp.stem[:24]}",
        )
        summary.sources.append(res)

    for sd in STILL_DIRS:
        if not sd.is_dir() or _should_skip(sd):
            continue
        res = _run_source(
            name=sd.name,
            kind="stills",
            path=sd,
            frames_iter=_iter_stills(sd, interval_sec=interval),
            cfg=cfg,
            camera_id=f"soak-still-{sd.name[:20]}",
        )
        summary.sources.append(res)

    # Aggregate VIDEO sources for FA/h (looped soak). Stills are evidence-only.
    agg_hist: Counter[str] = Counter()
    agg_ent: Counter[str] = Counter()
    agg_err: Counter[str] = Counter()
    for s in summary.sources:
        if s.kind != "video":
            summary.stills_frames += s.frames_fed
            summary.stills_duration_sec += s.media_duration_sec
            for k, v in s.entries.items():
                summary.stills_entries[k] = summary.stills_entries.get(k, 0) + v
            continue
        summary.agg_frames += s.frames_fed
        summary.agg_duration_sec += s.media_duration_sec
        summary.agg_overflow_alarm_edges += s.overflow_alarm_edges
        summary.agg_fault_frames += s.fault_frames
        for k, v in s.status_hist.items():
            agg_hist[k] += v
        for k, v in s.entries.items():
            agg_ent[k] += v
        for k, v in s.error_hist.items():
            agg_err[k] += v

    summary.agg_status_hist = dict(agg_hist)
    summary.agg_entries = {k: agg_ent[k] for k in sorted(agg_ent)}
    summary.agg_error_hist = dict(agg_err)
    summary.agg_duration_sec = round(summary.agg_duration_sec, 3)
    summary.stills_duration_sec = round(summary.stills_duration_sec, 3)
    summary.false_overflow_per_hour = _per_hour(
        agg_ent.get("alarm_overflow", 0), summary.agg_duration_sec
    )
    summary.false_alarm_low_per_hour = _per_hour(
        agg_ent.get("alarm_low", 0), summary.agg_duration_sec
    )
    summary.false_warn_per_hour = _per_hour(agg_ent.get("warn", 0), summary.agg_duration_sec)
    any_alarmish = sum(agg_ent.get(s, 0) for s in ALARM_STATUSES)
    summary.false_any_alarmish_per_hour = _per_hour(any_alarmish, summary.agg_duration_sec)
    summary.wall_clock_sec = round(time.perf_counter() - t0, 3)
    return summary


def _write_log(summary: SoakSummary) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    lines.append(f"T-704 false-alarm soak — {_now_local()}")
    lines.append(f"assumption: {summary.assumption}")
    lines.append(
        f"interval_sec={summary.interval_sec} target_sec={summary.target_sec} "
        f"wall_clock_sec={summary.wall_clock_sec}"
    )
    lines.append("")
    for s in summary.sources:
        lines.append(
            f"[{s.kind}] {s.name} path={s.path} frames={s.frames_fed} "
            f"dur_s={s.media_duration_sec} loops={s.loops} "
            f"mean_lat_ms={s.mean_latency_ms} mean_level_pct={s.mean_level_pct}"
        )
        lines.append(f"  status_hist={s.status_hist}")
        lines.append(
            f"  entries={s.entries} overflow_alarm_edges={s.overflow_alarm_edges} "
            f"fault_frames={s.fault_frames} notes={s.notes or '-'}"
        )
        lines.append(f"  error_hist={s.error_hist}")
    lines.append("")
    lines.append("--- VIDEO aggregate (FA/h basis) ---")
    lines.append(
        f"frames={summary.agg_frames} duration_sec={summary.agg_duration_sec} "
        f"hours={round(summary.agg_duration_sec / 3600.0, 6)}"
    )
    lines.append(f"status_hist={summary.agg_status_hist}")
    lines.append(f"entries={summary.agg_entries}")
    lines.append(f"error_hist={summary.agg_error_hist}")
    lines.append(f"overflow_alarm_edges={summary.agg_overflow_alarm_edges}")
    lines.append(f"fault_frames={summary.agg_fault_frames} (NOT counted as false overflow)")
    lines.append(f"false_overflow_per_hour={summary.false_overflow_per_hour}")
    lines.append(f"false_alarm_low_per_hour={summary.false_alarm_low_per_hour}")
    lines.append(f"false_warn_per_hour={summary.false_warn_per_hour}")
    lines.append(f"false_any_alarmish_per_hour={summary.false_any_alarmish_per_hour}")
    lines.append("")
    lines.append("--- STILLS (not in FA/h aggregate; overlap risk with videos) ---")
    lines.append(
        f"frames={summary.stills_frames} duration_sec={summary.stills_duration_sec} "
        f"entries={summary.stills_entries}"
    )
    lines.append("")
    lines.append(
        "caveat: default strip calib; Video Project 2 often low_confidence→unknown; "
        "livephoto often strip_occluded; demo.mp4 excluded. "
        "0 alarm_* does NOT prove plant FA≤1/h under locked normal."
    )
    # Acceptance note
    fo = summary.false_overflow_per_hour
    if fo is None:
        lines.append("SPEC false-overflow ≤1/h: NO DATA")
    elif fo <= 1.0:
        lines.append(
            f"SPEC false-overflow ≤1/h: MET on this soak count ({fo}/h) — "
            "PARTIAL vs plant (fault-dominated; default calib)"
        )
    else:
        lines.append(f"SPEC false-overflow ≤1/h: FAIL on this soak ({fo}/h)")
    text = "\n".join(lines) + "\n"
    LOG_PATH.write_text(text, encoding="utf-8")
    payload = asdict(summary)
    JSON_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(text)


def main() -> int:
    target = DEFAULT_TARGET_SEC
    if len(sys.argv) > 1:
        target = float(sys.argv[1])
    summary = run(target_sec=target)
    _write_log(summary)
    if summary.agg_frames == 0:
        print("ERROR: no video frames processed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
