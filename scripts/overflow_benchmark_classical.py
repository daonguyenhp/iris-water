"""Run the classical overflow waterline estimator on local images."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import cv2
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vision.overflow_waterline import estimate_waterline  # noqa: E402

IMAGE_SUFFIXES = {".bmp", ".jpeg", ".jpg", ".pgm", ".png", ".webp"}
SEARCH_ROOTS = (
    PROJECT_ROOT / "datasets" / "overflow" / "raw" / "local_frames",
    PROJECT_ROOT / "tests" / "assets" / "overflow",
)


def _read_image(path: Path) -> np.ndarray | None:
    encoded = np.fromfile(str(path), dtype=np.uint8)
    return cv2.imdecode(encoded, cv2.IMREAD_COLOR) if encoded.size else None


def _write_image(path: Path, image: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, encoded = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError(f"cannot encode synthetic fixture {path}")
    encoded.tofile(str(path))


def _write_sidecar(path: Path, *, waterline_y: int, height: int) -> None:
    sidecar = {
        "synthetic": True,
        "waterline_y": waterline_y,
        "height": height,
        "note": "deterministic wet/dry strip for classical CV unit/benchmark use",
    }
    path.write_text(json.dumps(sidecar, indent=2) + "\n", encoding="utf-8")


def create_synthetic_fixtures() -> list[Path]:
    """Create deterministic synthetic wet/dry strips under tests/assets/overflow/."""
    output_dir = PROJECT_ROOT / "tests" / "assets" / "overflow"
    paths: list[Path] = []
    height, width = 48, 32
    for expected_y in (10, 24, 37):
        image = np.full((height, width, 3), 205, dtype=np.uint8)
        image[expected_y:, :] = (55, 75, 90)
        path = output_dir / f"synthetic_y_{expected_y}_h_{height}.png"
        _write_image(path, image)
        _write_sidecar(path.with_suffix(".json"), waterline_y=expected_y, height=height)
        paths.append(path)
    return paths


def _find_images() -> list[Path]:
    paths = sorted({
        path
        for root in SEARCH_ROOTS
        if root.exists()
        for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    })
    if paths:
        return paths
    return create_synthetic_fixtures()


def main() -> int:
    # Always ensure fixtures exist for offline regression.
    create_synthetic_fixtures()
    images = _find_images()
    latencies_ms: list[float] = []
    level_errors: list[float] = []
    processed = 0
    failed = 0

    for path in images:
        frame = _read_image(path)
        if frame is None:
            print(f"SKIP unreadable: {path.relative_to(PROJECT_ROOT)}")
            continue
        started = time.perf_counter()
        result = estimate_waterline(frame)
        latency_ms = (time.perf_counter() - started) * 1000.0
        latencies_ms.append(latency_ms)
        processed += 1
        if result.error and result.error != "waterline_not_found":
            failed += 1
        match = re.search(r"synthetic_y_(\d+)_h_(\d+)", path.stem)
        if match and result.level_pct is not None:
            expected_y, height = (int(value) for value in match.groups())
            expected_level = 100.0 * (1.0 - expected_y / (height - 1))
            level_errors.append(abs(result.level_pct - expected_level))
        print(
            f"{path.relative_to(PROJECT_ROOT)}: y={result.waterline_y_strip} "
            f"level_pct={result.level_pct} confidence={result.confidence:.4f} "
            f"latency_ms={latency_ms:.3f} error={result.error}"
        )

    mean_latency = float(np.mean(latencies_ms)) if latencies_ms else float("nan")
    print(f"processed={processed} failed={failed} mean_latency_ms={mean_latency:.3f}")
    if level_errors:
        print(f"synthetic_level_mae_pct={float(np.mean(level_errors)):.3f}")
    print("level_mae_pct=CHƯA ĐO (không có ground-truth mức nước thật)")
    return 0 if processed else 1


if __name__ == "__main__":
    raise SystemExit(main())
