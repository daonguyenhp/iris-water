"""Synthetic unit tests for the overflow overlay drawer."""

from __future__ import annotations

import numpy as np

from src.vision.overflow_overlay import draw_overflow_overlay, encode_jpeg


def _calib(width: int = 320, height: int = 240) -> dict:
    return {
        "schema_version": "1.0",
        "camera_id": "test-cam",
        "image_size": {"width": width, "height": height},
        "overflow_line": [[0.10, 0.25], [0.90, 0.25]],
        "warn_line": [[0.10, 0.38], [0.90, 0.38]],
        "low_line": [[0.10, 0.82], [0.90, 0.82]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [
                    [0.08, 0.20],
                    [0.18, 0.20],
                    [0.18, 0.90],
                    [0.08, 0.90],
                ],
                "top_pct": 100.0,
                "bottom_pct": 0.0,
            }
        ],
    }


def _synthetic_frame(height: int = 240, width: int = 320) -> np.ndarray:
    frame = np.full((height, width, 3), (70, 90, 55), dtype=np.uint8)
    # Fake water body in lower portion.
    frame[120:, :] = (90, 60, 40)
    return frame


def test_overlay_returns_copy_and_does_not_mutate_input() -> None:
    frame = _synthetic_frame()
    original = frame.copy()
    out = draw_overflow_overlay(
        frame,
        _calib(),
        level_pct=73.4,
        status="warn",
        waterline_y=110.0,
        confidence=0.91,
        rate=1.8,
    )
    assert out is not frame
    assert np.array_equal(frame, original)
    assert out.shape == frame.shape
    assert out.dtype == np.uint8
    assert not np.array_equal(out, original)


def test_overlay_draws_on_grayscale_without_mutating() -> None:
    gray = np.full((180, 240), 128, dtype=np.uint8)
    original = gray.copy()
    out = draw_overflow_overlay(
        gray,
        _calib(240, 180),
        level_pct=40.0,
        status="normal",
    )
    assert np.array_equal(gray, original)
    assert out.ndim == 3 and out.shape[2] == 3
    assert out.shape[:2] == gray.shape


def test_overlay_status_alarm_overflow_differs_from_unknown() -> None:
    frame = _synthetic_frame()
    warn = draw_overflow_overlay(frame, _calib(), level_pct=80.0, status="warn")
    alarm = draw_overflow_overlay(
        frame, _calib(), level_pct=95.0, status="alarm_overflow"
    )
    unknown = draw_overflow_overlay(
        frame, _calib(), level_pct=None, status="unknown"
    )
    assert not np.array_equal(warn, alarm)
    assert not np.array_equal(alarm, unknown)


def test_overlay_handles_missing_optional_geometry() -> None:
    frame = _synthetic_frame()
    calib = {
        "overflow_line": [[0.1, 0.2], [0.9, 0.2]],
        "warn_line": [[0.1, 0.35], [0.9, 0.35]],
        "low_line": [[0.1, 0.8], [0.9, 0.8]],
        # no measurement_strips
    }
    out = draw_overflow_overlay(frame, calib, level_pct=10.0, status="alarm_low")
    assert out.shape == frame.shape
    assert out.dtype == np.uint8


def test_jpeg_roundtrip() -> None:
    frame = _synthetic_frame()
    rendered = draw_overflow_overlay(
        frame,
        _calib(),
        level_pct=55.0,
        status="normal",
        waterline_y=130.0,
    )
    jpg = encode_jpeg(rendered, quality=90)
    assert isinstance(jpg, bytes)
    assert len(jpg) > 100
    assert jpg[:2] == b"\xff\xd8"
    assert jpg[-2:] == b"\xff\xd9"
