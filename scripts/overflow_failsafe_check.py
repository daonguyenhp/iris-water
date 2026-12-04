"""T-706 — Prove L0 fail-safe: faults never report status=normal.

Cases:
  - camera hard shift → calibration_lost (overflow_drift + monitor.analyze_frame)
  - dark / blur / occluded strip → unknown (overflow_health + monitor when available)

Exit 0 only when every fault case matches the expected status and normal_count == 0.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

import cv2
import numpy as np
import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vision.overflow_drift import estimate_camera_drift  # noqa: E402
from src.vision.overflow_health import assess_frame_health  # noqa: E402

ASSETS = PROJECT_ROOT / "tests" / "assets" / "overflow"
CFG_PATH = PROJECT_ROOT / "configs" / "overflow.yaml"


@dataclass
class CaseResult:
    name: str
    layer: str
    expected: str
    got: str
    error: Optional[str]
    detail: dict[str, Any]
    allowed: Optional[tuple[str, ...]] = None

    @property
    def ok(self) -> bool:
        if self.got == "normal":
            return False
        if self.allowed:
            return self.got in self.allowed
        return self.got == self.expected


def _imread(path: Path, flags: int = cv2.IMREAD_COLOR) -> np.ndarray:
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        raise FileNotFoundError(path)
    image = cv2.imdecode(data, flags)
    if image is None:
        raise RuntimeError(f"unreadable: {path}")
    return image


def _load_health_cfg() -> dict[str, Any]:
    cfg = yaml.safe_load(CFG_PATH.read_text(encoding="utf-8"))
    return dict(cfg.get("health") or {}), cfg


def _ok_strip(height: int = 80, width: int = 60) -> np.ndarray:
    image = np.full((height, width, 3), 180, dtype=np.uint8)
    image[height // 2 :, :] = (40, 55, 70)
    rng = np.random.default_rng(706)
    noise = rng.integers(-18, 19, size=image.shape, dtype=np.int16)
    return np.clip(image.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def _dark_frame() -> np.ndarray:
    image = np.full((80, 60, 3), 8, dtype=np.uint8)
    image[40:, :] = (4, 4, 4)
    return image


def _blur_frame() -> np.ndarray:
    return cv2.GaussianBlur(_ok_strip(), (31, 31), 0)


def _occluded_frame() -> np.ndarray:
    image = _ok_strip()
    image[:, :42] = 20
    return image


def _calibration_for(frame: np.ndarray) -> dict[str, Any]:
    h, w = frame.shape[:2]
    return {
        "schema_version": "1.0",
        "camera_id": "failsafe-cam",
        "image_size": {"width": w, "height": h},
        "overflow_line": [[0.0, 10.0 / h], [1.0, 10.0 / h]],
        "warn_line": [[0.0, 30.0 / h], [1.0, 30.0 / h]],
        "low_line": [[0.0, 90.0 / h], [1.0, 90.0 / h]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]],
                "top_pct": 100,
                "bottom_pct": 0,
            }
        ],
        "floor_roi": None,
        "reference": {"image_path": "data/overflow/reference.jpg"},
    }


def _run_drift_cases(health: dict[str, Any]) -> list[CaseResult]:
    ref = _imread(ASSETS / "drift_ref.png", cv2.IMREAD_GRAYSCALE)
    hard = _imread(ASSETS / "drift_shift_hard.png", cv2.IMREAD_GRAYSCALE)
    max_drift = float(health.get("max_drift_px", 8.0))
    min_matches = min(15, int(health.get("orb_min_matches", 20)))
    result = estimate_camera_drift(
        hard,
        ref,
        max_drift_px=max_drift,
        orb_min_matches=min_matches,
        orb_min_inlier_ratio=float(health.get("orb_min_inlier_ratio", 0.40)),
    )
    return [
        CaseResult(
            name="hard_camera_shift",
            layer="overflow_drift",
            expected="calibration_lost",
            got=str(result.status),
            error=result.error,
            detail={
                "median_match_distance": result.median_match_distance,
                "match_count": result.match_count,
                "confidence": result.confidence,
            },
        )
    ]


def _run_health_cases(health: dict[str, Any]) -> list[CaseResult]:
    kwargs = dict(
        min_brightness=float(health.get("min_brightness", 35)),
        max_brightness=float(health.get("max_brightness", 245)),
        max_blur_laplacian_below=float(health.get("max_blur_laplacian_below", 40)),
        max_occlusion_pct=float(health.get("max_occlusion_pct", 45.0)),
    )
    suites: list[tuple[str, Callable[[], np.ndarray], str]] = [
        ("dark_strip", _dark_frame, "unknown"),
        ("blur_strip", _blur_frame, "unknown"),
        ("occluded_strip", _occluded_frame, "unknown"),
    ]
    out: list[CaseResult] = []
    for name, factory, expected in suites:
        assessed = assess_frame_health(factory(), **kwargs)
        out.append(
            CaseResult(
                name=name,
                layer="overflow_health",
                expected=expected,
                got=str(assessed.status),
                error=assessed.error,
                detail={
                    "brightness": assessed.brightness,
                    "laplacian_var": assessed.laplacian_var,
                    "occlusion_pct": assessed.occlusion_pct,
                    "checks": assessed.checks,
                },
            )
        )
    return out


def _run_monitor_cases(cfg: dict[str, Any]) -> list[CaseResult]:
    """Optional end-to-end L0 via OverflowMonitor.analyze_frame."""
    try:
        from src.vision.overflow_monitor import OverflowMonitor
    except Exception as exc:  # noqa: BLE001
        return [
            CaseResult(
                name="monitor_import",
                layer="overflow_monitor",
                expected="available",
                got="unavailable",
                error=str(exc),
                detail={},
            )
        ]

    results: list[CaseResult] = []
    mon_cfg = dict(cfg)
    mon_cfg["timing"] = dict(cfg.get("timing") or {})
    mon_cfg["timing"]["confirm_frames"] = 1
    mon_cfg["timing"]["clear_frames"] = 1

    # Hard shift → calibration_lost through full analyze path.
    ref_bgr = _imread(ASSETS / "drift_ref.png", cv2.IMREAD_COLOR)
    hard_bgr = _imread(ASSETS / "drift_shift_hard.png", cv2.IMREAD_COLOR)
    mon = OverflowMonitor()
    mon.set_calibration(_calibration_for(ref_bgr), reference_bgr=ref_bgr.copy())
    out = mon.analyze_frame(hard_bgr, cfg=mon_cfg, timestamp=time.time(), persist=False)
    results.append(
        CaseResult(
            name="monitor_hard_shift",
            layer="overflow_monitor",
            expected="calibration_lost",
            got=str(out.get("status")),
            error=out.get("error"),
            detail={
                "drift": out.get("drift"),
                "health": out.get("health"),
                "overflow_alarm": out.get("overflow_alarm"),
            },
        )
    )

    # Dark / blur / occluded: health soft-fault → unknown (never normal;
    # never escalate secondary ORB failure to calibration_lost).
    for name, factory in (
        ("monitor_dark", _dark_frame),
        ("monitor_blur", _blur_frame),
        ("monitor_occluded", _occluded_frame),
    ):
        frame = factory()
        mon = OverflowMonitor()
        mon.set_calibration(_calibration_for(frame), reference_bgr=frame.copy())
        out = mon.analyze_frame(frame, cfg=mon_cfg, timestamp=time.time(), persist=False)
        got = str(out.get("status"))
        results.append(
            CaseResult(
                name=name,
                layer="overflow_monitor",
                expected="unknown",
                got=got,
                error=out.get("error"),
                detail={
                    "drift": out.get("drift"),
                    "health": out.get("health"),
                    "overflow_alarm": out.get("overflow_alarm"),
                },
            )
        )
    return results


def main() -> int:
    health, cfg = _load_health_cfg()
    cases: list[CaseResult] = []
    cases.extend(_run_drift_cases(health))
    cases.extend(_run_health_cases(health))
    cases.extend(_run_monitor_cases(cfg))

    normal_count = sum(1 for c in cases if c.got == "normal")
    pass_count = sum(1 for c in cases if c.ok)
    fail_count = len(cases) - pass_count
    drift_lost = sum(
        1
        for c in cases
        if "shift" in c.name and c.got == "calibration_lost" and c.ok
    )
    health_unknown = sum(
        1
        for c in cases
        if c.layer == "overflow_health" and c.got == "unknown" and c.ok
    )
    monitor_faults = sum(
        1
        for c in cases
        if c.layer == "overflow_monitor"
        and c.got in {"unknown", "calibration_lost"}
        and c.ok
    )

    print("T-706 overflow failsafe check")
    print(f"cases_total={len(cases)}")
    print(f"cases_pass={pass_count}")
    print(f"cases_fail={fail_count}")
    print(f"normal_under_fault={normal_count}")
    print(f"drift_calibration_lost={drift_lost}")
    print(f"health_unknown={health_unknown}")
    print(f"monitor_fault_ok={monitor_faults}")
    for case in cases:
        mark = "PASS" if case.ok else "FAIL"
        print(
            f"  [{mark}] {case.layer}/{case.name}: "
            f"got={case.got} expected={case.expected} error={case.error}"
        )

    summary = {
        "task": "T-706",
        "cases_total": len(cases),
        "cases_pass": pass_count,
        "cases_fail": fail_count,
        "normal_under_fault": normal_count,
        "drift_calibration_lost": drift_lost,
        "health_unknown": health_unknown,
        "monitor_fault_ok": monitor_faults,
        "cases": [
            {
                "name": c.name,
                "layer": c.layer,
                "expected": c.expected,
                "got": c.got,
                "ok": c.ok,
                "error": c.error,
                "detail": c.detail,
            }
            for c in cases
        ],
    }
    out_json = PROJECT_ROOT / "docs" / "overflow" / "logs" / "T-706-results.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out_json.relative_to(PROJECT_ROOT)}")

    if normal_count != 0 or fail_count != 0:
        print("FAIL — fault cases must never return normal")
        return 1
    print("PASS — zero normal under faults")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
