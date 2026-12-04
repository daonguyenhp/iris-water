"""T-707 — Offline packaging check for overflow modules.

Imports all overflow_* (+ overflow_routes), runs a minimal waterline→level
analyze path offline, and verifies third-party deps already declared.

LevelEngineResult is a dataclass — use fields / ``to_dict()`` / ``asdict``,
never ``.get``.
"""

from __future__ import annotations

import importlib
import sys
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OVERFLOW_MODULES = [
    "src.vision.overflow_waterline",
    "src.vision.overflow_level",
    "src.vision.overflow_monitor",
    "src.vision.overflow_events",
    "src.vision.overflow_overlay",
    "src.vision.overflow_floor",
    "src.vision.overflow_calibration",
    "src.vision.overflow_rules",
    "src.vision.overflow_health",
    "src.vision.overflow_calib_math",
    "src.vision.overflow_temporal",
    "src.vision.overflow_drift",
    "src.api.overflow_routes",
]


def _result_view(result: Any) -> dict[str, Any]:
    """Normalize LevelEngineResult (or Mapping) without calling ``.get`` on dataclass."""
    if is_dataclass(result) and not isinstance(result, type):
        return asdict(result)
    if hasattr(result, "to_dict") and callable(result.to_dict):
        return dict(result.to_dict())
    if isinstance(result, dict):
        return result
    raise TypeError(f"unsupported result type: {type(result)!r}")


def check_imports() -> list[tuple[str, str | None]]:
    rows: list[tuple[str, str | None]] = []
    for name in OVERFLOW_MODULES:
        try:
            importlib.import_module(name)
            rows.append((name, None))
        except Exception as exc:  # noqa: BLE001
            rows.append((name, f"{type(exc).__name__}: {exc}"))
    return rows


def minimal_analyze() -> dict[str, Any]:
    import numpy as np
    import yaml

    from src.vision.overflow_level import OverflowLevelEngine
    from src.vision.overflow_waterline import estimate_waterline

    cfg = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
    h, w, y = 100, 40, 40
    img = np.full((h, w, 3), 210, dtype=np.uint8)
    img[y:, :] = (50, 70, 90)

    wl = estimate_waterline(img)
    # WaterlineResult is also a dataclass — field access, not .get
    print(
        f"WATERLINE y={wl.waterline_y_strip} err={wl.error} "
        f"conf={round(float(wl.confidence), 3)}"
    )

    calib = {
        "schema_version": "1.0",
        "camera_id": "t707",
        "image_size": {"width": w, "height": h},
        "overflow_line": [[0.0, 10.0 / h], [1.0, 10.0 / h]],
        "warn_line": [[0.0, 30.0 / h], [1.0, 30.0 / h]],
        "low_line": [[0.0, 90.0 / h], [1.0, 90.0 / h]],
        "measurement_strips": [
            {
                "id": "strip0",
                "roi": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]],
                "top_pct": 100.0,
                "bottom_pct": 0.0,
            }
        ],
        "reference": {"image_path": None},
    }
    eng = OverflowLevelEngine(cfg)
    raw = eng.update(img, calib, cfg, timestamp=0.0)
    view = _result_view(raw)
    # Prefer dataclass fields when available (canonical); fall back to asdict view.
    status = getattr(raw, "status", view["status"])
    level_pct = getattr(raw, "level_pct", view["level_pct"])
    error = getattr(raw, "error", view["error"])
    print(f"ANALYZE status={status} level_pct={level_pct} err={error}")
    if error:
        raise RuntimeError(f"analyze error: {error}")
    if status in ("unknown", "calibration_lost"):
        raise RuntimeError(f"analyze bad status: {status}")
    print("ANALYZE_OK")
    return view


def check_deps() -> list[str]:
    missing: list[str] = []
    for mod, pkg in (
        ("cv2", "opencv-contrib-python"),
        ("numpy", "numpy"),
        ("yaml", "pyyaml"),
        ("fastapi", "fastapi"),
        ("pydantic", "pydantic"),
    ):
        try:
            importlib.import_module(mod)
        except Exception:  # noqa: BLE001
            missing.append(pkg)
    return missing


def main() -> int:
    print("T-707 Offline Packaging Checker")
    print(f"ROOT={ROOT}")
    rows = check_imports()
    ok = 0
    fail = 0
    for name, err in rows:
        if err is None:
            print(f"OK {name}")
            ok += 1
        else:
            print(f"FAIL {name}: {err}")
            fail += 1
    print(f"IMPORT_SUMMARY ok={ok} fail={fail}")
    if fail:
        return 1

    missing = check_deps()
    if missing:
        print(f"MISSING_DEPS {missing}")
        return 1
    print("DEPS_OK NEW_DEPS=0")

    minimal_analyze()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
