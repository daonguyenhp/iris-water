"""Unit tests for overflow calibration store (T-402)."""

from __future__ import annotations

import tempfile
from pathlib import Path

import yaml

from src.vision.overflow_calibration import (
    CalibrationError,
    calibration_file_path,
    list_calibrations,
    load_calibration,
    parse_calibration,
    resolve_calibrations_dir,
    save_calibration,
    validate_calibration_dict,
)

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))


def _valid_payload(**overrides):
    data = {
        "schema_version": "1.0",
        "camera_id": "wwtp-camera-01",
        "image_size": {"width": 1920, "height": 1080},
        "overflow_line": [[0.10, 0.25], [0.90, 0.25]],
        "warn_line": [[0.10, 0.38], [0.90, 0.38]],
        "low_line": [[0.10, 0.82], [0.90, 0.82]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [[0.08, 0.20], [0.18, 0.20], [0.18, 0.90], [0.08, 0.90]],
                "top_pct": 100,
                "bottom_pct": 0,
            }
        ],
        "floor_roi": None,
        "reference": {
            "image_path": "data/overflow/reference.jpg",
            "orb_descriptors_path": "data/overflow/reference_orb.npz",
        },
    }
    data.update(overrides)
    return data


def test_yaml_exposes_calibrations_dir() -> None:
    assert "paths" in CFG
    assert CFG["paths"]["calibrations_dir"] == "data/overflow/calibrations"


def test_parse_spec_example() -> None:
    calib = parse_calibration(_valid_payload())
    assert calib.camera_id == "wwtp-camera-01"
    assert calib.image_size.width == 1920
    assert calib.reference.orb_descriptors_path.endswith(".npz")
    assert validate_calibration_dict(_valid_payload()) is None


def test_zero_span_and_warn_order_are_structured_errors() -> None:
    bad_span = _valid_payload(
        overflow_line=[[0.1, 0.5], [0.9, 0.5]],
        warn_line=[[0.1, 0.5], [0.9, 0.5]],
        low_line=[[0.1, 0.5], [0.9, 0.5]],
    )
    assert validate_calibration_dict(bad_span) == "invalid_geometry_zero_span"

    bad_warn = _valid_payload(
        warn_line=[[0.1, 0.90], [0.9, 0.90]],
    )
    try:
        parse_calibration(bad_warn)
        raise AssertionError("expected CalibrationError")
    except CalibrationError as exc:
        assert exc.code == "invalid_warn_line_order"
        assert "normal" not in exc.code.lower()


def test_missing_reference_and_strips() -> None:
    no_ref = _valid_payload(reference={"image_path": "", "orb_descriptors_path": None})
    assert validate_calibration_dict(no_ref) == "missing_reference_image"

    no_strips = _valid_payload(measurement_strips=[])
    assert validate_calibration_dict(no_strips) == "missing_measurement_strips"

    optional_orb = _valid_payload(
        reference={"image_path": "data/overflow/reference.jpg", "orb_descriptors_path": None}
    )
    assert parse_calibration(optional_orb).reference.orb_descriptors_path is None


def test_roundtrip_atomic_save_and_load() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp) / "calibrations"
        path = save_calibration(_valid_payload(), store_dir=store)
        assert path == calibration_file_path("wwtp-camera-01", store)
        assert path.is_file()

        loaded = load_calibration("wwtp-camera-01", store_dir=store)
        assert loaded.to_dict()["overflow_line"][0][1] == 0.25
        assert list_calibrations(store_dir=store) == ["wwtp-camera-01"]

        payload = _valid_payload(
            floor_roi=[[0.1, 0.7], [0.9, 0.7], [0.9, 0.95], [0.1, 0.95]]
        )
        save_calibration(payload, store_dir=store)
        again = load_calibration("wwtp-camera-01", store_dir=store)
        assert again.floor_roi is not None and len(again.floor_roi) == 4


def test_load_missing_is_structured_error() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        try:
            load_calibration("missing-cam", store_dir=tmp)
            raise AssertionError("expected CalibrationError")
        except CalibrationError as exc:
            assert exc.code == "calibration_not_found"
            assert "error" in exc.to_dict()


def test_resolve_dir_from_yaml() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        resolved = resolve_calibrations_dir(CFG, root=root)
        assert resolved == (root / "data" / "overflow" / "calibrations").resolve()
