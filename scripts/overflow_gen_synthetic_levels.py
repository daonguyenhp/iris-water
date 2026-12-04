"""T-207 — Generate synthetic waterline levels from real basin/WWTP frames.

Paint/warp the water region to known waterline heights. Every output image has a
sidecar JSON with ``synthetic=true``. Output is for training/smoke only —
NOT an official test set.

Usage (from worktree root, primary venv)::

    Project-monitoring-model/.venv/Scripts/python.exe \\
        scripts/overflow_gen_synthetic_levels.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Iterable, Sequence

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = PROJECT_ROOT / "datasets" / "overflow" / "synthetic" / "levels"
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".webp"}

# Prefer local basin frames, then open WWTP stills already under raw/.
SOURCE_GLOBS: Sequence[tuple[Path, str]] = (
    (PROJECT_ROOT / "datasets" / "overflow" / "raw" / "local_frames", "local_frames"),
    (PROJECT_ROOT / "datasets" / "overflow" / "raw" / "wwtp_open", "wwtp_open"),
    (PROJECT_ROOT / "datasets" / "overflow" / "raw" / "berlin_ruhleben_aeration", "wwtp_open"),
    (PROJECT_ROOT / "datasets" / "overflow" / "raw" / "dresden_kaditz_aeration", "wwtp_open"),
    (PROJECT_ROOT / "datasets" / "overflow" / "raw" / "surface_aerator", "wwtp_open"),
)

# Waterline as fraction of strip height (top→bottom). Known GT heights.
LEVEL_FRACTIONS: Sequence[float] = (0.20, 0.32, 0.44, 0.56, 0.68, 0.80)
# Strip ROI as fractions of full image (x1,y1,x2,y2). Tuned for oblique basin view.
STRIP_FRAC = (0.28, 0.22, 0.62, 0.88)
CAP_DEFAULT = 54  # within 30–60


def _read_bgr(path: Path) -> np.ndarray | None:
    encoded = np.fromfile(str(path), dtype=np.uint8)
    if encoded.size == 0:
        return None
    return cv2.imdecode(encoded, cv2.IMREAD_COLOR)


def _write_jpeg(path: Path, image: np.ndarray, quality: int = 92) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), quality])
    if not ok:
        raise RuntimeError(f"cannot encode {path}")
    encoded.tofile(str(path))


def _discover_sources() -> list[tuple[Path, str]]:
    found: list[tuple[Path, str]] = []
    seen: set[Path] = set()
    for root, tag in SOURCE_GLOBS:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
                continue
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            found.append((path, tag))
    return found


def _strip_box(h: int, w: int) -> tuple[int, int, int, int]:
    fx1, fy1, fx2, fy2 = STRIP_FRAC
    x1 = max(0, min(w - 3, int(round(fx1 * w))))
    y1 = max(0, min(h - 5, int(round(fy1 * h))))
    x2 = max(x1 + 3, min(w, int(round(fx2 * w))))
    y2 = max(y1 + 5, min(h, int(round(fy2 * h))))
    return x1, y1, x2, y2


def _sample_band(strip: np.ndarray, *, from_top: bool, frac: float = 0.18) -> np.ndarray:
    sh = strip.shape[0]
    band_h = max(2, int(round(sh * frac)))
    if from_top:
        return strip[:band_h].copy()
    return strip[-band_h:].copy()


def _tile_rows(band: np.ndarray, target_h: int, target_w: int) -> np.ndarray:
    """Vertically tile/warp a texture band to fill (target_h, target_w)."""
    if target_h <= 0 or target_w <= 0:
        raise ValueError("target size must be positive")
    bh, bw = band.shape[:2]
    if bw != target_w:
        band = cv2.resize(band, (target_w, bh), interpolation=cv2.INTER_LINEAR)
        bh = band.shape[0]
    if bh == 1:
        return np.repeat(band, target_h, axis=0)
    # Warp: map target rows onto band rows with slight stretch.
    ys = np.linspace(0, bh - 1, target_h).astype(np.float32)
    out = np.empty((target_h, target_w, band.shape[2]), dtype=np.uint8)
    for i, y in enumerate(ys):
        y0 = int(np.floor(y))
        y1 = min(bh - 1, y0 + 1)
        a = float(y - y0)
        out[i] = np.clip((1.0 - a) * band[y0].astype(np.float32) + a * band[y1].astype(np.float32), 0, 255).astype(
            np.uint8
        )
    return out


def paint_waterline(
    frame: np.ndarray,
    waterline_y_abs: int,
    *,
    roi: tuple[int, int, int, int] | None = None,
    rng: np.random.Generator | None = None,
) -> np.ndarray:
    """Paint dry above and water below ``waterline_y_abs`` inside the strip ROI."""
    if frame is None or frame.ndim != 3 or frame.size == 0:
        raise ValueError("frame must be a non-empty BGR image")
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = roi if roi is not None else _strip_box(h, w)
    out = frame.copy()
    strip = out[y1:y2, x1:x2]
    sh, sw = strip.shape[:2]
    if sh < 8 or sw < 4:
        raise ValueError(f"strip too small: {(x1, y1, x2, y2)}")

    dry_band = _sample_band(strip, from_top=True)
    wet_band = _sample_band(strip, from_top=False)
    # Bias wet toward darker murky water if sample is bright foam-heavy.
    wet_mean = float(np.mean(wet_band))
    if wet_mean > 140:
        wet_band = np.clip(wet_band.astype(np.int16) - 40, 0, 255).astype(np.uint8)
        wet_band[..., 0] = np.clip(wet_band[..., 0].astype(np.int16) + 8, 0, 255).astype(np.uint8)

    local_y = int(np.clip(waterline_y_abs - y1, 1, sh - 2))
    dry_h = local_y
    wet_h = sh - local_y
    dry_fill = _tile_rows(dry_band, dry_h, sw)
    wet_fill = _tile_rows(wet_band, wet_h, sw)

    if rng is not None:
        wet_noise = rng.normal(0, 2.5, wet_fill.shape).astype(np.float32)
        wet_fill = np.clip(wet_fill.astype(np.float32) + wet_noise, 0, 255).astype(np.uint8)

    painted = strip.copy()
    painted[:local_y] = dry_fill
    painted[local_y:] = wet_fill
    # Soft 2-row blend at the known waterline.
    alpha = 0.45
    painted[local_y - 1] = (
        (1.0 - alpha) * painted[local_y - 1].astype(np.float32) + alpha * wet_fill[0].astype(np.float32)
    ).astype(np.uint8)
    painted[local_y] = (
        alpha * dry_fill[-1].astype(np.float32) + (1.0 - alpha) * painted[local_y].astype(np.float32)
    ).astype(np.uint8)

    out[y1:y2, x1:x2] = painted
    return out


def _level_pct(waterline_y: int, height: int) -> float:
    if height <= 1:
        return 0.0
    return float(100.0 * (1.0 - waterline_y / (height - 1)))


def generate(
    *,
    out_dir: Path,
    cap: int,
    fractions: Sequence[float],
    seed: int = 207,
) -> dict:
    sources = _discover_sources()
    if not sources:
        raise SystemExit("no source images under datasets/overflow/raw/{local_frames,wwtp_*}")

    out_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    written: list[dict] = []
    skipped = 0

    # Round-robin sources × fractions until cap.
    pairs: list[tuple[Path, str, float]] = []
    for path, tag in sources:
        for frac in fractions:
            pairs.append((path, tag, float(frac)))
    pairs = pairs[: max(1, min(cap, len(pairs)))]

    for path, tag, frac in pairs:
        frame = _read_bgr(path)
        if frame is None:
            skipped += 1
            continue
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = _strip_box(h, w)
        strip_h = y2 - y1
        local_y = int(round(frac * (strip_h - 1)))
        local_y = int(np.clip(local_y, 2, strip_h - 3))
        waterline_y = y1 + local_y
        try:
            synth = paint_waterline(frame, waterline_y, roi=(x1, y1, x2, y2), rng=rng)
        except ValueError:
            skipped += 1
            continue

        stem = f"{path.stem}_lvl{int(round(frac * 100)):02d}_y{waterline_y}"
        img_path = out_dir / f"{stem}.jpg"
        meta_path = out_dir / f"{stem}.json"
        _write_jpeg(img_path, synth)
        sidecar = {
            "synthetic": True,
            "task": "T-207",
            "official_test_set": False,
            "source": str(path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
            "source_tag": tag,
            "waterline_y": int(waterline_y),
            "level_frac_in_strip": float(frac),
            "level_pct": round(_level_pct(waterline_y, h), 3),
            "height": int(h),
            "width": int(w),
            "strip_roi": [int(x1), int(y1), int(x2), int(y2)],
            "note": "synthetic painted/warped waterline; NOT for official test set",
        }
        meta_path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")
        written.append(
            {
                "image": img_path.name,
                "sidecar": meta_path.name,
                "source": sidecar["source"],
                "waterline_y": waterline_y,
                "level_pct": sidecar["level_pct"],
                "synthetic": True,
            }
        )

    manifest = {
        "task": "T-207",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "output_dir": str(out_dir.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "cap": cap,
        "source_count": len(sources),
        "written": len(written),
        "skipped": skipped,
        "official_test_set": False,
        "items": written,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="T-207 synthetic waterline level generator")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--cap", type=int, default=CAP_DEFAULT, help="max images (target 30–60)")
    parser.add_argument("--seed", type=int, default=207)
    args = parser.parse_args(list(argv) if argv is not None else None)
    cap = int(np.clip(args.cap, 30, 60)) if args.cap else CAP_DEFAULT
    if args.cap < 30 or args.cap > 60:
        print(f"cap clamped to {cap} (allowed 30–60)", file=sys.stderr)

    manifest = generate(out_dir=args.out, cap=cap, fractions=LEVEL_FRACTIONS, seed=args.seed)
    print(
        f"T-207 written={manifest['written']} skipped={manifest['skipped']} "
        f"sources={manifest['source_count']} out={manifest['output_dir']}"
    )
    return 0 if manifest["written"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
