"""Unit tests for OverflowMonitor (T-407) — mock frames / L0 gates."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import yaml

from src.vision.overflow_drift import DriftResult
from src.vision.overflow_health import FrameHealthResult
from src.vision.overflow_monitor import OverflowMonitor


ROOT = Path(__file__).resolve().parents[1]


def _cfg() -> dict:
    return yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))


def _strip_frame(
    height: int = 100,
    width: int = 40,
    waterline_y: int = 50,
) -> np.ndarray:
    image = np.full((height, width, 3), 210, dtype=np.uint8)
    image[waterline_y:, :] = (50, 70, 90)
    return image


def _calibration(height: int = 100, width: int = 40) -> dict:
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
        "floor_roi": None,
        "reference": {"image_path": "data/overflow/reference.jpg"},
    }


def _ok_health(*_args: Any, **_kwargs: Any) -> FrameHealthResult:
    return FrameHealthResult(
        status="ok",
        brightness=120.0,
        laplacian_var=80.0,
        occlusion_pct=0.0,
        checks={"brightness_ok": True, "blur_ok": True, "occlusion_ok": True},
        error=None,
    )


def _ok_drift(*_args: Any, **_kwargs: Any) -> DriftResult:
    return DriftResult(
        status="ok",
        confidence=0.9,
        median_match_distance=1.0,
        match_count=40,
        error=None,
    )


def _monitor_with_l0_ok(
    monkeypatch: Any,
    *,
    frame: Optional[np.ndarray] = None,
) -> tuple[OverflowMonitor, np.ndarray]:
    import src.vision.overflow_monitor as mod

    monkeypatch.setattr(mod, "assess_frame_health", _ok_health)
    monkeypatch.setattr(mod, "estimate_camera_drift", _ok_drift)

    mon = OverflowMonitor()
    img = frame if frame is not None else _strip_frame()
    mon.set_calibration(_calibration(), reference_bgr=img.copy())
    # Fast confirm so status can leave unknown quickly in tests.
    cfg = _cfg()
    cfg["timing"] = dict(cfg["timing"])
    cfg["timing"]["confirm_frames"] = 1
    cfg["timing"]["clear_frames"] = 1
    cfg["timing"]["interval_sec"] = 0.1
    mon._ensure_engines(cfg)
    return mon, img


def test_snapshot_enable_disable_and_reset_source(monkeypatch: Any) -> None:
    mon, img = _monitor_with_l0_ok(monkeypatch)
    snap = mon.snapshot()
    assert snap["enabled"] is True
    assert snap["calibration_loaded"] is True
    assert snap["last"] is None

    mon.set_enabled(False)
    snap = mon.snapshot()
    assert snap["enabled"] is False
    assert snap["last"] is None

    mon.set_enabled(True)
    payload = mon.analyze_frame(img, cfg=_cfg(), persist=False)
    assert "status" in payload
    mon.reset_source()
    snap = mon.snapshot()
    assert snap["last"] is None


def test_analyze_frame_healthy_path_returns_structured_status(monkeypatch: Any) -> None:
    mon, img = _monitor_with_l0_ok(monkeypatch)
    cfg = _cfg()
    cfg["timing"] = dict(cfg["timing"])
    cfg["timing"]["confirm_frames"] = 1
    cfg["timing"]["interval_sec"] = 0.1
    # Warm rule engine past confirm with two samples.
    mon.analyze_frame(img, cfg=cfg, timestamp=0.0, persist=False)
    out = mon.analyze_frame(img, cfg=cfg, timestamp=1.0, persist=False)
    assert out["status"] in {"normal", "warn", "alarm_overflow", "alarm_low", "unknown"}
    assert "level_pct" in out
    assert "confidence" in out
    assert "latency_ms" in out
    assert "health" in out and out["health"]["status"] == "ok"
    assert "drift" in out and out["drift"]["status"] == "ok"
    assert out["error"] is None or out["status"] == "unknown"
    snap = mon.snapshot()
    assert snap["last"] is not None
    assert snap["last"]["status"] == out["status"]


def test_health_failure_never_reports_normal(monkeypatch: Any) -> None:
    import src.vision.overflow_monitor as mod

    monkeypatch.setattr(
        mod,
        "assess_frame_health",
        lambda *a, **k: FrameHealthResult(
            "unknown", 10.0, 80.0, 0.0,
            {"brightness_ok": False, "blur_ok": True, "occlusion_ok": True},
            "too_dark",
        ),
    )
    monkeypatch.setattr(mod, "estimate_camera_drift", _ok_drift)

    mon = OverflowMonitor()
    img = _strip_frame()
    mon.set_calibration(_calibration(), reference_bgr=img.copy())
    out = mon.analyze_frame(img, cfg=_cfg(), persist=False)
    assert out["status"] == "unknown"
    assert out["status"] != "normal"
    assert out["error"] == "too_dark"
    assert out["overflow_alarm"] is False


def test_drift_failure_is_calibration_lost(monkeypatch: Any) -> None:
    import src.vision.overflow_monitor as mod

    monkeypatch.setattr(mod, "assess_frame_health", _ok_health)
    monkeypatch.setattr(
        mod,
        "estimate_camera_drift",
        lambda *a, **k: DriftResult(
            "calibration_lost", 0.0, 20.0, 5, "drift_exceeds_max_px"
        ),
    )

    mon = OverflowMonitor()
    img = _strip_frame()
    mon.set_calibration(_calibration(), reference_bgr=img.copy())
    out = mon.analyze_frame(img, cfg=_cfg(), persist=False)
    assert out["status"] == "calibration_lost"
    assert out["status"] != "normal"
    assert out["overflow_alarm"] is False
    assert out["drift"]["status"] == "calibration_lost"


def test_missing_calibration_is_calibration_lost() -> None:
    mon = OverflowMonitor()
    out = mon.analyze_frame(_strip_frame(), cfg=_cfg(), persist=False)
    assert out["status"] == "calibration_lost"
    assert out["error"] is not None
    assert out["overflow_alarm"] is False


def test_background_loop_latest_frame_only(monkeypatch: Any) -> None:
    mon, img = _monitor_with_l0_ok(monkeypatch)
    cfg = _cfg()
    cfg["timing"] = dict(cfg["timing"])
    cfg["timing"]["interval_sec"] = 0.5

    frames = {"n": 0, "lock": threading.Lock()}

    def get_frame() -> Optional[np.ndarray]:
        with frames["lock"]:
            frames["n"] += 1
            # Always return a copy of the same latest frame.
            return img.copy()

    calls: list[Dict[str, Any]] = []

    def persist_cb(payload: Dict[str, Any], overlay, create_event: bool) -> None:
        calls.append(payload)

    mon.configure(get_frame=get_frame, persist_cb=persist_cb)
    # Force short interval via monkeypatched load_config
    import src.vision.overflow_monitor as mod

    monkeypatch.setattr(mod, "load_config", lambda name: cfg)
    mon.start()
    try:
        deadline = time.time() + 2.5
        while time.time() < deadline and len(calls) < 1:
            time.sleep(0.1)
        assert frames["n"] >= 1
        snap = mon.snapshot()
        assert snap["enabled"] is True
        assert snap["calibration_loaded"] is True
        assert snap["last"] is not None or len(calls) >= 1
    finally:
        mon.stop()
        mon._thread.join(timeout=2.0) if mon._thread else None
