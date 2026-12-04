"""Calibration math: pixel waterline y → level_pct / optional cm.

Maps a detected waterline row against calibrated ``low_line`` and
``overflow_line`` geometry. Image ``y`` grows downward; higher water therefore
has a *smaller* ``y`` when overflow sits above low in the frame. The formulas
also remain valid when the camera is inverted (overflow below low).

Invalid geometry returns a structured ``error`` and never a silent normal level.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

# Minimum |low_y - overflow_y| in pixels (or normalized units if not scaled).
_MIN_SPAN = 1e-6


@dataclass
class LevelMappingResult:
    """Structured mapping result; ``error`` set ⇒ treat as non-normal."""

    level_pct: Optional[float]
    level_cm: Optional[float]
    waterline_y: Optional[float]
    low_y: Optional[float]
    overflow_y: Optional[float]
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def line_mean_y(
    line: Sequence[Sequence[float]],
    *,
    image_height: Optional[int] = None,
) -> float:
    """Mean ``y`` of a two-point calibration line.

    Coordinates may be normalized ``[0, 1]`` or absolute pixels. When
    ``image_height`` is provided and both ``y`` values are ``<= 1.0``, they are
    treated as normalized and scaled to pixels.
    """
    if line is None or len(line) < 2:
        raise ValueError("line must contain at least two points")
    ys = []
    for point in line[:2]:
        if point is None or len(point) < 2:
            raise ValueError("each line point must be [x, y]")
        ys.append(float(point[1]))
    mean_y = float(np.mean(ys))
    if image_height is not None and all(0.0 <= y <= 1.0 for y in ys):
        return mean_y * float(image_height)
    return mean_y


def validate_level_geometry(low_y: float, overflow_y: float) -> Optional[str]:
    """Return an error code when low/overflow span is unusable; else ``None``."""
    if not np.isfinite(low_y) or not np.isfinite(overflow_y):
        return "invalid_geometry_nonfinite"
    if abs(float(low_y) - float(overflow_y)) < _MIN_SPAN:
        return "invalid_geometry_zero_span"
    return None


def waterline_y_to_level(
    waterline_y: float,
    low_y: float,
    overflow_y: float,
    *,
    span_cm: Optional[float] = None,
    clip: bool = True,
) -> LevelMappingResult:
    """Convert pixel (or normalized) waterline ``y`` to ``level_pct``.

    Mapping (image ``y`` downward)::

        level_pct = 100 * (low_y - waterline_y) / (low_y - overflow_y)

    - At ``low_y`` → 0%; at ``overflow_y`` → 100%.
    - Works for upright (``overflow_y < low_y``) and inverted frames
      (``overflow_y > low_y``).

    Optional ``span_cm`` is the physical distance from low to overflow; when
    set, ``level_cm = level_pct / 100 * span_cm``.

    Failures set ``error`` and leave levels ``None`` (never fabricate normal).
    """
    try:
        wy = float(waterline_y)
        ly = float(low_y)
        oy = float(overflow_y)
    except (TypeError, ValueError):
        return LevelMappingResult(None, None, None, None, None, "invalid_geometry_nonfinite")

    if not np.isfinite(wy):
        return LevelMappingResult(None, None, wy, ly, oy, "invalid_waterline_y")

    geom_error = validate_level_geometry(ly, oy)
    if geom_error is not None:
        return LevelMappingResult(None, None, wy, ly, oy, geom_error)

    if span_cm is not None:
        try:
            span = float(span_cm)
        except (TypeError, ValueError):
            return LevelMappingResult(None, None, wy, ly, oy, "invalid_span_cm")
        if not np.isfinite(span) or span <= 0.0:
            return LevelMappingResult(None, None, wy, ly, oy, "invalid_span_cm")
    else:
        span = None

    level_pct = 100.0 * (ly - wy) / (ly - oy)
    if clip:
        level_pct = float(np.clip(level_pct, 0.0, 100.0))
    level_pct = round(float(level_pct), 4)

    level_cm: Optional[float] = None
    if span is not None:
        level_cm = round(level_pct / 100.0 * span, 4)

    return LevelMappingResult(level_pct, level_cm, wy, ly, oy, None)


def level_from_calibration_lines(
    waterline_y: float,
    low_line: Sequence[Sequence[float]],
    overflow_line: Sequence[Sequence[float]],
    *,
    image_height: Optional[int] = None,
    span_cm: Optional[float] = None,
    clip: bool = True,
) -> LevelMappingResult:
    """Convenience wrapper: extract mean line ``y`` then map waterline."""
    try:
        low_y = line_mean_y(low_line, image_height=image_height)
        overflow_y = line_mean_y(overflow_line, image_height=image_height)
    except (TypeError, ValueError) as exc:
        return LevelMappingResult(
            None, None, None, None, None, f"invalid_calibration_lines:{exc}"
        )
    return waterline_y_to_level(
        waterline_y,
        low_y,
        overflow_y,
        span_cm=span_cm,
        clip=clip,
    )


def apply_strip_homography_stub(
    strip_points: Sequence[Sequence[float]],
    *,
    target_size: Optional[Tuple[int, int]] = None,
) -> Dict[str, Any]:
    """Optional hook when the measurement strip is tilted in the frame.

    Documented stub only — does **not** warp pixels yet. Callers that detect a
    non-vertical strip should eventually:

    1. Estimate a strip→upright homography from the four ROI corners
       (``strip_points``) to a rectangular ``target_size`` (width, height).
    2. Warp the ROI with that ``H`` before classical waterline estimation.
    3. Map the resulting local ``waterline_y`` back through ``H^{-1}`` (or keep
       level in upright strip coordinates and convert via
       :func:`waterline_y_to_level`).

    Returns a structured payload with ``H=None`` and ``error`` explaining that
    the warp is not implemented, so upstream logic can fall through to the
    axis-aligned path or raise ``calibration_lost`` — never silent normal.
    """
    del target_size  # reserved for future warp implementation
    n = 0 if strip_points is None else len(strip_points)
    return {
        "implemented": False,
        "H": None,
        "strip_points": list(strip_points) if strip_points is not None else None,
        "point_count": n,
        "error": "homography_warp_not_implemented",
        "note": (
            "Tilting strip: estimate H from ROI quad → upright rectangle, "
            "warp before waterline, then map y via waterline_y_to_level."
        ),
    }
