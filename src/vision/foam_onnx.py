"""CPU inference for an Ultralytics YOLOv8 segmentation ONNX export."""

from __future__ import annotations

from ast import literal_eval
from functools import lru_cache
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import onnxruntime as ort

from src.utils.config import resolve_model_path


@lru_cache(maxsize=2)
def _load_model(
    path: Path,
) -> tuple[ort.InferenceSession, str, int, int, dict[int, str]]:
    options = ort.SessionOptions()
    # Leave capacity for the camera and its JPEG encoder while inference runs.
    options.intra_op_num_threads = 2
    session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
    model_input = session.get_inputs()[0]
    batch, channels, height, width = model_input.shape
    if batch != 1 or channels != 3 or not isinstance(height, int) or not isinstance(width, int):
        raise ValueError("Foam ONNX model must have a fixed 1×3×H×W input")
    metadata = session.get_modelmeta().custom_metadata_map
    names = literal_eval(metadata.get("names", "{}"))
    if metadata.get("task") != "segment" or not isinstance(names, dict) or not names:
        raise ValueError("Foam ONNX model must be a segmentation export with class names")
    return session, model_input.name, width, height, {int(idx): str(name).lower() for idx, name in names.items()}


def segment_foam_onnx(
    roi: np.ndarray, model_cfg: dict[str, Any]
) -> tuple[np.ndarray, list[tuple[int, int, int, int, float]]]:
    """Return the foam mask and boxes in the original ROI coordinates."""
    weights = model_cfg.get("weights_path")
    path = resolve_model_path(weights)
    if path is None or not path.is_file():
        raise FileNotFoundError(f"Foam ONNX weights missing: {weights}")
    session, input_name, input_w, input_h, labels = _load_model(path)

    roi_h, roi_w = roi.shape[:2]
    scale = min(input_w / roi_w, input_h / roi_h)
    resized_w = max(1, round(roi_w * scale))
    resized_h = max(1, round(roi_h * scale))
    left = (input_w - resized_w) // 2
    top = (input_h - resized_h) // 2
    resized = cv2.resize(roi, (resized_w, resized_h), interpolation=cv2.INTER_LINEAR)
    padded = cv2.copyMakeBorder(
        resized,
        top,
        input_h - resized_h - top,
        left,
        input_w - resized_w - left,
        cv2.BORDER_CONSTANT,
        value=(114, 114, 114),
    )
    blob = cv2.dnn.blobFromImage(padded, 1 / 255, swapRB=True)
    predictions, prototypes = session.run(None, {input_name: blob})
    proto = prototypes[0]
    mask_channels, proto_h, proto_w = proto.shape
    rows = predictions[0].T
    if rows.shape[1] != 4 + len(labels) + mask_channels:
        raise ValueError("Foam ONNX model outputs must contain boxes, class scores and mask coefficients")

    class_scores = rows[:, 4 : 4 + len(labels)]
    class_ids = class_scores.argmax(axis=1)
    scores = class_scores[np.arange(len(rows)), class_ids]
    threshold = float(model_cfg.get("conf", 0.25))
    wanted = {str(name).lower() for name in model_cfg.get("class_names", ["foam"])}
    allowed = [idx for idx, name in labels.items() if not wanted or name in wanted]
    selected = (scores > threshold) & np.isin(class_ids, allowed)
    source_mask = np.zeros((roi_h, roi_w), dtype=np.uint8)
    if not selected.any():
        return source_mask, []

    boxes = rows[selected, :4].copy()
    boxes[:, :2] -= boxes[:, 2:] / 2
    box_scores = scores[selected]
    mask_coefficients = rows[selected, -mask_channels:]
    keep = cv2.dnn.NMSBoxesBatched(
        boxes.tolist(), box_scores.tolist(), class_ids[selected].tolist(), threshold, float(model_cfg.get("iou", 0.7))
    )
    proto_flat = proto.reshape(mask_channels, -1)
    detected = []
    for idx in np.asarray(keep, dtype=int).reshape(-1)[:300]:
        x1, y1, box_w, box_h = boxes[idx]
        x2, y2 = x1 + box_w, y1 + box_h
        src_x1 = int(np.clip((x1 - left) * roi_w / resized_w, 0, roi_w))
        src_y1 = int(np.clip((y1 - top) * roi_h / resized_h, 0, roi_h))
        src_x2 = int(np.clip((x2 - left) * roi_w / resized_w, 0, roi_w))
        src_y2 = int(np.clip((y2 - top) * roi_h / resized_h, 0, roi_h))
        if src_x2 <= src_x1 or src_y2 <= src_y1:
            continue

        # Crop logits to this instance's box before removing the model's input padding.
        px1, px2 = np.clip(np.ceil(np.array([x1, x2]) * proto_w / input_w).astype(int), 0, proto_w)
        py1, py2 = np.clip(np.ceil(np.array([y1, y2]) * proto_h / input_h).astype(int), 0, proto_h)
        logits = (mask_coefficients[idx] @ proto_flat).reshape(proto_h, proto_w)
        cropped = np.zeros_like(logits)
        cropped[py1:py2, px1:px2] = logits[py1:py2, px1:px2]
        input_mask = cv2.resize(cropped, (input_w, input_h), interpolation=cv2.INTER_LINEAR)
        unpadded = input_mask[top : top + resized_h, left : left + resized_w]
        roi_mask = cv2.resize(unpadded, (roi_w, roi_h), interpolation=cv2.INTER_LINEAR)
        source_mask[roi_mask > 0] = 255
        detected.append((src_x1, src_y1, src_x2, src_y2, float(box_scores[idx])))

    return source_mask, detected
