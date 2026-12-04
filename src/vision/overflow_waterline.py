"""Classical waterline estimation inside a calibrated vertical strip."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np


@dataclass
class WaterlineResult:
    waterline_y: Optional[float]
    waterline_y_strip: Optional[float]
    level_pct: Optional[float]
    confidence: float
    roi_box: Tuple[int, int, int, int]
    valid_columns: int
    total_columns: int
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def extract_strip(
    frame: np.ndarray,
    roi_box: Optional[Sequence[int]] = None,
) -> Tuple[np.ndarray, Tuple[int, int, int, int]]:
    """Extract ``(x1, y1, x2, y2)`` from a BGR/gray frame."""
    if frame is None or not isinstance(frame, np.ndarray) or frame.ndim not in (2, 3) or frame.size == 0:
        raise ValueError("frame must be a non-empty gray or BGR image")
    height, width = frame.shape[:2]
    if roi_box is None:
        box = (0, 0, width, height)
    else:
        if len(roi_box) != 4:
            raise ValueError("roi_box must contain x1, y1, x2, y2")
        x1, y1, x2, y2 = (int(value) for value in roi_box)
        box = (
            max(0, min(width, x1)),
            max(0, min(height, y1)),
            max(0, min(width, x2)),
            max(0, min(height, y2)),
        )
    x1, y1, x2, y2 = box
    if x2 - x1 < 3 or y2 - y1 < 5:
        raise ValueError(f"measurement strip is too small: {box}")
    return frame[y1:y2, x1:x2], box


def _to_gray_f32(strip: np.ndarray, blur_ksize: int = 5) -> np.ndarray:
    if strip.ndim == 3:
        gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY)
    elif strip.ndim == 2:
        gray = strip
    else:
        raise ValueError("strip must be a gray or BGR image")
    k = int(blur_ksize)
    if k < 1:
        return gray.astype(np.float32)
    if k % 2 == 0:
        k += 1
    return cv2.GaussianBlur(gray, (k, k), 0).astype(np.float32)


def column_gradients_and_contrast(
    strip: np.ndarray,
    *,
    contrast_window: int = 4,
    min_contrast: float = 8.0,
) -> Tuple[np.ndarray, np.ndarray]:
    """Return one candidate row and wet/dry edge score per image column."""
    # Keep 3x3 here: heavier blur shifts per-column argmax onto texture seams.
    gray_f = _to_gray_f32(strip, blur_ksize=3)
    height, width = gray_f.shape
    window = max(1, min(int(contrast_window), (height - 1) // 3))
    candidates = np.full(width, np.nan, dtype=np.float32)
    scores = np.zeros(width, dtype=np.float32)

    for x in range(width):
        column = gray_f[:, x]
        gradient = np.abs(np.diff(column))
        if gradient.size <= 2 * window:
            continue
        gradient[:window] = 0.0
        gradient[-window:] = 0.0
        if float(np.max(gradient)) <= 0.0:
            continue
        y = int(np.argmax(gradient)) + 1
        above = column[max(0, y - window):y]
        below = column[y:min(height, y + window)]
        if above.size == 0 or below.size == 0:
            continue
        contrast = abs(float(np.mean(below) - np.mean(above)))
        edge = float(gradient[y - 1])
        if contrast >= min_contrast:
            candidates[x] = float(y)
            scores[x] = min(edge, contrast)
    return candidates, scores


def median_waterline_y(
    candidates: np.ndarray,
    scores: Optional[np.ndarray] = None,
) -> Optional[float]:
    """Compute a robust median row after rejecting spatial outliers."""
    values = np.asarray(candidates, dtype=np.float32)
    valid = np.isfinite(values)
    if scores is not None:
        valid &= np.asarray(scores) > 0
    values = values[valid]
    if values.size == 0:
        return None
    initial = float(np.median(values))
    deviations = np.abs(values - initial)
    mad = float(np.median(deviations))
    tolerance = max(2.0, 3.0 * mad)
    inliers = values[deviations <= tolerance]
    return float(np.median(inliers)) if inliers.size else initial


def _row_local_contrast(profile: np.ndarray, contrast_window: int) -> np.ndarray:
    height = int(profile.shape[0])
    window = max(1, min(int(contrast_window), (height - 1) // 3))
    local = np.zeros(height, dtype=np.float32)
    for y in range(window, height - window):
        above = float(np.mean(profile[y - window:y]))
        below = float(np.mean(profile[y:y + window]))
        local[y] = abs(below - above)
    return local


def _polarity_stats(
    gray_f: np.ndarray,
    y: int,
    contrast_window: int,
) -> Tuple[float, float]:
    """Return (mean_abs_signed_step, polarity_consistency) at row y."""
    height, width = gray_f.shape
    window = max(1, min(int(contrast_window), (height - 1) // 3))
    y = int(np.clip(y, window, height - window - 1))
    above = gray_f[max(0, y - window):y]
    below = gray_f[y:min(height, y + window)]
    if above.size == 0 or below.size == 0 or width == 0:
        return 0.0, 0.0
    delta = above.mean(axis=0) - below.mean(axis=0)
    mean_mag = float(np.mean(np.abs(delta)))
    strong = np.abs(delta) >= 3.0
    if not np.any(strong):
        return mean_mag, 0.0
    pos = int(np.sum((delta > 0) & strong))
    neg = int(np.sum((delta < 0) & strong))
    consistency = max(pos, neg) / float(max(1, pos + neg))
    return mean_mag, float(consistency)


def select_waterline_row(
    strip: np.ndarray,
    candidates: np.ndarray,
    scores: np.ndarray,
    *,
    contrast_window: int = 4,
    min_contrast: float = 8.0,
    edge_margin: float = 0.10,
    min_col_frac: float = 0.06,
) -> Optional[float]:
    """Pick waterline row via row-profile peaks + global partition + column refine.

    Column-wise argmax alone is distracted by vertical texture inside painted
    dry/wet bands. Scoring row peaks by global above/below contrast and polarity
    consistency prefers the true horizontal waterline.
    """
    # Row profile uses slightly stronger blur than column argmax.
    gray_f = _to_gray_f32(strip, blur_ksize=5)
    height, width = gray_f.shape
    if height < 5 or width < 3:
        return None

    profile = np.median(gray_f, axis=1)
    local = _row_local_contrast(profile, contrast_window)
    csum = np.cumsum(profile)

    def region_mean(start: int, stop: int) -> float:
        if stop <= start:
            return 0.0
        total = float(csum[stop - 1] - (csum[start - 1] if start > 0 else 0.0))
        return total / float(stop - start)

    window = max(1, min(int(contrast_window), (height - 1) // 3))
    margin = float(np.clip(edge_margin, 0.0, 0.45))
    y_lo = max(window + 1, int(margin * height))
    y_hi = min(height - window - 1, int((1.0 - margin) * height))
    if y_hi <= y_lo:
        y_lo, y_hi = window + 1, height - window - 1

    min_cols = max(3, int(round(float(min_col_frac) * width)))
    near_tol = max(6.0, 1.5 * float(contrast_window))
    peaks: List[Tuple[float, float]] = []

    for y in range(y_lo, y_hi):
        if local[y] < float(min_contrast):
            continue
        if not (local[y] >= local[y - 1] and local[y] >= local[y + 1]):
            continue
        global_c = abs(region_mean(0, y) - region_mean(y, height))
        mean_mag, consistency = _polarity_stats(gray_f, y, contrast_window)
        near = (
            np.isfinite(candidates)
            & (scores > 0)
            & (np.abs(candidates - float(y)) <= near_tol)
        )
        n_near = int(np.count_nonzero(near))
        score = (0.70 * global_c + 0.30 * float(local[y])) * mean_mag * max(consistency, 0.35)
        if n_near >= min_cols:
            score *= 1.0 + 0.12 * float(np.log1p(n_near))
        else:
            score *= 0.50
        peaks.append((float(score), float(y)))

    if not peaks:
        return median_waterline_y(candidates, scores)

    peaks.sort(key=lambda item: item[0], reverse=True)
    chosen = peaks[0][1]
    near = (
        np.isfinite(candidates)
        & (scores > 0)
        & (np.abs(candidates - chosen) <= near_tol)
    )
    if int(np.count_nonzero(near)) >= min_cols:
        return float(np.average(candidates[near], weights=scores[near]))
    return float(chosen)


def waterline_confidence(
    candidates: np.ndarray,
    scores: np.ndarray,
    waterline_y: Optional[float],
    strip_height: int,
) -> float:
    """Combine valid-column coverage, edge strength, and row agreement."""
    if waterline_y is None:
        return 0.0
    values = np.asarray(candidates, dtype=np.float32)
    edge_scores = np.asarray(scores, dtype=np.float32)
    valid = np.isfinite(values) & (edge_scores > 0)
    if not np.any(valid):
        return 0.0
    # Prefer columns that agree with the selected row (hybrid selector).
    near = valid & (np.abs(values - float(waterline_y)) <= max(6.0, 0.05 * max(1, strip_height)))
    if np.any(near):
        coverage = float(np.mean(near))
        strength = float(np.clip(np.median(edge_scores[near]) / 40.0, 0.0, 1.0))
        spread = float(np.median(np.abs(values[near] - waterline_y)))
    else:
        coverage = float(np.mean(valid))
        strength = float(np.clip(np.median(edge_scores[valid]) / 40.0, 0.0, 1.0))
        spread = float(np.median(np.abs(values[valid] - waterline_y)))
    consistency = float(np.clip(1.0 - spread / max(2.0, strip_height * 0.08), 0.0, 1.0))
    return round(coverage * strength * consistency, 4)


def estimate_waterline(
    frame: np.ndarray,
    roi_box: Optional[Sequence[int]] = None,
    *,
    contrast_window: int = 4,
    min_contrast: float = 8.0,
    edge_margin: float = 0.10,
    min_col_frac: float = 0.06,
) -> WaterlineResult:
    """Estimate waterline row and bottom-to-top level percentage.

    Processing failures return structured ``error`` fields and never a silent
    normal level. Low-contrast / missing edges become ``waterline_not_found``.
    """
    empty_box = (0, 0, 0, 0)
    try:
        strip, box = extract_strip(frame, roi_box)
        candidates, scores = column_gradients_and_contrast(
            strip,
            contrast_window=contrast_window,
            min_contrast=min_contrast,
        )
        local_y = select_waterline_row(
            strip,
            candidates,
            scores,
            contrast_window=contrast_window,
            min_contrast=min_contrast,
            edge_margin=edge_margin,
            min_col_frac=min_col_frac,
        )
        confidence = waterline_confidence(candidates, scores, local_y, strip.shape[0])
        valid_columns = int(np.count_nonzero(np.isfinite(candidates) & (scores > 0)))
        if local_y is None:
            return WaterlineResult(
                None, None, None, confidence, box, valid_columns, strip.shape[1],
                "waterline_not_found",
            )
        global_y = float(box[1]) + local_y
        level_pct = 100.0 * (1.0 - local_y / max(1, strip.shape[0] - 1))
        return WaterlineResult(
            round(global_y, 3),
            round(local_y, 3),
            round(float(np.clip(level_pct, 0.0, 100.0)), 3),
            confidence,
            box,
            valid_columns,
            strip.shape[1],
        )
    except Exception as exc:  # noqa: BLE001 — surface as structured error
        return WaterlineResult(
            None, None, None, 0.0, empty_box, 0, 0, str(exc),
        )
