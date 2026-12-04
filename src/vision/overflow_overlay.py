"""Pure overlay drawer for overflow / water-level monitoring.

Draws threshold lines, measurement strips, a level % bar, and a status
label onto a *copy* of the input frame. The input array is never mutated.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence, Tuple

import cv2
import numpy as np

# BGR palette (aligned with debris overlay accents)
_COLOR_OVERFLOW = (54, 66, 235)  # red
_COLOR_WARN = (0, 180, 255)  # amber
_COLOR_LOW = (220, 160, 40)  # cyan-ish
_COLOR_STRIP = (185, 195, 65)  # teal
_COLOR_NORMAL = (83, 180, 72)  # green
_COLOR_UNKNOWN = (160, 160, 160)
_COLOR_CALIB_LOST = (90, 90, 200)
_COLOR_HUD_BG = (18, 22, 28)
_COLOR_HUD_TEXT = (242, 245, 248)
_COLOR_BAR_BG = (40, 44, 50)
_COLOR_BAR_FILL = (200, 170, 60)
_COLOR_WATERLINE = (255, 220, 120)

_STATUS_COLORS: dict[str, Tuple[int, int, int]] = {
    "normal": _COLOR_NORMAL,
    "warn": _COLOR_WARN,
    "alarm_overflow": _COLOR_OVERFLOW,
    "alarm_low": _COLOR_LOW,
    "unknown": _COLOR_UNKNOWN,
    "calibration_lost": _COLOR_CALIB_LOST,
}


def _ensure_bgr_copy(frame: np.ndarray) -> np.ndarray:
    """Return a mutable 3-channel uint8 BGR copy; never alias ``frame``."""
    if frame is None or getattr(frame, "size", 0) == 0:
        raise ValueError("Input frame is empty.")
    if frame.ndim == 2:
        return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
    if frame.ndim == 3 and frame.shape[2] == 4:
        return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
    if frame.ndim == 3 and frame.shape[2] == 3:
        return frame.copy()
    raise ValueError(f"Unsupported frame shape: {getattr(frame, 'shape', None)}")


def _scale_xy(
    x: float,
    y: float,
    *,
    width: int,
    height: int,
) -> Tuple[int, int]:
    if 0.0 <= x <= 1.0 and 0.0 <= y <= 1.0:
        return int(round(x * width)), int(round(y * height))
    return int(round(x)), int(round(y))


def _line_points_px(
    line: Sequence[Sequence[float]],
    width: int,
    height: int,
) -> Optional[Tuple[Tuple[int, int], Tuple[int, int]]]:
    if line is None or len(line) < 2:
        return None
    p0, p1 = line[0], line[1]
    if p0 is None or p1 is None or len(p0) < 2 or len(p1) < 2:
        return None
    a = _scale_xy(float(p0[0]), float(p0[1]), width=width, height=height)
    b = _scale_xy(float(p1[0]), float(p1[1]), width=width, height=height)
    return a, b


def _draw_dashed_polyline(
    img: np.ndarray,
    pts: Sequence[Tuple[int, int]],
    color: Tuple[int, int, int],
    *,
    thickness: int = 1,
    dash_len: int = 8,
    gap_len: int = 6,
    closed: bool = True,
) -> None:
    if len(pts) < 2:
        return
    n = len(pts)
    edges = n if closed else n - 1
    for i in range(edges):
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        dx = float(p2[0] - p1[0])
        dy = float(p2[1] - p1[1])
        dist = float(np.hypot(dx, dy))
        if dist < 1.0:
            continue
        ux, uy = dx / dist, dy / dist
        pos = 0.0
        step = float(dash_len + gap_len)
        while pos < dist:
            end = min(pos + dash_len, dist)
            s = (int(round(p1[0] + ux * pos)), int(round(p1[1] + uy * pos)))
            e = (int(round(p1[0] + ux * end)), int(round(p1[1] + uy * end)))
            cv2.line(img, s, e, color, thickness, cv2.LINE_AA)
            pos += step


def _blend_rect(
    img: np.ndarray,
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    color: Tuple[int, int, int],
    alpha: float,
) -> None:
    h, w = img.shape[:2]
    rx1, ry1 = max(0, x1), max(0, y1)
    rx2, ry2 = min(w, x2), min(h, y2)
    if rx2 <= rx1 or ry2 <= ry1:
        return
    region = img[ry1:ry2, rx1:rx2]
    fill = np.full_like(region, color, dtype=np.uint8)
    cv2.addWeighted(fill, alpha, region, 1.0 - alpha, 0.0, dst=region)


def _draw_threshold_lines(
    img: np.ndarray,
    calibration: Mapping[str, Any],
) -> None:
    h, w = img.shape[:2]
    specs = (
        ("overflow_line", _COLOR_OVERFLOW, "OVERFLOW"),
        ("warn_line", _COLOR_WARN, "WARN"),
        ("low_line", _COLOR_LOW, "LOW"),
    )
    for key, color, label in specs:
        pts = _line_points_px(calibration.get(key) or [], w, h)
        if pts is None:
            continue
        (x1, y1), (x2, y2) = pts
        cv2.line(img, (x1, y1), (x2, y2), color, 2, cv2.LINE_AA)
        tx = min(x1, x2) + 4
        ty = max(14, min(y1, y2) - 4)
        cv2.putText(
            img,
            label,
            (tx, ty),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            color,
            1,
            cv2.LINE_AA,
        )


def _draw_measurement_strips(
    img: np.ndarray,
    calibration: Mapping[str, Any],
) -> None:
    h, w = img.shape[:2]
    strips = calibration.get("measurement_strips") or []
    for strip in strips:
        if not isinstance(strip, Mapping):
            continue
        roi = strip.get("roi")
        if not roi or len(roi) < 3:
            continue
        pts: list[Tuple[int, int]] = []
        for point in roi:
            if point is None or len(point) < 2:
                continue
            pts.append(
                _scale_xy(float(point[0]), float(point[1]), width=w, height=h)
            )
        if len(pts) < 3:
            continue
        _draw_dashed_polyline(img, pts, _COLOR_STRIP, thickness=1, closed=True)
        sid = str(strip.get("id") or "strip")
        cx = int(round(sum(p[0] for p in pts) / len(pts)))
        cy = int(round(sum(p[1] for p in pts) / len(pts)))
        cv2.putText(
            img,
            sid,
            (max(2, cx - 20), max(14, cy)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.4,
            _COLOR_STRIP,
            1,
            cv2.LINE_AA,
        )


def _draw_waterline(img: np.ndarray, waterline_y: Optional[float]) -> None:
    if waterline_y is None or not np.isfinite(float(waterline_y)):
        return
    h, w = img.shape[:2]
    y = int(round(float(waterline_y)))
    y = max(0, min(h - 1, y))
    cv2.line(img, (0, y), (w - 1, y), _COLOR_WATERLINE, 1, cv2.LINE_AA)


def _draw_level_bar(
    img: np.ndarray,
    level_pct: Optional[float],
    calibration: Mapping[str, Any],
) -> None:
    """Right-edge vertical gauge: 0% at bottom, 100% at top."""
    h, w = img.shape[:2]
    margin = 8
    bar_w = max(10, min(18, w // 24))
    bar_h = max(40, int(h * 0.55))
    x2 = w - margin
    x1 = x2 - bar_w
    y1 = margin + 28
    y2 = min(h - margin, y1 + bar_h)
    if x2 <= x1 or y2 <= y1:
        return

    _blend_rect(img, x1, y1, x2, y2, _COLOR_BAR_BG, alpha=0.75)
    cv2.rectangle(img, (x1, y1), (x2, y2), _COLOR_HUD_TEXT, 1, cv2.LINE_AA)

    span = float(y2 - y1)
    if level_pct is not None and np.isfinite(float(level_pct)):
        pct = float(np.clip(float(level_pct), 0.0, 100.0))
        fill_h = int(round(span * (pct / 100.0)))
        fy1 = y2 - fill_h
        if fill_h > 0:
            _blend_rect(img, x1 + 1, fy1, x2 - 1, y2, _COLOR_BAR_FILL, alpha=0.85)
        label = f"{pct:.0f}%"
        cv2.putText(
            img,
            label,
            (max(2, x1 - 36), max(14, fy1 + 4)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.42,
            _COLOR_HUD_TEXT,
            1,
            cv2.LINE_AA,
        )

    # Tick marks from calibrated lines (mean y → relative position when possible)
    for key, color in (
        ("overflow_line", _COLOR_OVERFLOW),
        ("warn_line", _COLOR_WARN),
        ("low_line", _COLOR_LOW),
    ):
        pts = _line_points_px(calibration.get(key) or [], w, h)
        if pts is None:
            continue
        mean_y = 0.5 * (pts[0][1] + pts[1][1])
        # Map image y into bar: top of image ≈ high level visually near overflow.
        # Use absolute image y clamped into the bar for a geometric reference tick.
        ty = int(round(mean_y))
        ty = max(y1, min(y2, ty))
        cv2.line(img, (x1 - 4, ty), (x2 + 4, ty), color, 1, cv2.LINE_AA)


def _draw_status_label(
    img: np.ndarray,
    status: str,
    *,
    level_pct: Optional[float] = None,
    confidence: Optional[float] = None,
    rate: Optional[float] = None,
) -> None:
    h, w = img.shape[:2]
    status_key = (status or "unknown").strip().lower()
    accent = _STATUS_COLORS.get(status_key, _COLOR_UNKNOWN)

    parts = [f"LEVEL: {status_key.upper()}"]
    if level_pct is not None and np.isfinite(float(level_pct)):
        parts.append(f"{float(level_pct):.1f}%")
    if confidence is not None and np.isfinite(float(confidence)):
        parts.append(f"c={float(confidence):.2f}")
    if rate is not None and np.isfinite(float(rate)):
        parts.append(f"r={float(rate):+.1f}/m")
    hud_text = " | ".join(parts)

    font = cv2.FONT_HERSHEY_SIMPLEX
    margin_x, margin_y = 8, 8
    accent_w = 4
    pad_x, pad_y = 8, 5
    font_scale = 0.48
    thickness = 1
    (tw, th), baseline = cv2.getTextSize(hud_text, font, font_scale, thickness)
    max_bar_w = max(40, w - 2 * margin_x - 40)
    needed = accent_w + tw + 2 * pad_x
    if needed > max_bar_w and tw > 0:
        avail = max(20, max_bar_w - accent_w - 2 * pad_x)
        font_scale = max(0.32, font_scale * (avail / tw))
        (tw, th), baseline = cv2.getTextSize(hud_text, font, font_scale, thickness)

    bar_w = min(max_bar_w, accent_w + tw + 2 * pad_x)
    bar_h = min(h - margin_y, th + baseline + 2 * pad_y)
    x1, y1 = margin_x, margin_y
    x2, y2 = min(w, x1 + bar_w), min(h, y1 + bar_h)
    _blend_rect(img, x1, y1, x2, y2, _COLOR_HUD_BG, alpha=0.72)
    cv2.rectangle(img, (x1, y1), (min(x2, x1 + accent_w), y2), accent, cv2.FILLED)
    cv2.putText(
        img,
        hud_text,
        (x1 + accent_w + pad_x, min(h - 1, y1 + pad_y + th)),
        font,
        font_scale,
        _COLOR_HUD_TEXT,
        thickness,
        cv2.LINE_AA,
    )


def draw_overflow_overlay(
    frame: np.ndarray,
    calibration: Mapping[str, Any],
    *,
    level_pct: Optional[float] = None,
    status: str = "unknown",
    waterline_y: Optional[float] = None,
    confidence: Optional[float] = None,
    rate: Optional[float] = None,
) -> np.ndarray:
    """Draw overflow annotation layers onto a copy of ``frame``.

    Parameters
    ----------
    frame:
        BGR, BGRA, or grayscale image. Never mutated.
    calibration:
        SPEC calibration mapping with ``overflow_line`` / ``warn_line`` /
        ``low_line`` and optional ``measurement_strips``.
    level_pct, status, waterline_y, confidence, rate:
        Runtime result fields used for the gauge and HUD.

    Returns
    -------
    np.ndarray
        New BGR uint8 image with overlays.
    """
    canvas = _ensure_bgr_copy(frame)
    _draw_threshold_lines(canvas, calibration)
    _draw_measurement_strips(canvas, calibration)
    _draw_waterline(canvas, waterline_y)
    _draw_level_bar(canvas, level_pct, calibration)
    _draw_status_label(
        canvas,
        status,
        level_pct=level_pct,
        confidence=confidence,
        rate=rate,
    )
    return canvas


def encode_jpeg(frame: np.ndarray, quality: int = 85) -> bytes:
    """Encode an OpenCV BGR image array into JPEG bytes."""
    if frame is None or getattr(frame, "size", 0) == 0:
        raise ValueError("Cannot encode an empty frame to JPEG.")
    q = max(1, min(100, int(quality)))
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), q])
    if not ok:
        raise ValueError("Failed to encode frame as JPEG.")
    return buf.tobytes()
