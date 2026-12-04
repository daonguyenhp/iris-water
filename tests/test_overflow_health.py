"""Synthetic unit tests for the frame-quality gate."""

from pathlib import Path

import cv2
import numpy as np
import yaml

from src.vision.overflow_health import FrameHealthResult, assess_frame_health

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
HEALTH = CFG["health"]
MIN_BRIGHT = float(HEALTH["min_brightness"])
MAX_BRIGHT = float(HEALTH["max_brightness"])
MIN_LAP = float(HEALTH["max_blur_laplacian_below"])
MAX_OCC = float(HEALTH["max_occlusion_pct"])


def _ok_frame(height: int = 80, width: int = 60) -> np.ndarray:
    """Sharp, mid-brightness strip with a clear wet/dry edge."""
    image = np.full((height, width, 3), 180, dtype=np.uint8)
    image[height // 2 :, :] = (40, 55, 70)
    # Add high-frequency texture so Laplacian variance stays high.
    rng = np.random.default_rng(307)
    noise = rng.integers(-18, 19, size=image.shape, dtype=np.int16)
    return np.clip(image.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def _dark_frame(height: int = 80, width: int = 60) -> np.ndarray:
    image = np.full((height, width, 3), 8, dtype=np.uint8)
    image[height // 2 :, :] = (4, 4, 4)
    return image


def _blur_frame(height: int = 80, width: int = 60) -> np.ndarray:
    sharp = _ok_frame(height, width)
    return cv2.GaussianBlur(sharp, (31, 31), 0)


def _occluded_frame(height: int = 80, width: int = 60) -> np.ndarray:
    """Most of the strip covered by a flat opaque block."""
    image = _ok_frame(height, width)
    image[:, : int(width * 0.7)] = 20
    return image


def _kwargs() -> dict:
    return dict(
        min_brightness=MIN_BRIGHT,
        max_brightness=MAX_BRIGHT,
        max_blur_laplacian_below=MIN_LAP,
        max_occlusion_pct=MAX_OCC,
    )


def test_yaml_exposes_frame_quality_thresholds() -> None:
    assert MIN_BRIGHT > 0
    assert MAX_BRIGHT > MIN_BRIGHT
    assert MIN_LAP > 0
    assert MAX_OCC > 0


def test_ok_synthetic_is_ok() -> None:
    result = assess_frame_health(_ok_frame(), **_kwargs())
    assert isinstance(result, FrameHealthResult)
    assert result.status == "ok"
    assert result.error is None
    assert result.brightness is not None and result.brightness >= MIN_BRIGHT
    assert result.laplacian_var is not None and result.laplacian_var >= MIN_LAP
    assert result.occlusion_pct is not None and result.occlusion_pct <= MAX_OCC
    assert all(result.checks.values())


def test_dark_synthetic_is_unknown() -> None:
    result = assess_frame_health(_dark_frame(), **_kwargs())
    assert result.status == "unknown"
    assert result.status != "normal"
    assert result.error == "too_dark"
    assert result.checks["brightness_ok"] is False
    assert result.brightness is not None and result.brightness < MIN_BRIGHT


def test_blur_synthetic_is_unknown() -> None:
    result = assess_frame_health(_blur_frame(), **_kwargs())
    assert result.status == "unknown"
    assert result.status != "normal"
    assert result.error == "too_blurry"
    assert result.checks["blur_ok"] is False
    assert result.laplacian_var is not None and result.laplacian_var < MIN_LAP


def test_occluded_strip_is_unknown() -> None:
    result = assess_frame_health(_occluded_frame(), **_kwargs())
    assert result.status == "unknown"
    assert result.status != "normal"
    assert result.error == "strip_occluded"
    assert result.checks["occlusion_ok"] is False
    assert result.occlusion_pct is not None and result.occlusion_pct > MAX_OCC


def test_invalid_frame_never_normal() -> None:
    result = assess_frame_health(np.zeros((0, 0, 3), dtype=np.uint8), **_kwargs())
    assert result.status == "unknown"
    assert result.status != "normal"
    assert result.error is not None
    assert "normal" not in result.error.lower()
