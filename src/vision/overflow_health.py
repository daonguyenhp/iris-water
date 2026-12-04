"""Frame-quality gate: brightness, blur, and strip-occlusion heuristics.

T-307 owns frame-quality checks. T-406 may later compose this with drift /
frame-age into a broader monitor health facade — keep this API focused and
stable (``assess_frame_health`` + metric helpers + ``FrameHealthResult``).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Sequence, Tuple

import cv2
import numpy as np

from src.vision.overflow_waterline import extract_strip


@dataclass
class FrameHealthResult:
    """Outcome of a single-frame quality assessment.

    ``status`` is ``ok`` when all checks pass, else ``unknown``.
    Failures never report business ``normal``.
    """

    status: str
    brightness: Optional[float]
    laplacian_var: Optional[float]
    occlusion_pct: Optional[float]
    checks: Dict[str, bool]
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _to_gray(image: np.ndarray) -> np.ndarray:
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        raise ValueError("image must be a non-empty gray or BGR array")
    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] in (3, 4):
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    raise ValueError("image must be gray or BGR")


def mean_brightness(frame: np.ndarray) -> float:
    """Mean gray intensity in ``[0, 255]``."""
    gray = _to_gray(frame)
    return float(np.mean(gray))


def laplacian_variance(frame: np.ndarray) -> float:
    """Variance of Laplacian — lower means more blur."""
    gray = _to_gray(frame)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    return float(lap.var())


def strip_occlusion_pct(
    frame: np.ndarray,
    roi_box: Optional[Sequence[int]] = None,
    *,
    flat_std_max: float = 6.0,
) -> Tuple[float, Tuple[int, int, int, int]]:
    """Heuristic: share of strip columns that look flat / covered.

    Columns with very low intensity std (uniform cover) count as occluded.
    Returns ``(occlusion_pct in [0,100], strip_box)``.
    """
    strip, box = extract_strip(frame, roi_box)
    gray = _to_gray(strip)
    height, width = gray.shape
    if width == 0 or height < 3:
        return 100.0, box
    col_std = gray.astype(np.float32).std(axis=0)
    occluded = int(np.count_nonzero(col_std <= float(flat_std_max)))
    return 100.0 * occluded / float(width), box


def assess_frame_health(
    frame: np.ndarray,
    roi_box: Optional[Sequence[int]] = None,
    *,
    min_brightness: float = 35.0,
    max_brightness: float = 245.0,
    max_blur_laplacian_below: float = 40.0,
    max_occlusion_pct: float = 45.0,
) -> FrameHealthResult:
    """Gate a frame before water-level inference.

    Thresholds map to ``health.*`` in ``configs/overflow.yaml``. Bad brightness,
    Laplacian blur below ``max_blur_laplacian_below``, or strip occlusion above
    ``max_occlusion_pct`` yields ``status='unknown'``. Processing failures also
    yield ``unknown`` with a structured ``error`` — never ``normal``.
    """
    empty_checks = {
        "brightness_ok": False,
        "blur_ok": False,
        "occlusion_ok": False,
    }
    try:
        brightness = mean_brightness(frame)
        lap_var = laplacian_variance(frame)
        occlusion_pct, _box = strip_occlusion_pct(frame, roi_box)

        brightness_ok = float(min_brightness) <= brightness <= float(max_brightness)
        blur_ok = lap_var >= float(max_blur_laplacian_below)
        occlusion_ok = occlusion_pct <= float(max_occlusion_pct)
        checks = {
            "brightness_ok": brightness_ok,
            "blur_ok": blur_ok,
            "occlusion_ok": occlusion_ok,
        }

        if not brightness_ok:
            reason = "too_dark" if brightness < float(min_brightness) else "too_bright"
            return FrameHealthResult(
                "unknown",
                round(brightness, 3),
                round(lap_var, 3),
                round(occlusion_pct, 3),
                checks,
                reason,
            )
        if not blur_ok:
            return FrameHealthResult(
                "unknown",
                round(brightness, 3),
                round(lap_var, 3),
                round(occlusion_pct, 3),
                checks,
                "too_blurry",
            )
        if not occlusion_ok:
            return FrameHealthResult(
                "unknown",
                round(brightness, 3),
                round(lap_var, 3),
                round(occlusion_pct, 3),
                checks,
                "strip_occluded",
            )
        return FrameHealthResult(
            "ok",
            round(brightness, 3),
            round(lap_var, 3),
            round(occlusion_pct, 3),
            checks,
        )
    except Exception as exc:  # noqa: BLE001 — surface as structured error
        return FrameHealthResult(
            "unknown",
            None,
            None,
            None,
            empty_checks,
            str(exc),
        )
