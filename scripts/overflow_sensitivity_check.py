"""T-705 — Overflow sensitivity timing on rising-level media (synthetic/demo).

Feeds a known rising level past overflow_pct into OverflowRuleEngine and
measures REAL sim-seconds from threshold cross → status=alarm_overflow
(confirm_sec aware). Also replays the scripted demo.mp4 level schedule.

LABEL: synthetic / demo visualization — NOT real plant overflow.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.vision.overflow_rules import OverflowRuleEngine, rules_config_from_yaml  # noqa: E402

CFG_PATH = ROOT / "configs" / "overflow.yaml"
LOG_PATH = ROOT / "docs" / "overflow" / "logs" / "T-705.log"
JSON_PATH = ROOT / "docs" / "overflow" / "logs" / "T-705-results.json"
DEMO_MP4 = ROOT / "docs" / "overflow" / "media" / "demo.mp4"

# Must match scripts/overflow_make_docs_media.py demo schedule.
DEMO_FPS = 10
DEMO_DURATION_S = 15
DEMO_LEVEL_START = 35.0
DEMO_LEVEL_END = 96.0
DEMO_RISE_FRAC = 0.80


@dataclass
class TrialResult:
    name: str
    media_label: str  # synthetic | demo_scripted
    real_plant_overflow: bool
    overflow_pct: float
    confirm_sec: float
    interval_sec: float
    cross_frame: int
    cross_t_sec: float
    alarm_frame: Optional[int]
    alarm_t_sec: Optional[float]
    cross_to_alarm_sec: Optional[float]
    budget_sec: float  # confirm_sec + 3
    within_budget: bool
    sensitivity_detected: bool
    wall_clock_sec: float
    notes: str


def _demo_level_at_frame(i: int, n: int) -> tuple[float, bool]:
    """Scripted level for demo.mp4 frame i (0-based). Returns (level, force_unknown)."""
    t = i / max(1, n - 1)
    if t < DEMO_RISE_FRAC:
        level = DEMO_LEVEL_START + (DEMO_LEVEL_END - DEMO_LEVEL_START) * (t / DEMO_RISE_FRAC)
        return level, False
    return DEMO_LEVEL_END, True


def _first_cross_frame(levels: list[float], overflow_pct: float) -> int:
    for i, lv in enumerate(levels):
        if lv >= overflow_pct:
            return i
    raise RuntimeError(f"level never crossed overflow_pct={overflow_pct}")


def _run_engine_on_levels(
    *,
    name: str,
    media_label: str,
    levels: list[float],
    force_unknown: Optional[list[bool]],
    interval_sec: float,
    keys: dict[str, float],
    confidence: float = 0.9,
) -> TrialResult:
    eng = OverflowRuleEngine(
        overflow_pct=keys["overflow_pct"],
        warn_pct=keys["warn_pct"],
        low_pct=keys["low_pct"],
        hysteresis_pct=keys["hysteresis_pct"],
        confirm_sec=keys["confirm_sec"],
        clear_sec=keys["clear_sec"],
        cooldown_sec=keys["cooldown_sec"],
        min_confidence=keys["min_confidence"],
        initial_status="normal",
        initial_time=0.0,
    )
    overflow_pct = keys["overflow_pct"]
    confirm_sec = keys["confirm_sec"]
    budget = confirm_sec + 3.0
    cross_frame = _first_cross_frame(levels, overflow_pct)
    cross_t = cross_frame * interval_sec

    alarm_frame: Optional[int] = None
    alarm_t: Optional[float] = None
    t0 = time.perf_counter()
    for i, level in enumerate(levels):
        ts = i * interval_sec
        unk = bool(force_unknown[i]) if force_unknown is not None else False
        if unk:
            out = eng.update(timestamp=ts, level_pct=None, confidence=0.2)
        else:
            out = eng.update(timestamp=ts, level_pct=level, confidence=confidence)
        if alarm_frame is None and out.status == "alarm_overflow":
            alarm_frame = i
            alarm_t = ts
            break
    wall = time.perf_counter() - t0

    if alarm_t is None:
        delta = None
        within = False
        detected = False
        notes = "NO alarm_overflow after overflow cross"
    else:
        delta = alarm_t - cross_t
        within = delta <= budget
        detected = True
        notes = (
            f"cross@frame={cross_frame} t={cross_t:.3f}s → "
            f"alarm@frame={alarm_frame} t={alarm_t:.3f}s; "
            f"delta={delta:.3f}s vs confirm_sec={confirm_sec:.3f} budget={budget:.3f}s"
        )

    return TrialResult(
        name=name,
        media_label=media_label,
        real_plant_overflow=False,
        overflow_pct=overflow_pct,
        confirm_sec=confirm_sec,
        interval_sec=interval_sec,
        cross_frame=cross_frame,
        cross_t_sec=cross_t,
        alarm_frame=alarm_frame,
        alarm_t_sec=alarm_t,
        cross_to_alarm_sec=delta,
        budget_sec=budget,
        within_budget=within,
        sensitivity_detected=detected,
        wall_clock_sec=wall,
        notes=notes,
    )


def trial_synthetic_ramp(keys: dict[str, float], interval_sec: float) -> TrialResult:
    """Linear rise 40% → 98% with known overflow cross frame."""
    n = 40
    start, end = 40.0, 98.0
    levels = [start + (end - start) * (i / (n - 1)) for i in range(n)]
    return _run_engine_on_levels(
        name="synthetic_level_ramp",
        media_label="synthetic",
        levels=levels,
        force_unknown=None,
        interval_sec=interval_sec,
        keys=keys,
    )


def trial_demo_scripted(keys: dict[str, float]) -> TrialResult:
    """Replay demo.mp4 scripted levels at demo FPS (frame-time = 1/FPS).

    Unknown vignette in the last ~3s of demo.mp4 is visual-only; for
    sensitivity we keep measured levels so confirm_sec can complete.
    """
    n = DEMO_FPS * DEMO_DURATION_S
    levels = [_demo_level_at_frame(i, n)[0] for i in range(n)]
    return _run_engine_on_levels(
        name="demo_mp4_scripted_levels",
        media_label="demo_scripted",
        levels=levels,
        force_unknown=None,
        interval_sec=1.0 / DEMO_FPS,
        keys=keys,
    )


def trial_yaml_interval_demo_levels(keys: dict[str, float], interval_sec: float) -> TrialResult:
    """Same demo rise curve, sampled at monitor interval_sec (production tick)."""
    duration = DEMO_DURATION_S * DEMO_RISE_FRAC + keys["confirm_sec"] + 1.0
    n = int(duration / interval_sec) + 1
    n_demo = DEMO_FPS * DEMO_DURATION_S
    levels: list[float] = []
    for i in range(n):
        t_abs = i * interval_sec
        frame_equiv = min(n_demo - 1, int(round(t_abs * DEMO_FPS)))
        levels.append(_demo_level_at_frame(frame_equiv, n_demo)[0])
    return _run_engine_on_levels(
        name="demo_curve_at_interval_sec",
        media_label="demo_scripted",
        levels=levels,
        force_unknown=None,
        interval_sec=interval_sec,
        keys=keys,
    )


def main() -> int:
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    keys = rules_config_from_yaml(cfg)
    timing = cfg.get("timing") or {}
    interval_sec = float(timing.get("interval_sec", 0.75))

    demo_exists = DEMO_MP4.is_file()
    demo_bytes = DEMO_MP4.stat().st_size if demo_exists else 0

    trials = [
        trial_synthetic_ramp(keys, interval_sec),
        trial_demo_scripted(keys),
        trial_yaml_interval_demo_levels(keys, interval_sec),
    ]

    now = datetime.now(timezone(timedelta(hours=7)))
    all_ok = all(t.sensitivity_detected and t.within_budget for t in trials)
    detected_n = sum(1 for t in trials if t.sensitivity_detected)
    lines = [
        "T-705 Overflow sensitivity (rising-level → alarm_overflow)",
        f"Timestamp: {now.strftime('%Y-%m-%d %H:%M')} UTC+7",
        f"Status: {'DONE (PASS synth/demo)' if all_ok else 'DONE (PARTIAL/FAIL)'}",
        f"Canonical root: {ROOT}",
        "LABEL: SYNTHETIC / DEMO — NOT real plant overflow",
        f"demo.mp4 present={demo_exists} bytes={demo_bytes}",
        f"confirm_sec={keys['confirm_sec']:.3f} (confirm_frames*{interval_sec})",
        f"overflow_pct={keys['overflow_pct']} warn_pct={keys['warn_pct']}",
        f"budget=confirm_sec+3s={keys['confirm_sec'] + 3.0:.3f}",
        "",
        "Trials:",
    ]
    for t in trials:
        delta_s = (
            f"{t.cross_to_alarm_sec:.3f}"
            if t.cross_to_alarm_sec is not None
            else "N/A"
        )
        lines.append(
            f"  [{t.name}] media={t.media_label} real_plant=False "
            f"cross_frame={t.cross_frame} cross_t={t.cross_t_sec:.3f}s "
            f"alarm_frame={t.alarm_frame} alarm_t={t.alarm_t_sec} "
            f"cross→alarm_sec={delta_s} "
            f"within_budget={t.within_budget} detected={t.sensitivity_detected} "
            f"wall_clock_sec={t.wall_clock_sec:.6f}"
        )
        lines.append(f"    notes: {t.notes}")

    # Headline REAL seconds (primary: synthetic ramp at production interval).
    primary = trials[0]
    lines.extend(
        [
            "",
            "REAL seconds (measured sim-time, not fabricated):",
            f"  primary_trial={primary.name}",
            f"  cross_to_alarm_sec={primary.cross_to_alarm_sec}",
            f"  confirm_sec={primary.confirm_sec}",
            f"  sensitivity={detected_n}/{len(trials)} trials fired alarm_overflow after cross",
            "",
            "SPEC A2 (real plant 100% sensitivity): still CHƯA ĐO — no labeled plant overflow clip.",
            f"Verdict: {'PASS on synthetic/demo timing' if all_ok else 'FAIL — see trials'}; "
            "real-plant sensitivity = CHƯA ĐO",
        ]
    )

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines) + "\n"
    LOG_PATH.write_text(text, encoding="utf-8")

    payload = {
        "task": "T-705",
        "timestamp": now.isoformat(),
        "label": "synthetic/demo — NOT real plant overflow",
        "real_plant_overflow": False,
        "confirm_sec": keys["confirm_sec"],
        "overflow_pct": keys["overflow_pct"],
        "demo_mp4_bytes": demo_bytes,
        "sensitivity_detected_n": detected_n,
        "sensitivity_trials": len(trials),
        "all_within_budget": all_ok,
        "primary_cross_to_alarm_sec": primary.cross_to_alarm_sec,
        "trials": [asdict(t) for t in trials],
    }
    JSON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(text)
    print(f"Wrote {LOG_PATH.relative_to(ROOT)}")
    print(f"Wrote {JSON_PATH.relative_to(ROOT)}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
