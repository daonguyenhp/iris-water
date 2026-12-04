"""Unit tests for overflow calibration level mapping math (T-304)."""

from src.vision.overflow_calib_math import (
    apply_strip_homography_stub,
    level_from_calibration_lines,
    line_mean_y,
    validate_level_geometry,
    waterline_y_to_level,
)


def test_endpoints_map_to_0_and_100() -> None:
    low_y, overflow_y = 820.0, 250.0
    at_low = waterline_y_to_level(low_y, low_y, overflow_y)
    at_overflow = waterline_y_to_level(overflow_y, low_y, overflow_y)
    assert at_low.error is None and at_low.level_pct == 0.0
    assert at_overflow.error is None and at_overflow.level_pct == 100.0


def test_midpoint_and_inverted_image_y() -> None:
    # Upright: overflow above low (smaller y).
    mid = waterline_y_to_level(535.0, 820.0, 250.0)
    assert mid.error is None
    assert abs(mid.level_pct - 50.0) < 0.01

    # Inverted camera: overflow below low (larger y); water rises → larger y.
    inv = waterline_y_to_level(750.0, 250.0, 820.0)
    assert inv.error is None
    assert abs(inv.level_pct - (100.0 * (250.0 - 750.0) / (250.0 - 820.0))) < 0.01
    assert inv.level_pct > 0.0


def test_optional_cm_from_span() -> None:
    result = waterline_y_to_level(535.0, 820.0, 250.0, span_cm=100.0)
    assert result.error is None
    assert abs(result.level_pct - 50.0) < 0.01
    assert abs(result.level_cm - 50.0) < 0.01


def test_invalid_zero_span_is_structured_error() -> None:
    result = waterline_y_to_level(400.0, 500.0, 500.0)
    assert result.level_pct is None
    assert result.level_cm is None
    assert result.error == "invalid_geometry_zero_span"
    assert "normal" not in result.error.lower()
    assert validate_level_geometry(500.0, 500.0) == "invalid_geometry_zero_span"


def test_invalid_nonfinite_and_span() -> None:
    bad_y = waterline_y_to_level(float("nan"), 820.0, 250.0)
    assert bad_y.level_pct is None and bad_y.error == "invalid_waterline_y"
    bad_span = waterline_y_to_level(400.0, 820.0, 250.0, span_cm=-1.0)
    assert bad_span.level_pct is None and bad_span.error == "invalid_span_cm"


def test_normalized_lines_and_clip() -> None:
    # SPEC-like normalized lines; height 1080 → low≈885.6, overflow≈270.
    low = [[0.10, 0.82], [0.90, 0.82]]
    overflow = [[0.10, 0.25], [0.90, 0.25]]
    assert abs(line_mean_y(low, image_height=1080) - 0.82 * 1080) < 1e-6
    mapped = level_from_calibration_lines(
        waterline_y=0.82 * 1080,
        low_line=low,
        overflow_line=overflow,
        image_height=1080,
    )
    assert mapped.error is None and mapped.level_pct == 0.0

    # Outside span clips to [0, 100] by default.
    above = waterline_y_to_level(100.0, 820.0, 250.0, clip=True)
    below = waterline_y_to_level(900.0, 820.0, 250.0, clip=True)
    assert above.level_pct == 100.0 and below.level_pct == 0.0


def test_homography_stub_documents_tilt_path() -> None:
    stub = apply_strip_homography_stub(
        [[0.08, 0.20], [0.18, 0.22], [0.17, 0.90], [0.07, 0.88]],
        target_size=(40, 200),
    )
    assert stub["implemented"] is False
    assert stub["H"] is None
    assert stub["error"] == "homography_warp_not_implemented"
    assert "tilting" in stub["note"].lower() or "upright" in stub["note"].lower()
