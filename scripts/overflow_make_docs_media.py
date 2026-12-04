"""Generate T-601/T-602/T-604 media under docs/overflow/media/.

Uses draw_overflow_overlay on local_frames (fallback: synthetic).
No fake metrics — latency chart only from T-301 log (~18.5 ms).
"""

from __future__ import annotations

import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.vision.overflow_overlay import draw_overflow_overlay  # noqa: E402

MEDIA = ROOT / "docs" / "overflow" / "media"
FRAMES_DIR = ROOT / "datasets" / "overflow" / "raw" / "local_frames"
FPS = 10
DURATION_S = 15
W, H = 960, 540


def _calib(width: int, height: int) -> dict:
    return {
        "schema_version": "1.0",
        "camera_id": "wwtp-demo-01",
        "image_size": {"width": width, "height": height},
        "overflow_line": [[0.08, 0.28], [0.92, 0.28]],
        "warn_line": [[0.08, 0.40], [0.92, 0.40]],
        "low_line": [[0.08, 0.78], [0.92, 0.78]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [
                    [0.10, 0.22],
                    [0.18, 0.22],
                    [0.18, 0.88],
                    [0.10, 0.88],
                ],
                "top_pct": 100.0,
                "bottom_pct": 0.0,
            }
        ],
    }


def _load_base_frame() -> tuple[np.ndarray, str]:
    paths = sorted(FRAMES_DIR.glob("*.jpg")) + sorted(FRAMES_DIR.glob("*.png"))
    if paths:
        img = cv2.imdecode(np.fromfile(str(paths[0]), dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is not None and img.size:
            return img, f"local_frames/{paths[0].name}"
    # Synthetic basin fallback
    frame = np.full((720, 1280, 3), (55, 70, 48), dtype=np.uint8)
    frame[280:, :] = (95, 55, 35)
    cv2.rectangle(frame, (80, 160), (200, 640), (120, 130, 90), 2)
    return frame, "synthetic"


def _imwrite_unicode(path: Path, bgr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        raise RuntimeError(f"encode failed: {path}")
    path.write_bytes(buf.tobytes())


def _apply_unknown_vignette(bgr: np.ndarray, strength: float = 0.55) -> np.ndarray:
    """Dark edge vignette to mark unknown (demo-only visual cue)."""
    h, w = bgr.shape[:2]
    yy, xx = np.ogrid[:h, :w]
    cy, cx = (h - 1) / 2.0, (w - 1) / 2.0
    r = np.sqrt(((yy - cy) / cy) ** 2 + ((xx - cx) / cx) ** 2)
    mask = np.clip(1.0 - strength * np.clip(r - 0.35, 0.0, 1.0) ** 1.4, 0.25, 1.0)
    out = bgr.astype(np.float32) * mask[..., None]
    # Cool gray wash toward edges
    gray = np.full_like(out, (140, 140, 140), dtype=np.float32)
    edge = np.clip((r - 0.5) / 0.5, 0.0, 1.0)[..., None]
    out = out * (1.0 - 0.35 * edge) + gray * (0.35 * edge)
    return np.clip(out, 0, 255).astype(np.uint8)


def _paint_rising_water(base: np.ndarray, level_pct: float) -> np.ndarray:
    """Tint lower portion as rising water for demo readability."""
    frame = base.copy()
    h, w = frame.shape[:2]
    # Map level_pct 0→bottom, 100→near overflow line (~0.28)
    y_bottom = int(0.88 * h)
    y_top = int(0.28 * h)
    water_y = int(y_bottom - (y_bottom - y_top) * (level_pct / 100.0))
    water_y = max(0, min(h - 1, water_y))
    band = frame[water_y:, :].astype(np.float32)
    tint = np.array([110.0, 70.0, 40.0], dtype=np.float32)
    frame[water_y:] = np.clip(band * 0.55 + tint * 0.45, 0, 255).astype(np.uint8)
    # soft horizon
    if water_y > 2:
        frame[water_y - 2 : water_y + 2] = (
            frame[water_y - 2 : water_y + 2].astype(np.float32) * 0.4
            + np.array([200, 180, 90], dtype=np.float32) * 0.6
        ).astype(np.uint8)
    return frame


def _status_for_level(level_pct: float, *, force_unknown: bool) -> tuple[str, float | None]:
    if force_unknown:
        return "unknown", None
    if level_pct >= 90.0:
        return "alarm_overflow", level_pct
    if level_pct >= 75.0:
        return "warn", level_pct
    if level_pct <= 10.0:
        return "alarm_low", level_pct
    return "normal", level_pct


def make_before_after(base: np.ndarray, source: str) -> None:
    h0, w0 = base.shape[:2]
    before = cv2.resize(base, (W, H), interpolation=cv2.INTER_AREA)
    calib = _calib(W, H)
    # Mid-rise warn frame for "after"
    painted = _paint_rising_water(before, 82.0)
    waterline_y = H * (0.88 - (0.88 - 0.28) * 0.82)
    after = draw_overflow_overlay(
        painted,
        calib,
        level_pct=82.0,
        status="warn",
        waterline_y=waterline_y,
        confidence=0.88,
        rate=4.2,
    )
    _imwrite_unicode(MEDIA / "before.jpg", before)
    _imwrite_unicode(MEDIA / "after.jpg", after)
    # Extra pair: normal vs alarm for docs
    n_paint = _paint_rising_water(before, 55.0)
    a_paint = _paint_rising_water(before, 94.0)
    normal = draw_overflow_overlay(
        n_paint,
        calib,
        level_pct=55.0,
        status="normal",
        waterline_y=H * (0.88 - (0.88 - 0.28) * 0.55),
        confidence=0.9,
        rate=0.5,
    )
    alarm = draw_overflow_overlay(
        a_paint,
        calib,
        level_pct=94.0,
        status="alarm_overflow",
        waterline_y=H * (0.88 - (0.88 - 0.28) * 0.94),
        confidence=0.86,
        rate=6.0,
    )
    unk_base = _paint_rising_water(before, 70.0)
    unknown = draw_overflow_overlay(
        unk_base,
        calib,
        level_pct=None,
        status="unknown",
        waterline_y=None,
        confidence=0.2,
        rate=None,
    )
    unknown = _apply_unknown_vignette(unknown)
    _imwrite_unicode(MEDIA / "overlay_normal.jpg", normal)
    _imwrite_unicode(MEDIA / "overlay_alarm.jpg", alarm)
    _imwrite_unicode(MEDIA / "overlay_unknown.jpg", unknown)
    (MEDIA / "SOURCE.txt").write_text(
        f"base_frame={source}\nresize={W}x{H}\noverlay=src.vision.overflow_overlay.draw_overflow_overlay\n",
        encoding="utf-8",
    )
    print(f"T-601: before/after from {source} ({w0}x{h0} → {W}x{H})")


def make_demo(base: np.ndarray) -> Path:
    out = MEDIA / "demo.mp4"
    before = cv2.resize(base, (W, H), interpolation=cv2.INTER_AREA)
    calib = _calib(W, H)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out), fourcc, FPS, (W, H))
    if not writer.isOpened():
        # fallback path for some Windows builds
        out = MEDIA / "demo.avi"
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        writer = cv2.VideoWriter(str(out), fourcc, FPS, (W, H))
    if not writer.isOpened():
        raise RuntimeError("VideoWriter failed to open")

    n = FPS * DURATION_S
    for i in range(n):
        t = i / max(1, n - 1)
        # Rising 35% → 96% over first 12s, then unknown vignette last ~3s
        if t < 0.80:
            level = 35.0 + (96.0 - 35.0) * (t / 0.80)
            force_unknown = False
        else:
            level = 96.0
            force_unknown = True
        status, level_out = _status_for_level(level, force_unknown=force_unknown)
        painted = _paint_rising_water(before, level)
        waterline_y = None if force_unknown else H * (0.88 - (0.88 - 0.28) * (level / 100.0))
        conf = None if force_unknown else 0.85
        rate = None if force_unknown else 5.5
        frame = draw_overflow_overlay(
            painted,
            calib,
            level_pct=level_out,
            status=status,
            waterline_y=waterline_y,
            confidence=conf,
            rate=rate,
        )
        if force_unknown:
            frame = _apply_unknown_vignette(frame, strength=0.65)
        # Caption strip
        cv2.putText(
            frame,
            f"demo t={i / FPS:04.1f}s  status={status}",
            (16, H - 16),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (230, 230, 235),
            1,
            cv2.LINE_AA,
        )
        writer.write(frame)
    writer.release()
    print(f"T-602: {out.name} {DURATION_S}s @ {FPS} fps")
    return out


def make_metrics_svg() -> None:
    """Placeholder chart: only real T-301 latency; MAE/false-alarm = CHƯA ĐO."""
    svg = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="640" height="280" viewBox="0 0 640 280">
  <rect width="640" height="280" fill="#f7f5f1"/>
  <text x="24" y="32" font-family="Georgia, serif" font-size="18" fill="#1a1a1a">Overflow metrics (measured only)</text>
  <text x="24" y="54" font-family="Segoe UI, sans-serif" font-size="12" fill="#555">Source: docs/overflow/logs/T-301.log — mean_latency_ms=18.485</text>
  <!-- latency bar -->
  <text x="24" y="100" font-family="Segoe UI, sans-serif" font-size="13" fill="#222">Classical mean latency (T-301)</text>
  <rect x="24" y="110" width="480" height="28" fill="#ddd8cf"/>
  <rect x="24" y="110" width="177" height="28" fill="#2f6f5e"/>
  <text x="210" y="129" font-family="Segoe UI, sans-serif" font-size="13" fill="#fff">≈18.5 ms / frame</text>
  <text x="510" y="129" font-family="Segoe UI, sans-serif" font-size="11" fill="#666">scale 50 ms</text>
  <!-- unmeasured -->
  <text x="24" y="180" font-family="Segoe UI, sans-serif" font-size="13" fill="#222">Real-level MAE %</text>
  <rect x="24" y="190" width="480" height="28" fill="#eee" stroke="#999" stroke-dasharray="4 3"/>
  <text x="40" y="209" font-family="Segoe UI, sans-serif" font-size="13" fill="#888">CHƯA ĐO — no ground-truth on local_frames</text>
  <text x="24" y="250" font-family="Segoe UI, sans-serif" font-size="13" fill="#222">False overflow alarm / hour</text>
  <rect x="24" y="258" width="480" height="8" fill="#eee" stroke="#999" stroke-dasharray="4 3"/>
  <text x="520" y="266" font-family="Segoe UI, sans-serif" font-size="12" fill="#888">CHƯA ĐO</text>
</svg>
"""
    (MEDIA / "metrics_latency.svg").write_text(svg, encoding="utf-8")
    print("T-604: metrics_latency.svg (real latency only)")


def main() -> int:
    MEDIA.mkdir(parents=True, exist_ok=True)
    base, source = _load_base_frame()
    make_before_after(base, source)
    make_demo(base)
    make_metrics_svg()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
