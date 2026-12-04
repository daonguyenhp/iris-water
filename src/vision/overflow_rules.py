"""Stateful water-level rule engine with hysteresis, confirm, and cooldown."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Dict, Mapping, Optional

STATUSES = (
    "normal",
    "warn",
    "alarm_overflow",
    "alarm_low",
    "unknown",
    "calibration_lost",
)

_FAULTS = frozenset({"unknown", "calibration_lost"})
_ALARM_STATES = frozenset({"alarm_overflow", "alarm_low"})


@dataclass
class RuleResult:
    status: str
    overflow_alarm: bool
    candidate: str
    rate_warn: bool
    floor_water: bool
    status_since: float
    last_status_change: float
    last_overflow_alarm_at: Optional[float]
    cooldown_remaining_sec: float
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def rules_config_from_yaml(cfg: Mapping[str, Any]) -> Dict[str, float]:
    """Read level / timing / hysteresis / rate / floor_water defaults."""
    levels = cfg.get("levels") or {}
    timing = cfg.get("timing") or {}
    rate = cfg.get("rate") or {}
    hyst = cfg.get("hysteresis") or {}
    measure = cfg.get("measure") or {}
    floor = cfg.get("floor_water") or {}

    interval = float(timing.get("interval_sec", 0.75))
    confirm_frames = int(timing.get("confirm_frames", 3))
    clear_frames = int(timing.get("clear_frames", 5))
    confirm_sec = float(timing.get("confirm_sec", confirm_frames * interval))
    clear_sec = float(timing.get("clear_sec", clear_frames * interval))

    return {
        "overflow_pct": float(levels.get("overflow_pct", 90.0)),
        "warn_pct": float(levels.get("warn_pct", 75.0)),
        "low_pct": float(levels.get("low_pct", 10.0)),
        "hysteresis_pct": float(hyst.get("level_pct", 3.0)),
        "confirm_sec": confirm_sec,
        "clear_sec": clear_sec,
        "cooldown_sec": float(timing.get("cooldown_sec", 60.0)),
        "warn_pct_per_min": float(rate.get("warn_pct_per_min", 5.0)),
        "min_confidence": float(measure.get("min_confidence", 0.60)),
        "floor_water_enabled": 1.0 if floor.get("enabled", False) else 0.0,
    }


class OverflowRuleEngine:
    """Confirm + hysteresis state machine for overflow monitor statuses."""

    def __init__(
        self,
        *,
        overflow_pct: float = 90.0,
        warn_pct: float = 75.0,
        low_pct: float = 10.0,
        hysteresis_pct: float = 3.0,
        confirm_sec: float = 2.25,
        clear_sec: float = 3.75,
        cooldown_sec: float = 60.0,
        min_confidence: float = 0.60,
        floor_water_enabled: bool = False,
        initial_status: str = "unknown",
        initial_time: float = 0.0,
    ) -> None:
        if initial_status not in STATUSES:
            raise ValueError(f"invalid initial_status: {initial_status}")
        self.overflow_pct = float(overflow_pct)
        self.warn_pct = float(warn_pct)
        self.low_pct = float(low_pct)
        self.hysteresis_pct = float(hysteresis_pct)
        self.confirm_sec = float(confirm_sec)
        self.clear_sec = float(clear_sec)
        self.cooldown_sec = float(cooldown_sec)
        self.min_confidence = float(min_confidence)
        self.floor_water_enabled = bool(floor_water_enabled)

        self.status = initial_status
        self.status_since = float(initial_time)
        self.last_status_change = float(initial_time)
        self.last_overflow_alarm_at: Optional[float] = None

        self._candidate = initial_status
        self._candidate_since = float(initial_time)
        self._recovery_since: Optional[float] = None

    @classmethod
    def from_config(
        cls,
        cfg: Mapping[str, Any],
        *,
        initial_status: str = "unknown",
        initial_time: float = 0.0,
    ) -> "OverflowRuleEngine":
        keys = rules_config_from_yaml(cfg)
        return cls(
            overflow_pct=keys["overflow_pct"],
            warn_pct=keys["warn_pct"],
            low_pct=keys["low_pct"],
            hysteresis_pct=keys["hysteresis_pct"],
            confirm_sec=keys["confirm_sec"],
            clear_sec=keys["clear_sec"],
            cooldown_sec=keys["cooldown_sec"],
            min_confidence=keys["min_confidence"],
            floor_water_enabled=bool(keys["floor_water_enabled"]),
            initial_status=initial_status,
            initial_time=initial_time,
        )

    def reset(self, *, status: str = "unknown", timestamp: float = 0.0) -> None:
        if status not in STATUSES:
            raise ValueError(f"invalid status: {status}")
        self.status = status
        self.status_since = float(timestamp)
        self.last_status_change = float(timestamp)
        self.last_overflow_alarm_at = None
        self._candidate = status
        self._candidate_since = float(timestamp)
        self._recovery_since = None

    def update(
        self,
        *,
        timestamp: float,
        level_pct: Optional[float] = None,
        confidence: Optional[float] = None,
        calibration_ok: bool = True,
        rate_warn: bool = False,
        floor_water: Optional[bool] = None,
    ) -> RuleResult:
        ts = float(timestamp)
        floor_flag = bool(floor_water) if floor_water is not None else False
        if not self.floor_water_enabled:
            # Caller may still pass the flag; only honor when feature enabled,
            # unless they pass True while enabled=False — treat as unused.
            floor_flag_active = False
        else:
            floor_flag_active = floor_flag

        instant, err = self._instant_status(
            level_pct=level_pct,
            confidence=confidence,
            calibration_ok=calibration_ok,
            rate_warn=bool(rate_warn),
            floor_water=floor_flag_active,
        )

        # Fail-safe: faults apply immediately; never invent normal from uncertainty.
        if instant in _FAULTS:
            self._recovery_since = None
            overflow_alarm = False
            changed = self._set_status(instant, ts)
            return self._result(
                ts=ts,
                candidate=instant,
                overflow_alarm=overflow_alarm,
                rate_warn=bool(rate_warn),
                floor_water=floor_flag_active,
                error=err,
                changed=changed,
            )

        # Leaving a fault requires sustained recovery (confirm_sec).
        if self.status in _FAULTS:
            if self._recovery_since is None:
                self._recovery_since = ts
                self._candidate = instant
                self._candidate_since = ts
            elif instant != self._candidate:
                self._recovery_since = ts
                self._candidate = instant
                self._candidate_since = ts

            recovered = (ts - self._recovery_since) >= self.confirm_sec
            if not recovered:
                # Stay in fault; never emit overflow alarm from unknown.
                return self._result(
                    ts=ts,
                    candidate=instant,
                    overflow_alarm=False,
                    rate_warn=bool(rate_warn),
                    floor_water=floor_flag_active,
                    error=err or "awaiting_recovery",
                    changed=False,
                )

            self._recovery_since = None
            overflow_alarm = self._commit(instant, ts)
            return self._result(
                ts=ts,
                candidate=instant,
                overflow_alarm=overflow_alarm,
                rate_warn=bool(rate_warn),
                floor_water=floor_flag_active,
                error=None,
                changed=True,
            )

        # Healthy path: confirm / clear dwell before changing status.
        dwell = self._dwell_required(self.status, instant)
        if instant == self.status:
            self._candidate = instant
            self._candidate_since = ts
            return self._result(
                ts=ts,
                candidate=instant,
                overflow_alarm=False,
                rate_warn=bool(rate_warn),
                floor_water=floor_flag_active,
                error=None,
                changed=False,
            )

        if instant != self._candidate:
            self._candidate = instant
            self._candidate_since = ts
            return self._result(
                ts=ts,
                candidate=instant,
                overflow_alarm=False,
                rate_warn=bool(rate_warn),
                floor_water=floor_flag_active,
                error=None,
                changed=False,
            )

        if (ts - self._candidate_since) < dwell:
            return self._result(
                ts=ts,
                candidate=instant,
                overflow_alarm=False,
                rate_warn=bool(rate_warn),
                floor_water=floor_flag_active,
                error=None,
                changed=False,
            )

        overflow_alarm = self._commit(instant, ts)
        return self._result(
            ts=ts,
            candidate=instant,
            overflow_alarm=overflow_alarm,
            rate_warn=bool(rate_warn),
            floor_water=floor_flag_active,
            error=None,
            changed=True,
        )

    def _dwell_required(self, current: str, target: str) -> float:
        """Entering alarms uses confirm_sec; clearing / de-escalating uses clear_sec."""
        entering_alarm = target in _ALARM_STATES and current not in _ALARM_STATES
        escalating = _severity(target) > _severity(current)
        if entering_alarm or (escalating and target in _ALARM_STATES):
            return self.confirm_sec
        if target in _ALARM_STATES and current in _ALARM_STATES:
            return self.confirm_sec
        # de-escalate or warn/normal transitions
        if _severity(target) < _severity(current):
            return self.clear_sec
        return self.confirm_sec

    def _instant_status(
        self,
        *,
        level_pct: Optional[float],
        confidence: Optional[float],
        calibration_ok: bool,
        rate_warn: bool,
        floor_water: bool,
    ) -> tuple[str, Optional[str]]:
        if not calibration_ok:
            return "calibration_lost", "calibration_lost"

        level_ok = level_pct is not None and _finite(level_pct)
        conf_ok = confidence is None or (
            _finite(confidence) and float(confidence) >= self.min_confidence
        )

        if not level_ok or not conf_ok:
            # Independent floor-water evidence may still escalate when enabled.
            if floor_water:
                return "alarm_overflow", "floor_water_without_level"
            return "unknown", "insufficient_measurement"

        level = float(level_pct)
        band = self._level_band(level)

        if floor_water:
            band = "alarm_overflow"
        elif rate_warn and band == "normal":
            band = "warn"

        return band, None

    def _level_band(self, level: float) -> str:
        h = self.hysteresis_pct
        overflow_enter = self.overflow_pct
        overflow_exit = self.overflow_pct - h
        warn_enter = self.warn_pct
        warn_exit = self.warn_pct - h
        low_enter = self.low_pct
        low_exit = self.low_pct + h

        # Hysteresis exits relative to the *confirmed* status.
        if self.status == "alarm_overflow":
            if level >= overflow_exit:
                return "alarm_overflow"
            if level >= warn_enter:
                return "warn"
            if level <= low_enter:
                return "alarm_low"
            return "normal"

        if self.status == "warn":
            if level >= overflow_enter:
                return "alarm_overflow"
            if level >= warn_exit:
                return "warn"
            if level <= low_enter:
                return "alarm_low"
            return "normal"

        if self.status == "alarm_low":
            if level <= low_exit:
                return "alarm_low"
            if level >= overflow_enter:
                return "alarm_overflow"
            if level >= warn_enter:
                return "warn"
            return "normal"

        # normal / post-recovery entry thresholds
        if level >= overflow_enter:
            return "alarm_overflow"
        if level >= warn_enter:
            return "warn"
        if level <= low_enter:
            return "alarm_low"
        return "normal"

    def _commit(self, status: str, ts: float) -> bool:
        overflow_alarm = False
        if status == "alarm_overflow":
            overflow_alarm = self._overflow_alarm_allowed(ts)
            if overflow_alarm:
                self.last_overflow_alarm_at = ts
        self._set_status(status, ts)
        self._candidate = status
        self._candidate_since = ts
        return overflow_alarm

    def _overflow_alarm_allowed(self, ts: float) -> bool:
        if self.status == "alarm_overflow":
            # Already in alarm — no re-fire edge.
            return False
        if self.last_overflow_alarm_at is None:
            return True
        return (ts - self.last_overflow_alarm_at) >= self.cooldown_sec

    def _set_status(self, status: str, ts: float) -> bool:
        if status == self.status:
            return False
        self.status = status
        self.status_since = ts
        self.last_status_change = ts
        self._candidate = status
        self._candidate_since = ts
        return True

    def _cooldown_remaining(self, ts: float) -> float:
        if self.last_overflow_alarm_at is None:
            return 0.0
        left = self.cooldown_sec - (ts - self.last_overflow_alarm_at)
        return max(0.0, float(left))

    def _result(
        self,
        *,
        ts: float,
        candidate: str,
        overflow_alarm: bool,
        rate_warn: bool,
        floor_water: bool,
        error: Optional[str],
        changed: bool,
    ) -> RuleResult:
        del changed  # reserved for callers/logging
        # Hard invariant: unknown never fires overflow alarm.
        if self.status == "unknown" or candidate == "unknown":
            overflow_alarm = False
        if self.status == "calibration_lost":
            overflow_alarm = False
        return RuleResult(
            status=self.status,
            overflow_alarm=overflow_alarm,
            candidate=candidate,
            rate_warn=rate_warn,
            floor_water=floor_water,
            status_since=self.status_since,
            last_status_change=self.last_status_change,
            last_overflow_alarm_at=self.last_overflow_alarm_at,
            cooldown_remaining_sec=self._cooldown_remaining(ts),
            error=error,
        )


def _finite(value: float) -> bool:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return False
    return v == v and v not in (float("inf"), float("-inf"))


def _severity(status: str) -> int:
    order = {
        "normal": 0,
        "warn": 1,
        "alarm_low": 2,
        "alarm_overflow": 3,
        "unknown": 4,
        "calibration_lost": 5,
    }
    return order.get(status, 0)
