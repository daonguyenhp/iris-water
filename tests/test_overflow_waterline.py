"""Synthetic unit tests for the classical strip waterline estimator."""

import numpy as np

from src.vision.overflow_waterline import (
    column_gradients_and_contrast,
    estimate_waterline,
    extract_strip,
    median_waterline_y,
)


def _strip(height: int = 60, width: int = 30, waterline_y: int = 22) -> np.ndarray:
    image = np.full((height, width, 3), 210, dtype=np.uint8)
    image[waterline_y:, :] = (50, 70, 90)
    return image


def test_extract_strip_and_global_coordinate() -> None:
    frame = np.full((90, 80, 3), 25, dtype=np.uint8)
    frame[10:70, 20:50] = _strip()
    strip, box = extract_strip(frame, (20, 10, 50, 70))
    result = estimate_waterline(frame, (20, 10, 50, 70))
    assert strip.shape == (60, 30, 3)
    assert box == (20, 10, 50, 70)
    assert result.waterline_y_strip == 22.0
    assert result.waterline_y == 32.0


def test_known_horizontal_waterline() -> None:
    result = estimate_waterline(_strip(waterline_y=18))
    expected_level = 100.0 * (1.0 - 18.0 / 59.0)
    assert result.error is None
    assert abs(result.waterline_y_strip - 18.0) <= 1.0
    assert abs(result.level_pct - expected_level) <= 2.0
    assert result.confidence >= 0.9


def test_low_contrast_is_unknown_measurement() -> None:
    result = estimate_waterline(np.full((40, 20, 3), 128, dtype=np.uint8))
    assert result.waterline_y is None
    assert result.level_pct is None
    assert result.confidence == 0.0
    assert result.error == "waterline_not_found"


def test_median_rejects_column_outliers() -> None:
    image = _strip(height=64, width=40, waterline_y=30)
    image[:12, :4] = 235
    image[12:, :4] = 20
    candidates, scores = column_gradients_and_contrast(image)
    waterline = median_waterline_y(candidates, scores)
    assert waterline is not None
    assert abs(waterline - 30.0) <= 1.0


def test_mild_sensor_noise_remains_stable() -> None:
    rng = np.random.default_rng(301)
    image = _strip(height=64, width=48, waterline_y=35).astype(np.int16)
    noisy = np.clip(image + rng.normal(0, 3, image.shape), 0, 255).astype(np.uint8)
    result = estimate_waterline(noisy)
    assert result.error is None
    assert abs(result.waterline_y_strip - 35.0) <= 1.0
    assert result.confidence >= 0.8


def test_invalid_frame_returns_structured_error() -> None:
    result = estimate_waterline(np.zeros((0, 0, 3), dtype=np.uint8))
    assert result.waterline_y is None
    assert result.level_pct is None
    assert result.confidence == 0.0
    assert result.error is not None
    assert "normal" not in result.error.lower()
