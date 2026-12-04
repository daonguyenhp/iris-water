"""Exercise the packaged segmentation export and the model-to-camera geometry."""

from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

from src.vision.foam_coverage import estimate_foam_coverage
from src.vision.foam_onnx import segment_foam_onnx


def test_bundled_foam_model_loads_and_segments() -> None:
    cfg = {"model": {"backend": "onnx", "weights_path": "models/foam/best.onnx", "conf": 0.35}}
    result = estimate_foam_coverage("datasets/foam/samples/be_1.png", cfg, draw_overlay=True)

    assert result.error is None
    assert result.backend == "onnx"
    assert 20 < result.coverage_pct < 40
    assert result.overlay_bgr is not None and result.overlay_bgr.shape == (400, 600, 3)

    blank = estimate_foam_coverage(np.zeros((240, 640, 3), dtype=np.uint8), cfg, draw_overlay=False)
    assert blank.error is None
    assert blank.foam_pixels == 0


def test_foam_model_decodes_boxes_and_masks_without_letterbox_padding() -> None:
    # Rows encode center x/y, width/height, score and one prototype coefficient.
    predictions = np.array(
        [[80, 80, 80, 40, 0.9, 1], [80, 80, 80, 40, 0.8, 1], [80, 15, 80, 20, 0.95, 1]],
        dtype=np.float32,
    ).T[None]
    prototypes = np.ones((1, 1, 40, 40), dtype=np.float32)
    session = Mock()
    session.run.return_value = [predictions, prototypes]
    roi = np.full((80, 160, 3), (30, 60, 90), dtype=np.uint8)
    cfg = {"weights_path": Path("models/foam/best.onnx"), "conf": 0.35}

    with patch("src.vision.foam_onnx._load_model", return_value=(session, "images", 160, 160, {0: "foam"})):
        mask, boxes = segment_foam_onnx(roi, cfg)

    assert len(boxes) == 1  # Discard the duplicate and the detection entirely in padding.
    assert boxes[0][:4] == (40, 20, 120, 60)
    assert mask.shape == roi.shape[:2]
    assert np.all(mask[25:55, 45:115] == 255)
    assert not mask[:15].any()
    assert not mask[65:].any()
    assert not mask[:, :35].any()
    assert not mask[:, 125:].any()

    blob = session.run.call_args.args[1]["images"]
    assert np.allclose(blob[0, :, 10, 10], np.full(3, 114 / 255))
    assert np.allclose(blob[0, :, 50, 10], np.array([90, 60, 30]) / 255)
