"""Temporal smoothing and rise/fall rate for water-level samples."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from typing import Any, Deque, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import math
import statistics


@dataclass(frozen=True)
class LevelSample:
    timestamp: float
    level_pct: float


@dataclass
class TemporalResult:
    level_pct: Optional[float]
    rate_pct_per_min: Optional[float]
    rate_warn: bool
    accepted: bool
    n_window: int
    n_rejected: int
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def temporal_config_from_yaml(cfg: Mapping[str, Any]) -> Dict[str, float]:
    """Read ``timing.smooth_window`` and ``rate.*`` from overflow.yaml."""
    timing = cfg.get("timing") or {}
    rate = cfg.get("rate") or {}
    return {
        "smooth_window": int(timing.get("smooth_window", 5)),
        "interval_sec": float(timing.get("interval_sec", 0.75)),
        "window_sec": float(rate.get("window_sec", 30.0)),
        "warn_pct_per_min": float(rate.get("warn_pct_per_min", 5.0)),
    }


def reject_outliers(
    values: Sequence[float],
    *,
    mad_k: float = 3.0,
    abs_pct: float = 12.0,
) -> Tuple[List[float], int]:
    """Drop wave/foam spikes via MAD and absolute distance from the median."""
    clean = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    if len(clean) <= 2:
        return clean, 0

    med = statistics.median(clean)
    deviations = [abs(v - med) for v in clean]
    mad = statistics.median(deviations)
    # MAD≈0 on flat series: still reject hard absolute spikes.
    threshold = max(float(abs_pct), float(mad_k) * (1.4826 * mad if mad > 1e-9 else 0.0))
    kept = [v for v in clean if abs(v - med) <= threshold]
    rejected = len(clean) - len(kept)
    if not kept:
        return [med], rejected
    return kept, rejected


def median_smooth(values: Sequence[float]) -> Optional[float]:
    kept, _ = reject_outliers(values)
    if not kept:
        return None
    return float(statistics.median(kept))


def rise_fall_rate_pct_per_min(
    samples: Sequence[LevelSample],
    *,
    window_sec: float,
) -> Optional[float]:
    """Percentage-points per minute over samples inside ``window_sec``."""
    if len(samples) < 2 or window_sec <= 0:
        return None
    newest = samples[-1]
    oldest_allowed = newest.timestamp - float(window_sec)
    windowed = [s for s in samples if s.timestamp >= oldest_allowed]
    if len(windowed) < 2:
        return None
    first, last = windowed[0], windowed[-1]
    dt_sec = last.timestamp - first.timestamp
    if dt_sec <= 1e-6:
        return 0.0
    return (last.level_pct - first.level_pct) * 60.0 / dt_sec


class TemporalLevelFilter:
    """Rolling median smoother with outlier reject and rate estimate."""

    def __init__(
        self,
        *,
        smooth_window: int = 5,
        rate_window_sec: float = 30.0,
        warn_pct_per_min: float = 5.0,
        mad_k: float = 3.0,
        abs_pct: float = 12.0,
        max_history: Optional[int] = None,
    ) -> None:
        self.smooth_window = max(1, int(smooth_window))
        self.rate_window_sec = float(rate_window_sec)
        self.warn_pct_per_min = float(warn_pct_per_min)
        self.mad_k = float(mad_k)
        self.abs_pct = float(abs_pct)
        history = max_history or max(self.smooth_window * 4, 64)
        self._raw: Deque[LevelSample] = deque(maxlen=int(history))
        self._accepted: Deque[LevelSample] = deque(maxlen=int(history))
        self._last_good: Optional[float] = None

    @classmethod
    def from_config(cls, cfg: Mapping[str, Any]) -> "TemporalLevelFilter":
        keys = temporal_config_from_yaml(cfg)
        return cls(
            smooth_window=int(keys["smooth_window"]),
            rate_window_sec=float(keys["window_sec"]),
            warn_pct_per_min=float(keys["warn_pct_per_min"]),
        )

    def reset(self) -> None:
        self._raw.clear()
        self._accepted.clear()
        self._last_good = None

    def update(self, level_pct: Optional[float], timestamp: float) -> TemporalResult:
        if level_pct is None or not math.isfinite(float(level_pct)):
            return TemporalResult(
                level_pct=self._last_good,
                rate_pct_per_min=self._rate(),
                rate_warn=self._rate_warn(self._rate()),
                accepted=False,
                n_window=len(self._raw),
                n_rejected=0,
                error="invalid_sample",
            )

        sample = LevelSample(timestamp=float(timestamp), level_pct=float(level_pct))
        self._raw.append(sample)

        window_vals = [s.level_pct for s in list(self._raw)[-self.smooth_window :]]
        kept, n_rejected = reject_outliers(
            window_vals, mad_k=self.mad_k, abs_pct=self.abs_pct
        )
        # Reject current sample if it was removed from the in-window set.
        med = float(statistics.median(window_vals))
        deviations = [abs(v - med) for v in window_vals]
        mad = statistics.median(deviations) if deviations else 0.0
        threshold = max(self.abs_pct, self.mad_k * (1.4826 * mad if mad > 1e-9 else 0.0))
        accepted = abs(sample.level_pct - med) <= threshold or len(window_vals) <= 2

        if not accepted:
            level = self._last_good if self._last_good is not None else float(statistics.median(kept))
            rate = self._rate()
            return TemporalResult(
                level_pct=level,
                rate_pct_per_min=rate,
                rate_warn=self._rate_warn(rate),
                accepted=False,
                n_window=len(window_vals),
                n_rejected=n_rejected,
                error="outlier_rejected",
            )

        smoothed = float(statistics.median(kept))
        self._last_good = smoothed
        self._accepted.append(sample)
        rate = self._rate()
        return TemporalResult(
            level_pct=smoothed,
            rate_pct_per_min=rate,
            rate_warn=self._rate_warn(rate),
            accepted=True,
            n_window=len(window_vals),
            n_rejected=n_rejected,
            error=None,
        )

    def _rate(self) -> Optional[float]:
        return rise_fall_rate_pct_per_min(list(self._accepted), window_sec=self.rate_window_sec)

    def _rate_warn(self, rate: Optional[float]) -> bool:
        if rate is None:
            return False
        return abs(rate) >= self.warn_pct_per_min


def smooth_series(
    samples: Iterable[Tuple[float, Optional[float]]],
    *,
    smooth_window: int = 5,
    rate_window_sec: float = 30.0,
    warn_pct_per_min: float = 5.0,
) -> List[TemporalResult]:
    """Convenience: run a filter over ``(timestamp, level_pct)`` pairs."""
    filt = TemporalLevelFilter(
        smooth_window=smooth_window,
        rate_window_sec=rate_window_sec,
        warn_pct_per_min=warn_pct_per_min,
    )
    return [filt.update(level, ts) for ts, level in samples]
