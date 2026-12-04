"""Camera-drift check: ORB features vs a calibration reference image."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np


@dataclass
class DriftResult:
    status: str
    confidence: float
    median_match_distance: Optional[float]
    match_count: int
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _to_gray(image: np.ndarray) -> np.ndarray:
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        raise ValueError("image must be a non-empty gray or BGR array")
    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] in (3, 4):
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    raise ValueError("image must be gray or BGR")


def _orb_match_displacements(
    reference_gray: np.ndarray,
    frame_gray: np.ndarray,
    *,
    n_features: int = 800,
    ratio: float = 0.75,
) -> Tuple[np.ndarray, int]:
    """Return per-match Euclidean displacements (px) and good-match count."""
    orb = cv2.ORB_create(nfeatures=int(n_features))
    kp_ref, des_ref = orb.detectAndCompute(reference_gray, None)
    kp_frame, des_frame = orb.detectAndCompute(frame_gray, None)
    if des_ref is None or des_frame is None or len(kp_ref) == 0 or len(kp_frame) == 0:
        return np.asarray([], dtype=np.float32), 0

    matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)
    raw = matcher.knnMatch(des_ref, des_frame, k=2)
    displacements = []
    for pair in raw:
        if len(pair) < 2:
            continue
        best, second = pair
        if best.distance > ratio * second.distance:
            continue
        pt_ref = np.asarray(kp_ref[best.queryIdx].pt, dtype=np.float32)
        pt_frame = np.asarray(kp_frame[best.trainIdx].pt, dtype=np.float32)
        displacements.append(float(np.linalg.norm(pt_frame - pt_ref)))
    values = np.asarray(displacements, dtype=np.float32)
    return values, int(values.size)


def drift_confidence(
    median_distance: Optional[float],
    match_count: int,
    *,
    max_drift_px: float,
    orb_min_matches: int,
) -> float:
    """Higher when many matches sit well below the drift tolerance."""
    if median_distance is None or match_count <= 0 or max_drift_px <= 0:
        return 0.0
    coverage = float(np.clip(match_count / max(1, orb_min_matches), 0.0, 1.0))
    headroom = float(np.clip(1.0 - median_distance / max_drift_px, 0.0, 1.0))
    return round(coverage * headroom, 4)


def estimate_camera_drift(
    frame: np.ndarray,
    reference: np.ndarray,
    *,
    max_drift_px: float = 8.0,
    orb_min_matches: int = 20,
    orb_min_inlier_ratio: float = 0.40,
    n_features: int = 800,
) -> DriftResult:
    """Compare ORB keypoints to a calibration reference.

    Median matched-keypoint displacement above ``max_drift_px`` (from
    ``health.max_drift_px``) yields ``calibration_lost``. Insufficient matches
    also yield ``calibration_lost``. Processing failures keep a structured
    ``error`` and never report a healthy status.
    """
    try:
        ref_gray = _to_gray(reference)
        frame_gray = _to_gray(frame)
        if ref_gray.shape != frame_gray.shape:
            return DriftResult(
                "calibration_lost",
                0.0,
                None,
                0,
                f"frame/reference shape mismatch: {frame_gray.shape} vs {ref_gray.shape}",
            )

        displacements, match_count = _orb_match_displacements(
            ref_gray, frame_gray, n_features=n_features,
        )
        if match_count < int(orb_min_matches):
            return DriftResult(
                "calibration_lost",
                0.0,
                None if match_count == 0 else float(np.median(displacements)),
                match_count,
                "insufficient_orb_matches",
            )

        # Keep strongest spatial agreement; ratio already applied in matcher.
        median_distance = float(np.median(displacements))
        if orb_min_inlier_ratio > 0 and match_count > 0:
            inliers = displacements[displacements <= float(max_drift_px)]
            inlier_ratio = float(inliers.size) / float(match_count)
            if inlier_ratio < float(orb_min_inlier_ratio):
                return DriftResult(
                    "calibration_lost",
                    drift_confidence(
                        median_distance,
                        match_count,
                        max_drift_px=float(max_drift_px),
                        orb_min_matches=int(orb_min_matches),
                    ),
                    round(median_distance, 4),
                    match_count,
                    "low_inlier_ratio",
                )

        confidence = drift_confidence(
            median_distance,
            match_count,
            max_drift_px=float(max_drift_px),
            orb_min_matches=int(orb_min_matches),
        )
        if median_distance > float(max_drift_px):
            return DriftResult(
                "calibration_lost",
                confidence,
                round(median_distance, 4),
                match_count,
                "drift_exceeds_max_px",
            )
        return DriftResult("ok", confidence, round(median_distance, 4), match_count)
    except Exception as exc:  # noqa: BLE001 — surface as structured error
        return DriftResult("calibration_lost", 0.0, None, 0, str(exc))
