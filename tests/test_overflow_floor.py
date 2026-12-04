"""Synthetic unit tests for wet-floor / out-of-basin detection."""

from pathlib import Path

import numpy as np
import yaml

from src.vision.overflow_floor import (
    FloorWaterDetector,
    FloorWaterResult,
    detect_floor_water,
    floor_water_config_from_yaml,
)

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
FLOOR = floor_water_config_from_yaml(CFG)
MIN_COV = float(FLOOR["min_coverage_pct"])

# Full-frame floor ROI in normalized coords.
FULL_ROI = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
# Lower half of the frame (walkway).
HALF_ROI = [[0.0, 0.5], [1.0, 0.5], [1.0, 1.0], [0.0, 1.0]]


def _dry_floor(height: int = 80, width: int = 120) -> np.ndarray:
    """Uniform mid-gray concrete-like floor."""
    rng = np.random.default_rng(308)
    base = np.full((height, width), 150, dtype=np.uint8)
    noise = rng.integers(-6, 7, size=base.shape, dtype=np.int16)
    gray = np.clip(base.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return np.stack([gray, gray, gray], axis=-1)


def _wet_puddle(reference: np.ndarray, *, coverage: float = 0.25) -> np.ndarray:
    """Darken a contiguous puddle covering ``coverage`` of the lower half."""
    frame = reference.copy()
    height, width = frame.shape[:2]
    y0 = height // 2
    band_h = height - y0
    puddle_h = max(4, int(band_h * np.sqrt(coverage)))
    puddle_w = max(8, int(width * np.sqrt(coverage) * 1.4))
    x0 = (width - puddle_w) // 2
    y1 = y0 + (band_h - puddle_h) // 2
    # Dark wet patch (BGR).
    frame[y1 : y1 + puddle_h, x0 : x0 + puddle_w] = (35, 45, 55)
    return frame


def test_yaml_exposes_floor_water_keys() -> None:
    assert "enabled" in FLOOR
    assert FLOOR["enabled"] is False
    assert MIN_COV > 0
    assert int(FLOOR["confirm_frames"]) >= 1


def test_disabled_returns_inactive_flag() -> None:
    ref = _dry_floor()
    wet = _wet_puddle(ref, coverage=0.4)
    result = detect_floor_water(
        wet, ref, HALF_ROI, enabled=False, min_coverage_pct=MIN_COV,
    )
    assert isinstance(result, FloorWaterResult)
    assert result.enabled is False
    assert result.flag is False
    assert result.wet_area_pct == 0.0
    assert result.confidence == 0.0


def test_missing_roi_is_inactive() -> None:
    ref = _dry_floor()
    result = detect_floor_water(
        ref, ref, None, enabled=True, min_coverage_pct=MIN_COV,
    )
    assert result.enabled is True
    assert result.flag is False
    assert result.error == "no_floor_roi"
    assert result.wet_area_pct == 0.0


def test_dry_match_below_threshold() -> None:
    ref = _dry_floor()
    # Tiny noise — should stay under min_coverage_pct.
    frame = ref.copy()
    frame[60:62, 50:52] = (140, 140, 140)
    result = detect_floor_water(
        frame, ref, FULL_ROI, enabled=True, min_coverage_pct=MIN_COV,
    )
    assert result.error is None
    assert result.wet_area_pct < MIN_COV
    assert result.flag is False
    assert 0.0 < result.confidence <= 1.0


def test_wet_puddle_raises_flag() -> None:
    ref = _dry_floor()
    wet = _wet_puddle(ref, coverage=0.35)
    result = detect_floor_water(
        wet, ref, HALF_ROI, enabled=True, min_coverage_pct=MIN_COV,
    )
    assert result.error is None
    assert result.wet_area_pct >= MIN_COV
    assert result.flag is True
    assert result.confidence > 0.35


def test_confirm_frames_require_persistence() -> None:
    ref = _dry_floor()
    wet = _wet_puddle(ref, coverage=0.35)
    det = FloorWaterDetector(
        enabled=True, min_coverage_pct=MIN_COV, confirm_frames=3,
    )
    r1 = det.update(wet, ref, HALF_ROI)
    r2 = det.update(wet, ref, HALF_ROI)
    r3 = det.update(wet, ref, HALF_ROI)
    assert r1.flag is False and r1.consecutive_hits == 1
    assert r2.flag is False and r2.consecutive_hits == 2
    assert r3.flag is True and r3.consecutive_hits == 3
    assert r3.wet_area_pct >= MIN_COV


def test_detector_from_yaml_respects_disabled() -> None:
    det = FloorWaterDetector.from_yaml(CFG)
    assert det.enabled is False
    ref = _dry_floor()
    wet = _wet_puddle(ref, coverage=0.5)
    out = det.update(wet, ref, HALF_ROI)
    assert out.enabled is False
    assert out.flag is False
