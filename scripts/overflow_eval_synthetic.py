"""T-309s — Classical waterline MAE on synthetic levels ONLY.

NOT an official test (sidecars synthetic=true). Real-level MAE remains CHƯA ĐO.

Usage (worktree root, primary venv)::

    ..\\..\\Project-monitoring-model\\.venv\\Scripts\\python.exe \\
        scripts/overflow_eval_synthetic.py
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vision.overflow_calib_math import waterline_y_to_level  # noqa: E402
from src.vision.overflow_waterline import estimate_waterline  # noqa: E402

SYNTH_DIR = PROJECT_ROOT / "datasets" / "overflow" / "synthetic" / "levels"
LOG_PATH = PROJECT_ROOT / "docs" / "overflow" / "logs" / "T-309s.log"
IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".png", ".webp"}


def _read_bgr(path: Path) -> np.ndarray | None:
    encoded = np.fromfile(str(path), dtype=np.uint8)
    if encoded.size == 0:
        return None
    return cv2.imdecode(encoded, cv2.IMREAD_COLOR)


def _load_pairs(root: Path) -> list[tuple[Path, dict[str, Any]]]:
    pairs: list[tuple[Path, dict[str, Any]]] = []
    for img in sorted(root.iterdir()):
        if not img.is_file() or img.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        side = img.with_suffix(".json")
        if not side.is_file():
            continue
        meta = json.loads(side.read_text(encoding="utf-8"))
        if not meta.get("synthetic", False):
            continue
        pairs.append((img, meta))
    return pairs


def main() -> int:
    pairs = _load_pairs(SYNTH_DIR)
    if not pairs:
        print(f"ERROR: no synthetic image+sidecar pairs under {SYNTH_DIR}")
        return 1

    pixel_errs: list[float] = []
    level_errs: list[float] = []
    latencies_ms: list[float] = []
    ok = 0
    miss = 0
    bad_side = 0
    rows: list[str] = []

    for img_path, meta in pairs:
        gt_y = meta.get("waterline_y")
        gt_pct = meta.get("level_pct")
        roi = meta.get("strip_roi")
        height = int(meta.get("height") or 0)
        if gt_y is None or gt_pct is None or not roi or height < 2:
            bad_side += 1
            rows.append(f"BAD_SIDECAR {img_path.name}")
            continue

        frame = _read_bgr(img_path)
        if frame is None:
            miss += 1
            rows.append(f"UNREADABLE {img_path.name}")
            continue

        started = time.perf_counter()
        result = estimate_waterline(frame, roi_box=tuple(int(v) for v in roi))
        latency_ms = (time.perf_counter() - started) * 1000.0
        latencies_ms.append(latency_ms)

        if result.waterline_y is None or result.error:
            miss += 1
            rows.append(
                f"MISS {img_path.name}: error={result.error} latency_ms={latency_ms:.3f}"
            )
            continue

        # GT level_pct uses full-frame formula; map pred y the same way via calib math.
        mapped = waterline_y_to_level(
            float(result.waterline_y),
            low_y=float(height - 1),
            overflow_y=0.0,
        )
        if mapped.level_pct is None or mapped.error:
            miss += 1
            rows.append(
                f"MAP_FAIL {img_path.name}: error={mapped.error} y={result.waterline_y}"
            )
            continue

        dy = abs(float(result.waterline_y) - float(gt_y))
        dp = abs(float(mapped.level_pct) - float(gt_pct))
        pixel_errs.append(dy)
        level_errs.append(dp)
        ok += 1
        rows.append(
            f"OK {img_path.name}: pred_y={result.waterline_y:.3f} gt_y={gt_y} "
            f"dy={dy:.3f} pred_pct={mapped.level_pct:.3f} gt_pct={gt_pct} "
            f"dp={dp:.3f} conf={result.confidence:.4f} ms={latency_ms:.3f}"
        )

    n = len(pairs)
    mae_px = float(np.mean(pixel_errs)) if pixel_errs else float("nan")
    mae_pct = float(np.mean(level_errs)) if level_errs else float("nan")
    mean_lat = float(np.mean(latencies_ms)) if latencies_ms else float("nan")
    med_px = float(np.median(pixel_errs)) if pixel_errs else float("nan")
    med_pct = float(np.median(level_errs)) if level_errs else float("nan")
    p95_px = float(np.percentile(pixel_errs, 95)) if pixel_errs else float("nan")
    p95_pct = float(np.percentile(level_errs, 95)) if level_errs else float("nan")

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M UTC+7")
    lines = [
        "T-309s Classical waterline MAE — SYNTHETIC ONLY",
        f"Timestamp: {stamp}",
        "Status: DONE",
        f"Canonical root: {PROJECT_ROOT}",
        "Python: Project-monitoring-model/.venv/Scripts/python.exe",
        "Script: scripts/overflow_eval_synthetic.py",
        "Dataset: datasets/overflow/synthetic/levels/",
        "Label: NOT official test (synthetic=true; official_test_set=false)",
        "Real-level MAE: CHƯA ĐO",
        "",
        "Method:",
        "- estimate_waterline(frame, roi_box=strip_roi from sidecar)",
        "- level math: waterline_y_to_level(pred_y, low_y=H-1, overflow_y=0)",
        "  (matches generator GT level_pct = 100*(1 - y/(H-1)))",
        "",
        "Counts:",
        f"  pairs: {n}",
        f"  scored_ok: {ok}",
        f"  miss_or_fail: {miss}",
        f"  bad_sidecar: {bad_side}",
        "",
        "Metrics (REAL numbers; synthetic set only):",
        f"  MAE_pixel (waterline_y): {mae_px:.4f}",
        f"  MAE_% (level_pct): {mae_pct:.4f}",
        f"  median_pixel: {med_px:.4f}",
        f"  median_%: {med_pct:.4f}",
        f"  p95_pixel: {p95_px:.4f}",
        f"  p95_%: {p95_pct:.4f}",
        f"  mean_latency_ms: {mean_lat:.3f}",
        "",
        "Honesty:",
        "- This is NOT official MAE / sensitivity acceptance.",
        "- Real MAE still CHƯA ĐO (no real GT waterline labels).",
        "",
        "Per-image:",
        *rows,
        "",
    ]
    text = "\n".join(lines) + "\n"
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOG_PATH.write_text(text, encoding="utf-8")

    print(f"pairs={n} scored_ok={ok} miss={miss} bad_sidecar={bad_side}")
    print(f"MAE_pixel={mae_px:.4f} MAE_%={mae_pct:.4f} mean_latency_ms={mean_lat:.3f}")
    print("official_test=false synthetic=true real_MAE=CHƯA ĐO")
    print(f"log={LOG_PATH.relative_to(PROJECT_ROOT)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
