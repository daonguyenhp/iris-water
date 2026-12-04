"""Unit tests for overflow level engine wiring (T-404)."""

from pathlib import Path

import numpy as np
import yaml

from src.vision.overflow_level import OverflowLevelEngine, update


ROOT = Path(__file__).resolve().parents[1]


def _cfg() -> dict:
    return yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))


def _strip_frame(
    height: int = 100,
    width: int = 40,
    waterline_y: int = 40,
) -> np.ndarray:
    image = np.full((height, width, 3), 210, dtype=np.uint8)
    image[waterline_y:, :] = (50, 70, 90)
    return image


def _calibration(height: int = 100, width: int = 40) -> dict:
    # low at bottom (y=90), overflow near top (y=10) → mid waterline ~50 → ~50%
    return {
        "schema_version": "1.0",
        "camera_id": "test-cam",
        "image_size": {"width": width, "height": height},
        "overflow_line": [[0.0, 10.0 / height], [1.0, 10.0 / height]],
        "warn_line": [[0.0, 30.0 / height], [1.0, 30.0 / height]],
        "low_line": [[0.0, 90.0 / height], [1.0, 90.0 / height]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]],
                "top_pct": 100,
                "bottom_pct": 0,
            }
        ],
    }


def test_update_returns_level_rate_confidence_on_clear_strip() -> None:
    cfg = _cfg()
    engine = OverflowLevelEngine(cfg)
    frame = _strip_frame(waterline_y=50)
    result = engine.update(frame, _calibration(), cfg, timestamp=0.0)
    assert result.error is None
    assert result.status in {"normal", "warn", "alarm_overflow", "alarm_low"}
    assert result.level_pct is not None
    assert 40.0 <= result.level_pct <= 60.0
    assert result.confidence >= cfg["measure"]["min_confidence"]
    assert result.latency_ms >= 0.0
    # rate needs ≥2 accepted samples
    second = engine.update(frame, _calibration(), cfg, timestamp=1.0)
    assert second.error is None
    assert second.rate is not None


def test_module_level_update_matches_engine_api() -> None:
    cfg = _cfg()
    frame = _strip_frame(waterline_y=50)
    result = update(frame, _calibration(), cfg, timestamp=0.0)
    assert "level_pct" in result.to_dict()
    assert result.confidence >= 0.0
    assert result.status != "unknown" or result.error is not None


def test_low_contrast_is_unknown_never_normal() -> None:
    cfg = _cfg()
    flat = np.full((100, 40, 3), 128, dtype=np.uint8)
    result = update(flat, _calibration(), cfg, timestamp=0.0)
    assert result.status == "unknown"
    assert result.error is not None
    assert result.status != "normal"
    assert "normal" not in (result.error or "").lower()


def test_missing_calibration_lines_are_calibration_lost() -> None:
    cfg = _cfg()
    frame = _strip_frame()
    bad = {"image_size": {"width": 40, "height": 100}}
    result = update(frame, bad, cfg, timestamp=0.0)
    assert result.status == "calibration_lost"
    assert result.error == "missing_calibration_lines"
    assert result.status != "normal"


def test_zero_span_geometry_is_calibration_lost() -> None:
    cfg = _cfg()
    frame = _strip_frame()
    cal = _calibration()
    cal["overflow_line"] = cal["low_line"]
    result = update(frame, cal, cfg, timestamp=0.0)
    assert result.status == "calibration_lost"
    assert result.error == "invalid_geometry_zero_span"


def test_low_confidence_path_is_unknown() -> None:
    cfg = _cfg()
    cfg = dict(cfg)
    cfg["measure"] = dict(cfg["measure"])
    cfg["measure"]["min_confidence"] = 1.1  # impossible
    frame = _strip_frame(waterline_y=50)
    result = update(frame, _calibration(), cfg, timestamp=0.0)
    assert result.status == "unknown"
    assert result.error == "low_confidence"
    assert result.status != "normal"
