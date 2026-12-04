"""Background overflow / water-level monitor on the live camera frame.

Thread-safe patterns mirror ``FoamMonitor``: short lock critical sections,
latest-frame only, never hold the capture lock during heavy vision work.
Pipeline: L0 health+drift → L1–4 level engine + rules → optional floor → overlay.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional

import cv2
import numpy as np

from src.utils.config import get_project_root, load_config
from src.vision.overflow_calibration import (
    Calibration,
    CalibrationError,
    load_calibration,
)
from src.vision.overflow_drift import estimate_camera_drift
from src.vision.overflow_floor import FloorWaterDetector
from src.vision.overflow_health import assess_frame_health
from src.vision.overflow_level import OverflowLevelEngine, roi_box_from_calibration
from src.vision.overflow_events import EMITTABLE_STATUSES
from src.vision.overflow_overlay import draw_overflow_overlay
from src.vision.overflow_rules import OverflowRuleEngine


def _imread_unicode(path: Path) -> Optional[np.ndarray]:
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def _imwrite_unicode(path: Path, image: np.ndarray) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(path.suffix or ".jpg", image)
    if not ok:
        return False
    buf.tofile(str(path))
    return True


def _resolve_path(path_str: str, *, root: Optional[Path] = None) -> Path:
    path = Path(path_str)
    if path.is_absolute():
        return path
    return (root or get_project_root()) / path


class OverflowMonitor:
    """Sample the latest BGR frame on an interval and publish overflow metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.enabled = True
        self.log_event = True
        self._camera_id: Optional[str] = None
        self._calibration: Optional[Dict[str, Any]] = None
        self._reference_bgr: Optional[np.ndarray] = None
        self._last: Optional[Dict[str, Any]] = None
        self._last_event_ts = 0.0
        self._source_generation = 0
        self._last_sample_at: Optional[float] = None
        self._get_frame: Optional[Callable[[], Optional[np.ndarray]]] = None
        self._persist_cb: Optional[
            Callable[[Dict[str, Any], Optional[np.ndarray], bool], None]
        ] = None

        self._level_engine = OverflowLevelEngine()
        self._rule_engine = OverflowRuleEngine()
        self._floor_detector = FloorWaterDetector(enabled=False)
        self._engines_cfg_sig: Optional[str] = None

    def configure(
        self,
        *,
        get_frame: Callable[[], Optional[np.ndarray]],
        log_event_cb: Optional[
            Callable[[Dict[str, Any], Optional[np.ndarray], bool], None]
        ] = None,
        persist_cb: Optional[
            Callable[[Dict[str, Any], Optional[np.ndarray], bool], None]
        ] = None,
        camera_id: Optional[str] = None,
    ) -> None:
        self._get_frame = get_frame
        self._persist_cb = persist_cb or log_event_cb
        if camera_id is not None:
            self.set_camera_id(camera_id)

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._loop, daemon=True, name="OverflowMonitor"
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            if self.enabled != enabled:
                self.enabled = enabled
                self._source_generation += 1
                self._last = None
                self._last_sample_at = None

    def set_log_event(self, log_event: bool) -> None:
        with self._lock:
            self.log_event = bool(log_event)

    def set_camera_id(self, camera_id: Optional[str]) -> None:
        with self._lock:
            self._camera_id = str(camera_id) if camera_id else None
            self._calibration = None
            self._reference_bgr = None
            self._source_generation += 1
            self._last = None
            self._last_sample_at = None
            self._level_engine.reset()
            self._rule_engine.reset(timestamp=time.time())
            self._floor_detector.reset()

    def set_calibration(
        self,
        calibration: Optional[Mapping[str, Any] | Calibration],
        *,
        reference_bgr: Optional[np.ndarray] = None,
    ) -> None:
        """Inject a SPEC calibration mapping (tests / API); clears cached reference."""
        with self._lock:
            if calibration is None:
                self._calibration = None
            elif isinstance(calibration, Calibration):
                self._calibration = calibration.to_dict()
                self._camera_id = calibration.camera_id
            else:
                self._calibration = dict(calibration)
                cam = self._calibration.get("camera_id")
                if cam:
                    self._camera_id = str(cam)
            if reference_bgr is not None:
                self._reference_bgr = reference_bgr.copy()
            else:
                self._reference_bgr = None
            self._source_generation += 1
            self._last = None
            self._last_sample_at = None
            self._level_engine.reset()
            self._rule_engine.reset(timestamp=time.time())
            self._floor_detector.reset()

    def reset_source(self) -> None:
        with self._lock:
            self._source_generation += 1
            self._last = None
            self._last_event_ts = 0.0
            self._last_sample_at = None
            self._level_engine.reset()
            self._rule_engine.reset(timestamp=time.time())
            self._floor_detector.reset()

    def get_calibration(self) -> Optional[Dict[str, Any]]:
        """Copy of cached SPEC calibration (for persist_cb / emit)."""
        with self._lock:
            return dict(self._calibration) if self._calibration is not None else None

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            running = bool(self._thread is not None and self._thread.is_alive())
            return {
                "enabled": self.enabled,
                "log_event": self.log_event,
                "running": running,
                "camera_id": self._camera_id,
                "calibration_loaded": self._calibration is not None,
                "last": dict(self._last) if self.enabled and self._last else None,
            }

    def analyze_frame(
        self,
        frame: np.ndarray,
        *,
        cfg: Optional[Mapping[str, Any]] = None,
        timestamp: Optional[float] = None,
        persist: bool = False,
    ) -> Dict[str, Any]:
        """Run one pipeline pass (for tests / POST image). Does not require the loop."""
        active_cfg = dict(cfg) if cfg is not None else load_config("overflow.yaml")
        with self._lock:
            source_generation = self._source_generation
        started_at = time.monotonic()
        return self._analyze(
            frame,
            active_cfg,
            source_generation,
            started_at,
            timestamp=timestamp,
            persist=persist,
            force=True,
        )

    def _loop(self) -> None:
        while not self._stop.is_set():
            started_at = time.monotonic()
            try:
                cfg = load_config("overflow.yaml")
            except Exception as exc:  # noqa: BLE001
                print(f"[OverflowMonitor] config load failed: {exc}")
                self._stop.wait(1.0)
                continue

            timing = cfg.get("timing") or {}
            interval = float(timing.get("interval_sec", 0.75))
            interval = max(0.5, min(interval, 30.0))

            with self._lock:
                active = self.enabled
                source_generation = self._source_generation
            if active and self._get_frame is not None:
                # Fetch outside lock so video capture is never blocked long.
                frame = self._get_frame()
                if frame is not None:
                    # Detach from shared capture buffer before heavy work.
                    frame = np.ascontiguousarray(frame)
                    self._analyze(frame, cfg, source_generation, started_at)
            self._stop.wait(max(0.0, interval - (time.monotonic() - started_at)))

    def _ensure_engines(self, cfg: Mapping[str, Any]) -> None:
        """Rebuild stateful engines when YAML timing/level knobs change."""
        timing = cfg.get("timing") or {}
        levels = cfg.get("levels") or {}
        hyst = cfg.get("hysteresis") or {}
        floor = cfg.get("floor_water") or {}
        sig = (
            f"{timing.get('interval_sec')}|{timing.get('confirm_frames')}|"
            f"{timing.get('clear_frames')}|{timing.get('cooldown_sec')}|"
            f"{levels.get('overflow_pct')}|{levels.get('warn_pct')}|{levels.get('low_pct')}|"
            f"{hyst.get('level_pct')}|{floor.get('enabled')}|{floor.get('confirm_frames')}"
        )
        if sig == self._engines_cfg_sig:
            return
        self._level_engine = OverflowLevelEngine(cfg)
        self._rule_engine = OverflowRuleEngine.from_config(cfg, initial_time=time.time())
        self._floor_detector = FloorWaterDetector.from_yaml(cfg)
        self._engines_cfg_sig = sig

    def _load_calibration_locked(
        self, cfg: Mapping[str, Any]
    ) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
        """Return (calibration_dict, error). Caller must hold ``_lock`` briefly only
        for cache writes; file I/O happens here under lock — keep calib small."""
        if self._calibration is not None:
            return self._calibration, None
        if not self._camera_id:
            return None, "missing_camera_id"
        try:
            calib = load_calibration(self._camera_id, cfg=dict(cfg))
        except CalibrationError as exc:
            return None, exc.code
        except Exception as exc:  # noqa: BLE001
            return None, str(exc)
        self._calibration = calib.to_dict()
        self._reference_bgr = None
        return self._calibration, None

    def _ensure_reference_locked(
        self, calibration: Mapping[str, Any]
    ) -> Optional[np.ndarray]:
        if self._reference_bgr is not None:
            return self._reference_bgr
        ref = calibration.get("reference") or {}
        image_path = ref.get("image_path") if isinstance(ref, Mapping) else None
        if not image_path:
            return None
        path = _resolve_path(str(image_path))
        img = _imread_unicode(path)
        if img is not None:
            self._reference_bgr = img
        return self._reference_bgr

    def _analyze(
        self,
        frame: np.ndarray,
        cfg: Mapping[str, Any],
        source_generation: int,
        started_at: float,
        *,
        timestamp: Optional[float] = None,
        persist: bool = True,
        force: bool = False,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        ts = float(time.time() if timestamp is None else timestamp)
        self._ensure_engines(cfg)

        with self._lock:
            calibration, calib_err = self._load_calibration_locked(cfg)
            reference = (
                self._ensure_reference_locked(calibration) if calibration else None
            )
            # Copy references needed outside the lock.
            calib_local = dict(calibration) if calibration else None
            ref_local = None if reference is None else reference
            camera_id = self._camera_id

        health_cfg = cfg.get("health") or {}

        health_dict: Dict[str, Any]
        drift_dict: Dict[str, Any]
        level_pct: Optional[float] = None
        rate: Optional[float] = None
        confidence = 0.0
        waterline_y: Optional[float] = None
        rate_warn = False
        floor_flag = False
        floor_dict: Optional[Dict[str, Any]] = None
        pipeline_error: Optional[str] = None
        calibration_ok = True
        level_latency_ms = 0.0

        if calib_local is None:
            calibration_ok = False
            pipeline_error = calib_err or "missing_calibration"
            health_dict = {
                "status": "unknown",
                "error": "skipped_no_calibration",
            }
            drift_dict = {
                "status": "calibration_lost",
                "error": pipeline_error,
            }
            rule = self._rule_engine.update(
                timestamp=ts,
                level_pct=None,
                confidence=0.0,
                calibration_ok=False,
                rate_warn=False,
                floor_water=False,
            )
        else:
            roi_box = roi_box_from_calibration(calib_local, frame)
            health = assess_frame_health(
                frame,
                roi_box,
                min_brightness=float(health_cfg.get("min_brightness", 35)),
                max_brightness=float(health_cfg.get("max_brightness", 245)),
                max_blur_laplacian_below=float(
                    health_cfg.get("max_blur_laplacian_below", 40)
                ),
                max_occlusion_pct=float(health_cfg.get("max_occlusion_pct", 45.0)),
            )
            health_dict = health.to_dict()

            if ref_local is None:
                drift_dict = {
                    "status": "calibration_lost",
                    "confidence": 0.0,
                    "median_match_distance": None,
                    "match_count": 0,
                    "error": "missing_reference_image",
                }
                calibration_ok = False
                pipeline_error = "missing_reference_image"
            else:
                drift = estimate_camera_drift(
                    frame,
                    ref_local,
                    max_drift_px=float(health_cfg.get("max_drift_px", 8.0)),
                    orb_min_matches=int(health_cfg.get("orb_min_matches", 20)),
                    orb_min_inlier_ratio=float(
                        health_cfg.get("orb_min_inlier_ratio", 0.40)
                    ),
                )
                drift_dict = drift.to_dict()
                # Soft health faults (dark/blur/occlusion) own status=unknown.
                # ORB often also fails on those frames; do not escalate that
                # secondary match failure to calibration_lost.
                if drift.status != "ok" and health.status == "ok":
                    calibration_ok = False
                    pipeline_error = drift.error or "camera_drift"

            if health.status != "ok":
                pipeline_error = health.error or "frame_health_failed"
                rule = self._rule_engine.update(
                    timestamp=ts,
                    level_pct=None,
                    confidence=0.0,
                    # Keep hard missing-ref as calibration_lost; otherwise
                    # health soft-fail maps to unknown via level_pct=None.
                    calibration_ok=calibration_ok,
                    rate_warn=False,
                    floor_water=False,
                )
            elif not calibration_ok:
                rule = self._rule_engine.update(
                    timestamp=ts,
                    level_pct=None,
                    confidence=0.0,
                    calibration_ok=False,
                    rate_warn=False,
                    floor_water=False,
                )
            else:
                # L1–4: level engine (waterline→calib→temporal) then rules.
                level = self._level_engine.update(
                    frame, calib_local, cfg, timestamp=ts
                )
                level_latency_ms = float(level.latency_ms)
                level_pct = level.level_pct
                rate = level.rate
                confidence = float(level.confidence)
                waterline_y = level.waterline_y
                rate_warn = bool(level.rate_warn)
                if level.error:
                    pipeline_error = level.error
                if level.status == "calibration_lost":
                    calibration_ok = False

                # Optional L5 floor water (only when measurement path is live).
                floor_cfg = cfg.get("floor_water") or {}
                if bool(floor_cfg.get("enabled", False)) and ref_local is not None:
                    floor = self._floor_detector.update(
                        frame,
                        ref_local,
                        calib_local.get("floor_roi"),
                    )
                    floor_dict = floor.to_dict()
                    floor_flag = bool(floor.flag)

                rule = self._rule_engine.update(
                    timestamp=ts,
                    level_pct=level_pct,
                    confidence=confidence,
                    calibration_ok=calibration_ok,
                    rate_warn=rate_warn,
                    floor_water=floor_flag,
                )
                if rule.error and pipeline_error is None:
                    pipeline_error = rule.error

        overlay_path: Optional[str] = None
        overlay_bgr: Optional[np.ndarray] = None
        if calib_local is not None:
            try:
                overlay_bgr = draw_overflow_overlay(
                    frame,
                    calib_local,
                    level_pct=level_pct,
                    status=rule.status,
                    waterline_y=waterline_y,
                    confidence=confidence,
                    rate=rate,
                )
                out_dir = get_project_root() / "data" / "overflow" / "overlays"
                out_path = out_dir / "live_latest_overflow.jpg"
                if _imwrite_unicode(out_path, overlay_bgr):
                    overlay_path = str(out_path)
            except Exception as exc:  # noqa: BLE001
                if pipeline_error is None:
                    pipeline_error = f"overlay_failed:{exc}"

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        # Prefer wall pipeline latency; keep level engine ms nested for debug.
        payload: Dict[str, Any] = {
            "level_pct": level_pct,
            "rate": rate,
            "confidence": round(confidence, 4),
            "status": rule.status,
            "latency_ms": latency_ms,
            "level_latency_ms": level_latency_ms,
            "error": pipeline_error or rule.error,
            "overflow_alarm": bool(rule.overflow_alarm),
            "rate_warn": bool(rule.rate_warn),
            "floor_water": bool(rule.floor_water),
            "waterline_y": waterline_y,
            "health": health_dict,
            "drift": drift_dict,
            "floor": floor_dict,
            "rules": rule.to_dict(),
            "overlay_path": overlay_path,
            "camera_id": camera_id,
            "ts": ts,
            "ok": pipeline_error is None
            and rule.status not in ("unknown", "calibration_lost"),
        }

        create_event = False
        with self._lock:
            if not force and (
                not self.enabled or source_generation != self._source_generation
            ):
                return payload
            if self._last_sample_at is not None:
                elapsed = started_at - self._last_sample_at
                if elapsed > 0:
                    payload["samples_per_sec"] = round(1.0 / elapsed, 2)
            self._last_sample_at = started_at
            self._last = payload
            # overflow-: warn/alarm/low (+ calibration_lost); emit owns cooldown.
            status_norm = str(rule.status or "").strip().lower()
            create_event = (
                persist
                and self.log_event
                and status_norm in EMITTABLE_STATUSES
            )
            if create_event:
                self._last_event_ts = time.time()
            persist_cb = self._persist_cb

        if persist and persist_cb is not None:
            try:
                # Pass raw frame so emit_overflow_event can draw clean evidence.
                persist_cb(payload, frame, create_event)
            except Exception as exc:  # noqa: BLE001
                print(f"[OverflowMonitor] persist failed: {exc}")

        return payload


overflow_monitor = OverflowMonitor()
