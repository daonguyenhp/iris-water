"""Background foam coverage monitor on the live camera frame."""

from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, Optional, Sequence, Tuple

import numpy as np

from src.utils.config import get_project_root, load_config
from src.vision.foam_coverage import estimate_foam_coverage, imwrite_unicode


def resolve_roi_box_from_norm(
    roi_norm: Optional[Tuple[float, float, float, float]],
    frame_w: int,
    frame_h: int,
) -> Optional[Tuple[int, int, int, int]]:
    """Convert normalized (nx1, ny1, nx2, ny2) in [0, 1] to clamped pixel (x1, y1, x2, y2)."""
    if roi_norm is None:
        return None
    nx1, ny1, nx2, ny2 = roi_norm
    x1 = max(0, min(frame_w - 2, int(round(nx1 * frame_w))))
    y1 = max(0, min(frame_h - 2, int(round(ny1 * frame_h))))
    x2 = max(x1 + 2, min(frame_w, int(round(nx2 * frame_w))))
    y2 = max(y1 + 2, min(frame_h, int(round(ny2 * frame_h))))
    if x2 <= x1 + 4 or y2 <= y1 + 4:
        return None
    return (x1, y1, x2, y2)


class FoamMonitor:
    """Sample the latest BGR frame on an interval and publish foam metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self.enabled = True
        self.log_event = True
        self._last: Optional[Dict[str, Any]] = None
        self._session_max = 0.0
        self._last_event_ts = 0.0
        self._source_generation = 0
        self._last_sample_at: Optional[float] = None
        self._roi_norm: Optional[Tuple[float, float, float, float]] = None
        self._get_frame: Optional[Callable[[], Optional[np.ndarray]]] = None
        # Callback every sample: (payload, frame_bgr, create_event: bool)
        self._persist_cb: Optional[
            Callable[[Dict[str, Any], Optional[np.ndarray], bool], None]
        ] = None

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
    ) -> None:
        self._get_frame = get_frame
        # log_event_cb kept for backward compat (= persist_cb)
        self._persist_cb = persist_cb or log_event_cb

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="FoamMonitor")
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

    def reset_session(self) -> None:
        with self._lock:
            self._session_max = 0.0

    def reset_source(self) -> None:
        with self._lock:
            self._source_generation += 1
            self._last = None
            self._session_max = 0.0
            self._last_event_ts = 0.0
            self._last_sample_at = None

    def set_roi_norm(
        self, roi: Optional[Sequence[float]]
    ) -> Optional[Tuple[float, float, float, float]]:
        with self._lock:
            if roi is None or len(roi) != 4:
                self._roi_norm = None
            else:
                nx1, ny1, nx2, ny2 = [float(v) for v in roi]
                nx1, nx2 = max(0.0, min(1.0, min(nx1, nx2))), max(0.0, min(1.0, max(nx1, nx2)))
                ny1, ny2 = max(0.0, min(1.0, min(ny1, ny2))), max(0.0, min(1.0, max(ny1, ny2)))
                if (nx2 - nx1) < 0.02 or (ny2 - ny1) < 0.02:
                    self._roi_norm = None
                else:
                    self._roi_norm = (round(nx1, 4), round(ny1, 4), round(nx2, 4), round(ny2, 4))
            self._source_generation += 1
            return self._roi_norm

    def get_roi_norm(self) -> Optional[Tuple[float, float, float, float]]:
        with self._lock:
            return self._roi_norm

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {
                "enabled": self.enabled,
                "log_event": self.log_event,
                "session_max_pct": round(self._session_max, 2),
                "last": dict(self._last) if self.enabled and self._last else None,
            }

    def _loop(self) -> None:
        while not self._stop.is_set():
            started_at = time.monotonic()
            cfg = load_config("foam.yaml")
            interval = float(cfg.get("camera_loop", {}).get("interval_sec", 0.75))
            interval = max(0.5, min(interval, 30.0))
            cooldown = float(cfg.get("thresholds", {}).get("cooldown_sec", 60))

            with self._lock:
                active = self.enabled
                source_generation = self._source_generation
            if active and self._get_frame is not None:
                frame = self._get_frame()
                if frame is not None:
                    self._analyze(frame, cfg, cooldown, source_generation, started_at)
            self._stop.wait(max(0.0, interval - (time.monotonic() - started_at)))

    def _analyze(
        self, frame: np.ndarray, cfg: Dict[str, Any], cooldown: float,
        source_generation: int, started_at: float,
    ) -> None:
        with self._lock:
            roi_norm = self._roi_norm
        fh, fw = frame.shape[:2]
        roi_override = resolve_roi_box_from_norm(roi_norm, fw, fh)
        result = estimate_foam_coverage(
            frame,
            cfg,
            draw_overlay=True,
            roi_box_override=roi_override,
        )
        overlay_path = None
        if result.overlay_bgr is not None and result.error is None:
            out_dir = get_project_root() / "data" / "foam" / "overlays"
            out_dir.mkdir(parents=True, exist_ok=True)
            # One live file — avoid filling disk with per-sample overlays
            overlay_path = out_dir / "live_latest_foam.jpg"
            imwrite_unicode(overlay_path, result.overlay_bgr)

        payload = {
            **result.to_dict(),
            "ok": result.error is None,
            "weights_path": cfg.get("model", {}).get("weights_path"),
            "overlay_path": str(overlay_path) if overlay_path else None,
            "ts": time.time(),
        }

        with self._lock:
            if not self.enabled or source_generation != self._source_generation:
                return
            if self._last_sample_at is not None:
                elapsed = started_at - self._last_sample_at
                if elapsed > 0:
                    payload["samples_per_sec"] = round(1 / elapsed, 2)
            self._last_sample_at = started_at
            self._last = payload
            if result.error is None and result.coverage_pct > self._session_max:
                self._session_max = float(result.coverage_pct)
            create_event = (
                self.log_event
                and result.error is None
                and result.level in ("warn", "alarm")
                and (time.time() - self._last_event_ts) >= cooldown
            )
            if create_event:
                self._last_event_ts = time.time()

            # Source reset waits for this observation to finish under the current camera.
            if self._persist_cb is not None:
                try:
                    self._persist_cb(payload, result.overlay_bgr, create_event)
                except Exception as exc:  # noqa: BLE001
                    print(f"[FoamMonitor] persist failed: {exc}")


foam_monitor = FoamMonitor()
