"""T-706 — Aggregated fail-safe: faults must never report status=normal."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import yaml

from src.vision.overflow_drift import estimate_camera_drift
from src.vision.overflow_health import assess_frame_health
from src.vision.overflow_monitor import OverflowMonitor

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "assets" / "overflow"
CFG = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
HEALTH = CFG["health"]


def _load_gray(name: str) -> np.ndarray:
    path = ASSETS / name
    image = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    assert image is not None
    return image


def _load_bgr(name: str) -> np.ndarray:
    path = ASSETS / name
    image = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
    assert image is not None
    return image


def _ok_strip(height: int = 80, width: int = 60) -> np.ndarray:
    image = np.full((height, width, 3), 180, dtype=np.uint8)
    image[height // 2 :, :] = (40, 55, 70)
    rng = np.random.default_rng(706)
    noise = rng.integers(-18, 19, size=image.shape, dtype=np.int16)
    return np.clip(image.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def _dark() -> np.ndarray:
    image = np.full((80, 60, 3), 8, dtype=np.uint8)
    image[40:, :] = (4, 4, 4)
    return image


def _blur() -> np.ndarray:
    return cv2.GaussianBlur(_ok_strip(), (31, 31), 0)


def _occluded() -> np.ndarray:
    image = _ok_strip()
    image[:, :42] = 20
    return image


def _health_kwargs() -> dict:
    return dict(
        min_brightness=float(HEALTH["min_brightness"]),
        max_brightness=float(HEALTH["max_brightness"]),
        max_blur_laplacian_below=float(HEALTH["max_blur_laplacian_below"]),
        max_occlusion_pct=float(HEALTH["max_occlusion_pct"]),
    )


def _calib(frame: np.ndarray) -> dict:
    h, w = frame.shape[:2]
    return {
        "schema_version": "1.0",
        "camera_id": "failsafe-cam",
        "image_size": {"width": w, "height": h},
        "overflow_line": [[0.0, 10.0 / h], [1.0, 10.0 / h]],
        "warn_line": [[0.0, 30.0 / h], [1.0, 30.0 / h]],
        "low_line": [[0.0, 90.0 / h], [1.0, 90.0 / h]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]],
                "top_pct": 100,
                "bottom_pct": 0,
            }
        ],
        "floor_roi": None,
        "reference": {"image_path": "data/overflow/reference.jpg"},
    }


def test_hard_shift_is_calibration_lost_never_normal() -> None:
    ref = _load_gray("drift_ref.png")
    hard = _load_gray("drift_shift_hard.png")
    result = estimate_camera_drift(
        hard,
        ref,
        max_drift_px=float(HEALTH["max_drift_px"]),
        orb_min_matches=min(15, int(HEALTH["orb_min_matches"])),
    )
    assert result.status == "calibration_lost"
    assert result.status != "normal"


def test_dark_blur_occluded_are_unknown_never_normal() -> None:
    statuses = []
    for frame in (_dark(), _blur(), _occluded()):
        result = assess_frame_health(frame, **_health_kwargs())
        assert result.status == "unknown"
        assert result.status != "normal"
        statuses.append(result.status)
    assert statuses.count("normal") == 0
    assert len(statuses) == 3


def test_monitor_faults_never_normal() -> None:
    cfg = dict(CFG)
    cfg["timing"] = dict(CFG["timing"])
    cfg["timing"]["confirm_frames"] = 1

    ref = _load_bgr("drift_ref.png")
    hard = _load_bgr("drift_shift_hard.png")
    mon = OverflowMonitor()
    mon.set_calibration(_calib(ref), reference_bgr=ref.copy())
    out = mon.analyze_frame(hard, cfg=cfg, persist=False)
    assert out["status"] == "calibration_lost"
    assert out["status"] != "normal"
    assert out["overflow_alarm"] is False

    for frame in (_dark(), _blur(), _occluded()):
        mon = OverflowMonitor()
        mon.set_calibration(_calib(frame), reference_bgr=frame.copy())
        out = mon.analyze_frame(frame, cfg=cfg, persist=False)
        # Health soft-fault → unknown (do not escalate ORB fail to calib_lost).
        assert out["status"] == "unknown"
        assert out["status"] != "normal"
        assert out["overflow_alarm"] is False
        assert (out.get("health") or {}).get("status") == "unknown"
