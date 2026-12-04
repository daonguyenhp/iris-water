"""Unit tests for optional ROI selection, ONNX ROI override, and adaptive video sampling."""

from __future__ import annotations

from src.api import server
from src.vision.foam_coverage import estimate_foam_coverage
from src.vision.foam_monitor import foam_monitor, resolve_roi_box_from_norm
from src.vision.foam_video import _resolve_video_step


def test_roi_norm_resolution_and_api_roundtrip() -> None:
    prev = foam_monitor.get_roi_norm()
    try:
        assert server.set_vision_roi(server.VisionRoiRequest(roi=None)) == {"ok": True, "roi": None}
        assert server.get_vision_roi() == {"ok": True, "roi": None}

        saved = server.set_vision_roi(server.VisionRoiRequest(roi=[0.1, 0.2, 0.8, 0.9]))
        assert saved == {"ok": True, "roi": [0.1, 0.2, 0.8, 0.9]}
        assert resolve_roi_box_from_norm(foam_monitor.get_roi_norm(), 1000, 500) == (100, 100, 800, 450)

        # Tiny rectangle (<2% width/height) clears ROI back to None
        cleared = server.set_vision_roi(server.VisionRoiRequest(roi=[0.5, 0.5, 0.505, 0.505]))
        assert cleared == {"ok": True, "roi": None}
    finally:
        foam_monitor.set_roi_norm(prev)


def test_onnx_estimate_respects_roi_override_and_disables_debris_boxes() -> None:
    cfg = {"model": {"backend": "onnx", "weights_path": "models/foam/best.onnx", "conf": 0.35}}
    res = estimate_foam_coverage(
        "datasets/foam/samples/be_1.png",
        cfg,
        draw_overlay=True,
        roi_box_override=(60, 40, 540, 360),
    )
    assert res.error is None
    assert res.backend == "onnx"
    assert res.roi_box == (60, 40, 540, 360)
    assert res.debris is not None
    assert res.debris["count"] == 0
    assert res.debris["items"] == []


def test_adaptive_video_step_selection() -> None:
    # 30 fps * 30s = 900 frames, max_frames = 30 -> even_step = 30 (> base_step = 15)
    assert _resolve_video_step(30.0, 900, None, 30, 2.0) == 30
    # Manual every_n_frames overrides adaptive calculation
    assert _resolve_video_step(30.0, 900, 10, 30, 2.0) == 10
    # Short clip: base_step = round(30 / 2) = 15 (> even_step = ceil(150/30) = 5)
    assert _resolve_video_step(30.0, 150, None, 30, 2.0) == 15
