"""Overflow / water-level event emission helpers (SPEC ``water_level``).

Standalone functions + small cooldown state so a concurrent monitor can call
without coupling. Mirrors foam/debris ``EventLogger.log_event`` usage; does not
edit foam/debris modules.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, Mapping, MutableMapping, Optional, Union

import cv2
import numpy as np

from src.vision.overflow_overlay import draw_overflow_overlay

EVENT_TYPE = "water_level"
DEFAULT_EVIDENCE_DIR = "data/overflow/evidence"
DEFAULT_COOLDOWN_SEC = 60.0

# Alert-worthy statuses (unknown/normal never emit; unknown never raises overflow).
EMITTABLE_STATUSES = frozenset(
    {"warn", "alarm_overflow", "alarm_low", "calibration_lost"}
)

_SEVERITY: Dict[str, int] = {
    "warn": 1,
    "alarm_low": 2,
    "calibration_lost": 2,
    "alarm_overflow": 3,
}

# Vietnam local offset used in SPEC examples.
_TZ_VN = timezone(timedelta(hours=7))


@dataclass
class OverflowEventState:
    """Mutable cooldown / sequence state for the overflow monitor."""

    last_event_ts: Optional[float] = None
    last_event_status: Optional[str] = None
    sequence: int = 0
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def reset(self) -> None:
        with self.lock:
            self.last_event_ts = None
            self.last_event_status = None
            self.sequence = 0


def events_config_from_yaml(cfg: Mapping[str, Any]) -> Dict[str, Any]:
    """Read cooldown and evidence path defaults from ``configs/overflow.yaml``."""
    timing = cfg.get("timing") or {}
    paths = cfg.get("paths") or {}
    return {
        "cooldown_sec": float(timing.get("cooldown_sec", DEFAULT_COOLDOWN_SEC)),
        "evidence_dir": str(paths.get("evidence_dir", DEFAULT_EVIDENCE_DIR)),
    }


def should_emit_overflow_event(
    status: str,
    *,
    now: float,
    cooldown_sec: float = DEFAULT_COOLDOWN_SEC,
    last_event_ts: Optional[float] = None,
    last_event_status: Optional[str] = None,
) -> bool:
    """Return True when a water_level alert should be emitted.

    Same-or-lower severity is rate-limited by ``cooldown_sec``; higher severity
    escalations emit immediately (debris tracker pattern).
    """
    norm = str(status or "").strip().lower()
    severity = _SEVERITY.get(norm, 0)
    if severity <= 0 or norm not in EMITTABLE_STATUSES:
        return False
    if last_event_ts is None or last_event_status is None:
        return True
    last_sev = _SEVERITY.get(str(last_event_status).strip().lower(), 0)
    if severity > last_sev:
        return True
    return (float(now) - float(last_event_ts)) >= float(cooldown_sec)


def next_event_id(
    *,
    when: Optional[datetime] = None,
    sequence: int = 1,
) -> str:
    """SPEC-style id: ``overflow-YYYYMMDD-NNNNNN``."""
    dt = when or datetime.now(_TZ_VN)
    seq = max(1, int(sequence))
    return f"overflow-{dt.strftime('%Y%m%d')}-{seq:06d}"


def build_overflow_event(
    *,
    event_id: str,
    source: str,
    result: Mapping[str, Any],
    evidence_path: str,
    timestamp: Optional[str] = None,
    when: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Build the SPEC event JSON (minimal schema fields)."""
    if timestamp is None:
        dt = when or datetime.now(_TZ_VN)
        timestamp = dt.isoformat()
    payload_result = {
        "level_pct": result.get("level_pct"),
        "rate": result.get("rate"),
        "confidence": result.get("confidence"),
        "status": result.get("status"),
    }
    return {
        "event_id": event_id,
        "source": source,
        "timestamp": timestamp,
        "event_type": EVENT_TYPE,
        "result": payload_result,
        "evidence_path": evidence_path,
    }


def _risk_score(result: Mapping[str, Any]) -> float:
    status = str(result.get("status") or "").lower()
    level = result.get("level_pct")
    if level is not None:
        try:
            return round(min(1.0, max(0.0, float(level) / 100.0)), 3)
        except (TypeError, ValueError):
            pass
    return {
        "warn": 0.75,
        "alarm_low": 0.85,
        "alarm_overflow": 0.95,
        "calibration_lost": 0.9,
    }.get(status, 0.5)


def save_overflow_evidence(
    frame: np.ndarray,
    calibration: Mapping[str, Any],
    *,
    event_id: str,
    level_pct: Optional[float] = None,
    status: str = "unknown",
    waterline_y: Optional[float] = None,
    confidence: Optional[float] = None,
    rate: Optional[float] = None,
    evidence_dir: Union[str, Path] = DEFAULT_EVIDENCE_DIR,
    project_root: Optional[Union[str, Path]] = None,
) -> str:
    """Draw overlay and write JPEG evidence; return relative ``evidence_path``."""
    overlay = draw_overflow_overlay(
        frame,
        calibration,
        level_pct=level_pct,
        status=status,
        waterline_y=waterline_y,
        confidence=confidence,
        rate=rate,
    )
    root = Path(project_root) if project_root is not None else Path.cwd()
    rel_dir = Path(str(evidence_dir))
    out_dir = rel_dir if rel_dir.is_absolute() else (root / rel_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{event_id}.jpg"
    abs_path = out_dir / filename
    ok = cv2.imwrite(str(abs_path), overlay)
    if not ok:
        raise OSError(f"failed to write overflow evidence: {abs_path}")
    if rel_dir.is_absolute():
        return str(abs_path)
    return str(rel_dir / filename).replace("\\", "/")


def emit_overflow_event(
    *,
    frame: np.ndarray,
    calibration: Mapping[str, Any],
    result: Mapping[str, Any],
    source: str,
    state: OverflowEventState,
    cooldown_sec: float = DEFAULT_COOLDOWN_SEC,
    evidence_dir: Union[str, Path] = DEFAULT_EVIDENCE_DIR,
    project_root: Optional[Union[str, Path]] = None,
    event_logger: Any = None,
    camera_name: Optional[str] = None,
    waterline_y: Optional[float] = None,
    now: Optional[float] = None,
    when: Optional[datetime] = None,
    persist: bool = True,
) -> Optional[Dict[str, Any]]:
    """Cooldown-gated emission: evidence JPEG + optional ``EventLogger.log_event``.

    Returns the SPEC event dict, or ``None`` when suppressed / not emittable.
    Monitor can call this without owning EventLogger wiring details.
    """
    status = str(result.get("status") or "").strip().lower()
    ts = float(now if now is not None else datetime.now(timezone.utc).timestamp())

    with state.lock:
        if not should_emit_overflow_event(
            status,
            now=ts,
            cooldown_sec=cooldown_sec,
            last_event_ts=state.last_event_ts,
            last_event_status=state.last_event_status,
        ):
            return None
        state.sequence += 1
        seq = state.sequence
        state.last_event_ts = ts
        state.last_event_status = status

    dt = when or datetime.fromtimestamp(ts, tz=_TZ_VN)
    event_id = next_event_id(when=dt, sequence=seq)
    evidence_path = save_overflow_evidence(
        frame,
        calibration,
        event_id=event_id,
        level_pct=_as_float(result.get("level_pct")),
        status=status,
        waterline_y=waterline_y,
        confidence=_as_float(result.get("confidence")),
        rate=_as_float(result.get("rate")),
        evidence_dir=evidence_dir,
        project_root=project_root,
    )
    event = build_overflow_event(
        event_id=event_id,
        source=source,
        result={**result, "status": status},
        evidence_path=evidence_path,
        when=dt,
    )

    if persist and event_logger is not None and hasattr(event_logger, "log_event"):
        evidence: MutableMapping[str, Any] = {
            "level_pct": event["result"]["level_pct"],
            "rate": event["result"]["rate"],
            "confidence": event["result"]["confidence"],
            "status": status,
            "evidence_path": evidence_path,
            "spec_event_id": event_id,
        }
        # Prefer overlay frame so EventLogger snapshot matches evidence.
        overlay_path = (
            Path(project_root) / evidence_path
            if project_root is not None and not Path(evidence_path).is_absolute()
            else Path(evidence_path)
        )
        overlay_bgr = None
        if overlay_path.is_file():
            overlay_bgr = cv2.imread(str(overlay_path))
        event_logger.log_event(
            person_id=0,
            risk_score=_risk_score(result),
            evidence=dict(evidence),
            frame=overlay_bgr if overlay_bgr is not None else frame,
            camera_id=source,
            camera_name=camera_name,
            event_type=EVENT_TYPE,
        )

    return event


def _as_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
