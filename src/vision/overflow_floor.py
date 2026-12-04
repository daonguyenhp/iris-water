"""Wet-floor / out-of-basin detector: floor ROI vs reference background.

Lightweight classical CV (absdiff + darkening) — no ML. Compares the optional
``floor_roi`` polygon against a dry reference frame and reports increased wet
coverage using ``floor_water.*`` thresholds from ``configs/overflow.yaml``.
Disabled when ``floor_water.enabled`` is false or no ROI is available.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import cv2
import numpy as np


@dataclass
class FloorWaterResult:
    """Single-frame (or confirmed) wet-floor outcome."""

    wet_area_pct: float
    flag: bool
    confidence: float
    enabled: bool
    error: Optional[str] = None
    consecutive_hits: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def floor_water_config_from_yaml(cfg: Mapping[str, Any]) -> Dict[str, Any]:
    """Read ``floor_water`` defaults from overflow YAML."""
    floor = cfg.get("floor_water") or {}
    return {
        "enabled": bool(floor.get("enabled", False)),
        "min_coverage_pct": float(floor.get("min_coverage_pct", 5.0)),
        "confirm_frames": int(floor.get("confirm_frames", 3)),
    }


def _to_bgr(image: np.ndarray) -> np.ndarray:
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        raise ValueError("image must be a non-empty gray or BGR array")
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.ndim == 3 and image.shape[2] in (3, 4):
        return image[:, :, :3].copy() if image.shape[2] == 4 else image
    raise ValueError("image must be gray or BGR")


def _to_gray(image: np.ndarray) -> np.ndarray:
    if image.ndim == 2:
        return image
    return cv2.cvtColor(_to_bgr(image), cv2.COLOR_BGR2GRAY)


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


def floor_roi_to_pixels(
    floor_roi: Optional[Sequence[Sequence[float]]],
    *,
    width: int,
    height: int,
) -> Optional[np.ndarray]:
    """Convert normalized or pixel polygon to ``Nx2`` int32 vertices."""
    if floor_roi is None:
        return None
    if len(floor_roi) < 3:
        return None
    points: List[Tuple[float, float]] = []
    for point in floor_roi:
        if point is None or len(point) < 2:
            continue
        px, py = _scale_xy(float(point[0]), float(point[1]), width=width, height=height)
        points.append((px, py))
    if len(points) < 3:
        return None
    return np.asarray(points, dtype=np.int32)


def polygon_mask(
    shape_hw: Tuple[int, int],
    floor_roi: Optional[Sequence[Sequence[float]]],
) -> Optional[np.ndarray]:
    """Binary uint8 mask for ``floor_roi``; ``None`` when ROI missing/invalid."""
    height, width = int(shape_hw[0]), int(shape_hw[1])
    if height < 1 or width < 1:
        return None
    verts = floor_roi_to_pixels(floor_roi, width=width, height=height)
    if verts is None:
        return None
    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(mask, [verts], 255)
    if int(np.count_nonzero(mask)) < 16:
        return None
    return mask


def _wet_pixel_mask(
    frame_gray: np.ndarray,
    ref_gray: np.ndarray,
    mask: np.ndarray,
    *,
    darken_thresh: float = 18.0,
    absdiff_thresh: float = 22.0,
) -> np.ndarray:
    """Mark ROI pixels that look newly wet vs the dry reference.

    Wet concrete/puddles usually darken and raise local absdiff. Specular
    brightening (glare) is also treated as wet when absdiff is large.
    """
    blur_f = cv2.GaussianBlur(frame_gray, (5, 5), 0).astype(np.float32)
    blur_r = cv2.GaussianBlur(ref_gray, (5, 5), 0).astype(np.float32)
    darken = blur_r - blur_f
    absdiff = np.abs(blur_f - blur_r)
    wet = ((darken >= darken_thresh) | (absdiff >= absdiff_thresh)) & (mask > 0)
    return wet.astype(np.uint8)


def _confidence_from_signal(
    wet_area_pct: float,
    mean_absdiff: float,
    *,
    min_coverage_pct: float,
) -> float:
    """Higher when wet coverage is clear and change magnitude is strong."""
    if wet_area_pct <= 0.0:
        # Dry: high confidence that there is little change.
        dry_conf = float(np.clip(1.0 - mean_absdiff / 40.0, 0.15, 0.95))
        return round(dry_conf, 4)
    coverage = float(np.clip(wet_area_pct / max(min_coverage_pct, 1e-6), 0.0, 1.0))
    strength = float(np.clip(mean_absdiff / 45.0, 0.0, 1.0))
    return round(0.35 + 0.65 * coverage * (0.4 + 0.6 * strength), 4)


def detect_floor_water(
    frame: np.ndarray,
    reference: np.ndarray,
    floor_roi: Optional[Sequence[Sequence[float]]] = None,
    *,
    enabled: bool = False,
    min_coverage_pct: float = 5.0,
    darken_thresh: float = 18.0,
    absdiff_thresh: float = 22.0,
    consecutive_hits: int = 0,
) -> FloorWaterResult:
    """Compare floor ROI of ``frame`` to dry ``reference``.

    Returns ``flag=True`` when ``wet_area_pct >= min_coverage_pct``. When
    ``enabled`` is false or ROI is missing, returns a disabled/inactive result
    with ``flag=False`` (never invents an alarm).
    """
    if not enabled:
        return FloorWaterResult(
            wet_area_pct=0.0,
            flag=False,
            confidence=0.0,
            enabled=False,
            error=None,
            consecutive_hits=0,
        )

    try:
        frame_bgr = _to_bgr(frame)
        ref_bgr = _to_bgr(reference)
    except ValueError as exc:
        return FloorWaterResult(
            wet_area_pct=0.0,
            flag=False,
            confidence=0.0,
            enabled=True,
            error=str(exc),
            consecutive_hits=0,
        )

    if frame_bgr.shape[:2] != ref_bgr.shape[:2]:
        ref_bgr = cv2.resize(
            ref_bgr,
            (frame_bgr.shape[1], frame_bgr.shape[0]),
            interpolation=cv2.INTER_AREA,
        )

    height, width = frame_bgr.shape[:2]
    mask = polygon_mask((height, width), floor_roi)
    if mask is None:
        return FloorWaterResult(
            wet_area_pct=0.0,
            flag=False,
            confidence=0.0,
            enabled=True,
            error="no_floor_roi",
            consecutive_hits=0,
        )

    frame_gray = _to_gray(frame_bgr)
    ref_gray = _to_gray(ref_bgr)
    wet = _wet_pixel_mask(
        frame_gray,
        ref_gray,
        mask,
        darken_thresh=darken_thresh,
        absdiff_thresh=absdiff_thresh,
    )
    roi_pixels = int(np.count_nonzero(mask))
    wet_pixels = int(np.count_nonzero(wet))
    wet_area_pct = 100.0 * wet_pixels / float(max(roi_pixels, 1))

    absdiff = np.abs(
        frame_gray.astype(np.float32) - ref_gray.astype(np.float32)
    )
    mean_absdiff = float(np.mean(absdiff[mask > 0])) if roi_pixels > 0 else 0.0
    confidence = _confidence_from_signal(
        wet_area_pct,
        mean_absdiff,
        min_coverage_pct=float(min_coverage_pct),
    )
    flag = wet_area_pct >= float(min_coverage_pct)
    return FloorWaterResult(
        wet_area_pct=round(wet_area_pct, 4),
        flag=flag,
        confidence=confidence,
        enabled=True,
        error=None,
        consecutive_hits=int(consecutive_hits),
    )


class FloorWaterDetector:
    """Stateful wrapper: requires ``confirm_frames`` hits before ``flag`` sticks."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        min_coverage_pct: float = 5.0,
        confirm_frames: int = 3,
        darken_thresh: float = 18.0,
        absdiff_thresh: float = 22.0,
    ) -> None:
        self.enabled = bool(enabled)
        self.min_coverage_pct = float(min_coverage_pct)
        self.confirm_frames = max(1, int(confirm_frames))
        self.darken_thresh = float(darken_thresh)
        self.absdiff_thresh = float(absdiff_thresh)
        self._hits = 0

    @classmethod
    def from_yaml(cls, cfg: Mapping[str, Any]) -> "FloorWaterDetector":
        keys = floor_water_config_from_yaml(cfg)
        return cls(
            enabled=bool(keys["enabled"]),
            min_coverage_pct=float(keys["min_coverage_pct"]),
            confirm_frames=int(keys["confirm_frames"]),
        )

    def reset(self) -> None:
        self._hits = 0

    def update(
        self,
        frame: np.ndarray,
        reference: np.ndarray,
        floor_roi: Optional[Sequence[Sequence[float]]] = None,
    ) -> FloorWaterResult:
        raw = detect_floor_water(
            frame,
            reference,
            floor_roi,
            enabled=self.enabled,
            min_coverage_pct=self.min_coverage_pct,
            darken_thresh=self.darken_thresh,
            absdiff_thresh=self.absdiff_thresh,
            consecutive_hits=self._hits,
        )
        if not raw.enabled or raw.error:
            self._hits = 0
            return raw

        if raw.wet_area_pct >= self.min_coverage_pct:
            self._hits += 1
        else:
            self._hits = 0

        confirmed = self._hits >= self.confirm_frames
        return FloorWaterResult(
            wet_area_pct=raw.wet_area_pct,
            flag=confirmed,
            confidence=raw.confidence,
            enabled=True,
            error=None,
            consecutive_hits=self._hits,
        )
