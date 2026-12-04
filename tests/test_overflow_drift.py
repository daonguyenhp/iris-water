"""Synthetic unit tests for ORB camera-drift detection."""

from pathlib import Path

import cv2
import numpy as np
import yaml

from src.vision.overflow_drift import DriftResult, estimate_camera_drift

ASSETS = Path(__file__).resolve().parent / "assets" / "overflow"
ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
HEALTH = CFG["health"]
MAX_DRIFT = float(HEALTH["max_drift_px"])
MIN_MATCHES = int(HEALTH["orb_min_matches"])


def _load(name: str) -> np.ndarray:
    path = ASSETS / name
    assert path.is_file(), f"missing fixture: {path}"
    # imdecode avoids OpenCV Unicode path failures on Windows.
    image = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    assert image is not None, f"unreadable fixture: {path}"
    return image


def test_yaml_exposes_max_drift_px() -> None:
    assert MAX_DRIFT > 0
    assert "orb_min_matches" in HEALTH


def test_identity_reference_is_ok() -> None:
    ref = _load("drift_ref.png")
    result = estimate_camera_drift(
        ref, ref, max_drift_px=MAX_DRIFT, orb_min_matches=MIN_MATCHES,
    )
    assert isinstance(result, DriftResult)
    assert result.status == "ok"
    assert result.error is None
    assert result.median_match_distance is not None
    assert result.median_match_distance <= MAX_DRIFT
    assert result.match_count >= MIN_MATCHES
    assert result.confidence > 0


def test_mild_shift_within_tolerance() -> None:
    ref = _load("drift_ref.png")
    mild = _load("drift_shift_mild.png")
    result = estimate_camera_drift(
        mild, ref, max_drift_px=MAX_DRIFT, orb_min_matches=min(15, MIN_MATCHES),
    )
    assert result.status == "ok"
    assert result.error is None
    assert result.median_match_distance is not None
    assert result.median_match_distance <= MAX_DRIFT


def test_hard_shift_is_calibration_lost() -> None:
    ref = _load("drift_ref.png")
    hard = _load("drift_shift_hard.png")
    result = estimate_camera_drift(
        hard, ref, max_drift_px=MAX_DRIFT, orb_min_matches=min(15, MIN_MATCHES),
    )
    assert result.status == "calibration_lost"
    assert result.error is not None
    assert "normal" not in result.error.lower()
    assert result.median_match_distance is None or result.median_match_distance > MAX_DRIFT


def test_blank_frame_is_calibration_lost() -> None:
    ref = _load("drift_ref.png")
    blank = np.full_like(ref, 128)
    result = estimate_camera_drift(
        blank, ref, max_drift_px=MAX_DRIFT, orb_min_matches=MIN_MATCHES,
    )
    assert result.status == "calibration_lost"
    assert result.confidence == 0.0
    assert result.error is not None


def test_invalid_input_returns_structured_error() -> None:
    result = estimate_camera_drift(
        np.zeros((0, 0), dtype=np.uint8),
        np.zeros((0, 0), dtype=np.uint8),
        max_drift_px=MAX_DRIFT,
        orb_min_matches=MIN_MATCHES,
    )
    assert result.status == "calibration_lost"
    assert result.confidence == 0.0
    assert result.median_match_distance is None
    assert result.error is not None
    assert "normal" not in result.error.lower()
