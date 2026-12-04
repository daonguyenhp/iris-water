"""Level engine: waterline → calib mapping → temporal filter → runtime result.

Wires ``overflow_waterline``, ``overflow_calib_math``, and ``overflow_temporal``
into one stateful ``update(frame, calibration, cfg)`` path. Uncertainty never
becomes ``normal`` — failures set ``status`` to ``unknown`` or
``calibration_lost`` and keep a structured ``error``.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping, Optional, Tuple

import numpy as np

from src.vision.overflow_calib_math import (
    level_from_calibration_lines,
    line_mean_y,
    validate_level_geometry,
)
from src.vision.overflow_temporal import TemporalLevelFilter
from src.vision.overflow_waterline import estimate_waterline


@dataclass
class LevelEngineResult:
    """SPEC-shaped runtime result for one frame."""

    level_pct: Optional[float]
    rate: Optional[float]
    confidence: float
    status: str
    latency_ms: float
    error: Optional[str] = None
    waterline_y: Optional[float] = None
    rate_warn: bool = False
    raw_level_pct: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _measure_cfg(cfg: Mapping[str, Any]) -> Dict[str, Any]:
    measure = cfg.get("measure") or {}
    levels = cfg.get("levels") or {}
    return {
        "min_confidence": float(measure.get("min_confidence", 0.60)),
        "strip_min_valid": int(measure.get("strip_min_valid", 1)),
        "contrast_window": int(measure.get("contrast_window", 4)),
        "min_contrast": float(measure.get("min_contrast", 8.0)),
        "edge_margin": float(measure.get("edge_margin", 0.10)),
        "min_col_frac": float(measure.get("min_col_frac", 0.06)),
        "overflow_pct": float(levels.get("overflow_pct", 90.0)),
        "warn_pct": float(levels.get("warn_pct", 75.0)),
        "low_pct": float(levels.get("low_pct", 10.0)),
    }


def _image_size(
    calibration: Mapping[str, Any],
    frame: np.ndarray,
) -> Tuple[int, int]:
    size = calibration.get("image_size") or {}
    height = int(size.get("height") or frame.shape[0])
    width = int(size.get("width") or frame.shape[1])
    return height, width


def _scale_xy(
    x: float,
    y: float,
    *,
    width: int,
    height: int,
) -> Tuple[float, float]:
    if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
        return x * float(width), y * float(height)
    return float(x), float(y)


def roi_box_from_calibration(
    calibration: Mapping[str, Any],
    frame: np.ndarray,
) -> Optional[Tuple[int, int, int, int]]:
    """Axis-aligned box from the first measurement strip polygon, if present."""
    strips = calibration.get("measurement_strips") or []
    if not strips:
        return None
    roi = strips[0].get("roi") if isinstance(strips[0], Mapping) else None
    if not roi or len(roi) < 2:
        return None
    height, width = _image_size(calibration, frame)
    xs: list[float] = []
    ys: list[float] = []
    for point in roi:
        if point is None or len(point) < 2:
            continue
        px, py = _scale_xy(float(point[0]), float(point[1]), width=width, height=height)
        xs.append(px)
        ys.append(py)
    if not xs or not ys:
        return None
    return (
        int(max(0, min(xs))),
        int(max(0, min(ys))),
        int(min(width, max(xs))),
        int(min(height, max(ys))),
    )


def _span_cm(calibration: Mapping[str, Any]) -> Optional[float]:
    for key in ("span_cm", "level_span_cm"):
        if key in calibration and calibration[key] is not None:
            try:
                value = float(calibration[key])
            except (TypeError, ValueError):
                return None
            return value if value > 0.0 else None
    ref = calibration.get("reference") or {}
    if isinstance(ref, Mapping) and ref.get("span_cm") is not None:
        try:
            value = float(ref["span_cm"])
        except (TypeError, ValueError):
            return None
        return value if value > 0.0 else None
    return None


def _provisional_status(level_pct: float, measure: Mapping[str, Any]) -> str:
    """Band status without timing/hysteresis (Rule Engine owns debounce)."""
    if level_pct >= float(measure["overflow_pct"]):
        return "alarm_overflow"
    if level_pct >= float(measure["warn_pct"]):
        return "warn"
    if level_pct <= float(measure["low_pct"]):
        return "alarm_low"
    return "normal"


def _fail(
    *,
    status: str,
    error: str,
    latency_ms: float,
    confidence: float = 0.0,
    level_pct: Optional[float] = None,
    rate: Optional[float] = None,
    waterline_y: Optional[float] = None,
    rate_warn: bool = False,
    raw_level_pct: Optional[float] = None,
) -> LevelEngineResult:
    # Fail-safe: never allow fabricated normal on an error path.
    if status == "normal":
        status = "unknown"
    return LevelEngineResult(
        level_pct=level_pct,
        rate=rate,
        confidence=float(confidence),
        status=status,
        latency_ms=round(float(latency_ms), 3),
        error=error,
        waterline_y=waterline_y,
        rate_warn=rate_warn,
        raw_level_pct=raw_level_pct,
    )


class OverflowLevelEngine:
    """Stateful per-camera level pipeline."""

    def __init__(self, cfg: Optional[Mapping[str, Any]] = None) -> None:
        self.cfg: Dict[str, Any] = dict(cfg or {})
        self._filter = TemporalLevelFilter.from_config(self.cfg)

    def reset(self) -> None:
        self._filter.reset()

    def update(
        self,
        frame: np.ndarray,
        calibration: Mapping[str, Any],
        cfg: Optional[Mapping[str, Any]] = None,
        *,
        timestamp: Optional[float] = None,
    ) -> LevelEngineResult:
        """Estimate level for one frame.

        Parameters
        ----------
        frame:
            BGR or gray image.
        calibration:
            SPEC calibration mapping (lines + optional strips).
        cfg:
            Optional per-call override; defaults to engine cfg.
        timestamp:
            Optional monotonic/unix seconds for rate; defaults to ``time.time()``.
        """
        t0 = time.perf_counter()
        active: Dict[str, Any] = dict(self.cfg)
        if cfg:
            # Shallow-merge top-level groups so measure/levels overrides apply
            # without resetting the temporal filter history mid-stream.
            for key, value in dict(cfg).items():
                if isinstance(value, Mapping) and isinstance(active.get(key), Mapping):
                    merged = dict(active[key])
                    merged.update(dict(value))
                    active[key] = merged
                else:
                    active[key] = value

        measure = _measure_cfg(active)
        ts = float(time.time() if timestamp is None else timestamp)

        if calibration is None or not isinstance(calibration, Mapping):
            return _fail(
                status="calibration_lost",
                error="missing_calibration",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        low_line = calibration.get("low_line")
        overflow_line = calibration.get("overflow_line")
        if not low_line or not overflow_line:
            return _fail(
                status="calibration_lost",
                error="missing_calibration_lines",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        height, _width = _image_size(calibration, frame)
        try:
            low_y = line_mean_y(low_line, image_height=height)
            overflow_y = line_mean_y(overflow_line, image_height=height)
        except (TypeError, ValueError) as exc:
            return _fail(
                status="calibration_lost",
                error=f"invalid_calibration_lines:{exc}",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        geom_error = validate_level_geometry(low_y, overflow_y)
        if geom_error is not None:
            return _fail(
                status="calibration_lost",
                error=geom_error,
                latency_ms=(time.perf_counter() - t0) * 1000.0,
            )

        roi_box = roi_box_from_calibration(calibration, frame)
        water = estimate_waterline(
            frame,
            roi_box,
            contrast_window=int(measure["contrast_window"]),
            min_contrast=float(measure["min_contrast"]),
            edge_margin=float(measure["edge_margin"]),
            min_col_frac=float(measure["min_col_frac"]),
        )

        if water.error is not None or water.waterline_y is None:
            temporal = self._filter.update(None, ts)
            return _fail(
                status="unknown",
                error=water.error or "waterline_not_found",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                confidence=float(water.confidence),
                level_pct=temporal.level_pct,
                rate=temporal.rate_pct_per_min,
                waterline_y=water.waterline_y,
                rate_warn=temporal.rate_warn,
            )

        if water.valid_columns < int(measure["strip_min_valid"]):
            temporal = self._filter.update(None, ts)
            return _fail(
                status="unknown",
                error="insufficient_valid_columns",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                confidence=float(water.confidence),
                level_pct=temporal.level_pct,
                rate=temporal.rate_pct_per_min,
                waterline_y=water.waterline_y,
                rate_warn=temporal.rate_warn,
            )

        if float(water.confidence) < float(measure["min_confidence"]):
            temporal = self._filter.update(None, ts)
            return _fail(
                status="unknown",
                error="low_confidence",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                confidence=float(water.confidence),
                level_pct=temporal.level_pct,
                rate=temporal.rate_pct_per_min,
                waterline_y=water.waterline_y,
                rate_warn=temporal.rate_warn,
            )

        mapped = level_from_calibration_lines(
            float(water.waterline_y),
            low_line,
            overflow_line,
            image_height=height,
            span_cm=_span_cm(calibration),
        )
        if mapped.error is not None or mapped.level_pct is None:
            temporal = self._filter.update(None, ts)
            status = (
                "calibration_lost"
                if mapped.error and mapped.error.startswith("invalid_geometry")
                else "unknown"
            )
            return _fail(
                status=status,
                error=mapped.error or "level_mapping_failed",
                latency_ms=(time.perf_counter() - t0) * 1000.0,
                confidence=float(water.confidence),
                level_pct=temporal.level_pct,
                rate=temporal.rate_pct_per_min,
                waterline_y=water.waterline_y,
                rate_warn=temporal.rate_warn,
                raw_level_pct=mapped.level_pct,
            )

        temporal = self._filter.update(float(mapped.level_pct), ts)
        latency_ms = (time.perf_counter() - t0) * 1000.0

        if temporal.error == "outlier_rejected":
            # Hold last good level for display/rate, but status stays unknown.
            return LevelEngineResult(
                level_pct=temporal.level_pct,
                rate=temporal.rate_pct_per_min,
                confidence=float(water.confidence),
                status="unknown",
                latency_ms=round(latency_ms, 3),
                error="outlier_rejected",
                waterline_y=water.waterline_y,
                rate_warn=temporal.rate_warn,
                raw_level_pct=float(mapped.level_pct),
            )

        if temporal.level_pct is None:
            return _fail(
                status="unknown",
                error=temporal.error or "temporal_no_level",
                latency_ms=latency_ms,
                confidence=float(water.confidence),
                rate=temporal.rate_pct_per_min,
                waterline_y=water.waterline_y,
                rate_warn=temporal.rate_warn,
                raw_level_pct=float(mapped.level_pct),
            )

        status = _provisional_status(float(temporal.level_pct), measure)
        return LevelEngineResult(
            level_pct=float(temporal.level_pct),
            rate=temporal.rate_pct_per_min,
            confidence=float(water.confidence),
            status=status,
            latency_ms=round(latency_ms, 3),
            error=None,
            waterline_y=water.waterline_y,
            rate_warn=temporal.rate_warn,
            raw_level_pct=float(mapped.level_pct),
        )


def update(
    frame: np.ndarray,
    calibration: Mapping[str, Any],
    cfg: Mapping[str, Any],
    *,
    engine: Optional[OverflowLevelEngine] = None,
    timestamp: Optional[float] = None,
) -> LevelEngineResult:
    """Module-level entry: ``update(frame, calibration, cfg)`` → structured result."""
    eng = engine if engine is not None else OverflowLevelEngine(cfg)
    return eng.update(frame, calibration, cfg, timestamp=timestamp)
