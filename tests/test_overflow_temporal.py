"""Unit tests for temporal water-level smoothing and rate."""

from pathlib import Path

import yaml

from src.vision.overflow_temporal import (
    LevelSample,
    TemporalLevelFilter,
    median_smooth,
    reject_outliers,
    rise_fall_rate_pct_per_min,
    temporal_config_from_yaml,
)


ROOT = Path(__file__).resolve().parents[1]


def test_config_reads_timing_smooth_window_and_rate() -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
    keys = temporal_config_from_yaml(cfg)
    assert keys["smooth_window"] == cfg["timing"]["smooth_window"]
    assert keys["window_sec"] == cfg["rate"]["window_sec"]
    assert keys["warn_pct_per_min"] == cfg["rate"]["warn_pct_per_min"]


def test_median_window_smooths_noise() -> None:
    values = [50.0, 51.0, 49.5, 50.5, 50.0]
    assert abs(median_smooth(values) - 50.0) < 0.6


def test_outlier_reject_wave_foam_spike() -> None:
    values = [40.0, 41.0, 40.5, 90.0, 40.2]  # foam/wave spike at 90
    kept, n_rej = reject_outliers(values, mad_k=3.0, abs_pct=12.0)
    assert n_rej >= 1
    assert 90.0 not in kept
    assert abs(median_smooth(values) - 40.5) < 1.0


def test_filter_holds_level_on_spike() -> None:
    filt = TemporalLevelFilter(smooth_window=5, rate_window_sec=30.0, warn_pct_per_min=5.0)
    for i, level in enumerate([50.0, 50.2, 49.8, 50.1]):
        out = filt.update(level, timestamp=float(i))
        assert out.accepted
        assert out.error is None
    spiked = filt.update(85.0, timestamp=4.0)
    assert spiked.accepted is False
    assert spiked.error == "outlier_rejected"
    assert spiked.level_pct is not None
    assert abs(spiked.level_pct - 50.0) < 2.0


def test_rise_fall_rate_pct_per_min() -> None:
    # +10 pct over 60 s → +10 pct/min
    samples = [
        LevelSample(0.0, 40.0),
        LevelSample(30.0, 45.0),
        LevelSample(60.0, 50.0),
    ]
    rate = rise_fall_rate_pct_per_min(samples, window_sec=60.0)
    assert rate is not None
    assert abs(rate - 10.0) < 1e-6


def test_rate_warn_from_config_threshold() -> None:
    cfg = {"timing": {"smooth_window": 3}, "rate": {"window_sec": 60.0, "warn_pct_per_min": 5.0}}
    filt = TemporalLevelFilter.from_config(cfg)
    # Rise 6 pct in 60 s → 6 pct/min >= warn
    assert filt.update(40.0, 0.0).rate_warn is False
    mid = filt.update(43.0, 30.0)
    assert mid.rate_pct_per_min is not None
    end = filt.update(46.0, 60.0)
    assert end.rate_pct_per_min is not None
    assert abs(end.rate_pct_per_min - 6.0) < 0.5
    assert end.rate_warn is True


def test_invalid_sample_never_reports_normal_level_invented() -> None:
    filt = TemporalLevelFilter(smooth_window=3)
    filt.update(55.0, 0.0)
    bad = filt.update(None, 1.0)
    assert bad.accepted is False
    assert bad.error == "invalid_sample"
    assert bad.level_pct == 55.0  # last good; not a fabricated "normal" status
