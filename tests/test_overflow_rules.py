"""Unit tests for overflow rule engine (hysteresis + confirm)."""

from pathlib import Path

import yaml

from src.vision.overflow_rules import OverflowRuleEngine, rules_config_from_yaml


ROOT = Path(__file__).resolve().parents[1]


def _engine(**kwargs) -> OverflowRuleEngine:
    defaults = dict(
        overflow_pct=90.0,
        warn_pct=75.0,
        low_pct=10.0,
        hysteresis_pct=3.0,
        confirm_sec=2.0,
        clear_sec=3.0,
        cooldown_sec=60.0,
        min_confidence=0.60,
        initial_status="normal",
        initial_time=0.0,
    )
    defaults.update(kwargs)
    return OverflowRuleEngine(**defaults)


def test_config_reads_hysteresis_confirm_cooldown() -> None:
    cfg = yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))
    keys = rules_config_from_yaml(cfg)
    assert keys["hysteresis_pct"] == cfg["hysteresis"]["level_pct"]
    assert keys["cooldown_sec"] == cfg["timing"]["cooldown_sec"]
    expected_confirm = cfg["timing"]["confirm_frames"] * cfg["timing"]["interval_sec"]
    assert abs(keys["confirm_sec"] - expected_confirm) < 1e-9


def test_hysteresis_holds_overflow_until_exit_band() -> None:
    eng = _engine(confirm_sec=0.5, clear_sec=0.5)
    # Enter overflow
    assert eng.update(timestamp=0.0, level_pct=91.0, confidence=0.9).status == "normal"
    out = eng.update(timestamp=0.6, level_pct=91.0, confidence=0.9)
    assert out.status == "alarm_overflow"
    assert out.overflow_alarm is True

    # Still inside hysteresis (90 - 3 = 87)
    hold = eng.update(timestamp=1.2, level_pct=88.0, confidence=0.9)
    assert hold.status == "alarm_overflow"
    assert hold.candidate == "alarm_overflow"

    # Below exit band → candidate leaves overflow
    leave = eng.update(timestamp=1.3, level_pct=86.0, confidence=0.9)
    assert leave.candidate == "warn"
    assert leave.status == "alarm_overflow"  # not yet cleared
    cleared = eng.update(timestamp=1.9, level_pct=86.0, confidence=0.9)
    assert cleared.status == "warn"


def test_confirm_sec_required_before_alarm_overflow() -> None:
    eng = _engine(confirm_sec=2.0)
    r0 = eng.update(timestamp=0.0, level_pct=95.0, confidence=0.95)
    assert r0.status == "normal"
    assert r0.candidate == "alarm_overflow"
    assert r0.overflow_alarm is False

    r1 = eng.update(timestamp=1.0, level_pct=95.0, confidence=0.95)
    assert r1.status == "normal"
    assert r1.overflow_alarm is False

    r2 = eng.update(timestamp=2.0, level_pct=95.0, confidence=0.95)
    assert r2.status == "alarm_overflow"
    assert r2.overflow_alarm is True


def test_unknown_never_fires_overflow_and_no_instant_normal() -> None:
    eng = _engine(initial_status="unknown", confirm_sec=1.0)
    bad = eng.update(timestamp=0.0, level_pct=None, confidence=0.9)
    assert bad.status == "unknown"
    assert bad.overflow_alarm is False

    # High level while still recovering must not skip to normal instantly
    mid = eng.update(timestamp=0.2, level_pct=50.0, confidence=0.9)
    assert mid.status == "unknown"
    assert mid.overflow_alarm is False

    ok = eng.update(timestamp=1.3, level_pct=50.0, confidence=0.9)
    assert ok.status == "normal"


def test_calibration_lost_blocks_normal_without_recovery() -> None:
    eng = _engine(initial_status="normal", confirm_sec=1.0)
    lost = eng.update(timestamp=0.0, level_pct=50.0, confidence=0.9, calibration_ok=False)
    assert lost.status == "calibration_lost"
    assert lost.overflow_alarm is False

    too_soon = eng.update(timestamp=0.5, level_pct=50.0, confidence=0.9, calibration_ok=True)
    assert too_soon.status == "calibration_lost"

    recovered = eng.update(timestamp=1.6, level_pct=50.0, confidence=0.9, calibration_ok=True)
    assert recovered.status == "normal"


def test_rise_rate_warn_elevates_normal() -> None:
    eng = _engine(confirm_sec=0.5)
    eng.update(timestamp=0.0, level_pct=40.0, confidence=0.9, rate_warn=True)
    out = eng.update(timestamp=0.6, level_pct=40.0, confidence=0.9, rate_warn=True)
    assert out.status == "warn"
    assert out.rate_warn is True


def test_cooldown_suppresses_overflow_alarm_reentry() -> None:
    eng = _engine(confirm_sec=0.5, clear_sec=0.5, cooldown_sec=10.0)
    eng.update(timestamp=0.0, level_pct=95.0, confidence=0.9)
    first = eng.update(timestamp=0.6, level_pct=95.0, confidence=0.9)
    assert first.overflow_alarm is True

    # Clear then re-enter within cooldown
    eng.update(timestamp=1.2, level_pct=50.0, confidence=0.9)
    eng.update(timestamp=1.8, level_pct=50.0, confidence=0.9)
    assert eng.status == "normal"

    eng.update(timestamp=2.0, level_pct=95.0, confidence=0.9)
    second = eng.update(timestamp=2.6, level_pct=95.0, confidence=0.9)
    assert second.status == "alarm_overflow"
    assert second.overflow_alarm is False
    assert second.cooldown_remaining_sec > 0


def test_floor_water_optional_flag() -> None:
    eng = _engine(confirm_sec=0.5, floor_water_enabled=True)
    eng.update(timestamp=0.0, level_pct=40.0, confidence=0.9, floor_water=True)
    out = eng.update(timestamp=0.6, level_pct=40.0, confidence=0.9, floor_water=True)
    assert out.status == "alarm_overflow"
    assert out.floor_water is True
