"""Unit tests for overflow water_level event emission (T-408).

Runnable without pytest:
``python -c "import tests.test_overflow_events as t; t.main()"``
"""

from __future__ import annotations

import gc
import shutil
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import numpy as np
import yaml

from src.alerts.event_logger import EventLogger
from src.vision.overflow_events import (
    EVENT_TYPE,
    OverflowEventState,
    build_overflow_event,
    emit_overflow_event,
    events_config_from_yaml,
    next_event_id,
    should_emit_overflow_event,
)

ROOT = Path(__file__).resolve().parents[1]


def _cfg() -> dict:
    return yaml.safe_load((ROOT / "configs" / "overflow.yaml").read_text(encoding="utf-8"))


def _calib(width: int = 160, height: int = 120) -> dict:
    return {
        "schema_version": "1.0",
        "camera_id": "wwtp-camera-01",
        "image_size": {"width": width, "height": height},
        "overflow_line": [[0.10, 0.25], [0.90, 0.25]],
        "warn_line": [[0.10, 0.38], [0.90, 0.38]],
        "low_line": [[0.10, 0.82], [0.90, 0.82]],
        "measurement_strips": [],
    }


def _frame(h: int = 120, w: int = 160) -> np.ndarray:
    img = np.full((h, w, 3), (60, 80, 50), dtype=np.uint8)
    img[70:, :] = (100, 70, 40)
    return img


def _result(status: str = "warn", level_pct: float = 73.4) -> dict:
    return {
        "level_pct": level_pct,
        "rate": 1.8,
        "confidence": 0.91,
        "status": status,
    }


def test_events_config_reads_cooldown_from_yaml() -> None:
    cfg = events_config_from_yaml(_cfg())
    assert cfg["cooldown_sec"] == 60.0
    assert "evidence" in cfg["evidence_dir"]


def test_build_overflow_event_matches_spec_schema() -> None:
    event = build_overflow_event(
        event_id="overflow-20261204-000001",
        source="wwtp-camera-01",
        result=_result(),
        evidence_path="data/overflow/evidence/overflow-20261204-000001.jpg",
        timestamp="2026-12-04T13:53:00+07:00",
    )
    assert event["event_id"] == "overflow-20261204-000001"
    assert event["source"] == "wwtp-camera-01"
    assert event["event_type"] == EVENT_TYPE == "water_level"
    assert event["timestamp"] == "2026-12-04T13:53:00+07:00"
    assert event["result"]["level_pct"] == 73.4
    assert event["result"]["rate"] == 1.8
    assert event["result"]["confidence"] == 0.91
    assert event["result"]["status"] == "warn"
    assert event["evidence_path"].endswith(".jpg")


def test_next_event_id_format() -> None:
    eid = next_event_id(when=datetime(2026, 12, 4, 13, 53, 0), sequence=1)
    assert eid == "overflow-20261204-000001"


def test_cooldown_suppresses_same_severity() -> None:
    assert should_emit_overflow_event("warn", now=100.0, cooldown_sec=60.0)
    assert not should_emit_overflow_event(
        "warn",
        now=130.0,
        cooldown_sec=60.0,
        last_event_ts=100.0,
        last_event_status="warn",
    )
    assert should_emit_overflow_event(
        "warn",
        now=160.0,
        cooldown_sec=60.0,
        last_event_ts=100.0,
        last_event_status="warn",
    )


def test_escalation_bypasses_cooldown() -> None:
    assert should_emit_overflow_event(
        "alarm_overflow",
        now=110.0,
        cooldown_sec=60.0,
        last_event_ts=100.0,
        last_event_status="warn",
    )


def test_unknown_and_normal_never_emit() -> None:
    assert not should_emit_overflow_event("unknown", now=1.0)
    assert not should_emit_overflow_event("normal", now=1.0)


def test_emit_writes_evidence_and_sqlite() -> None:
    tmp_path = Path(tempfile.mkdtemp(prefix=f"iris_overflow_events_{uuid.uuid4().hex}_"))
    logger = None
    try:
        logger = EventLogger(
            log_dir=tmp_path / "events",
            retention_days=7,
            save_snapshots=True,
        )
        state = OverflowEventState()
        evidence_dir = tmp_path / "evidence"
        event = emit_overflow_event(
            frame=_frame(),
            calibration=_calib(),
            result=_result("alarm_overflow", 95.0),
            source="wwtp-camera-01",
            state=state,
            cooldown_sec=60.0,
            evidence_dir=evidence_dir,
            project_root=tmp_path,
            event_logger=logger,
            camera_name="Cam bể",
            now=1_000.0,
            when=datetime(2026, 12, 4, 14, 0, 0),
        )
        assert event is not None
        assert event["event_type"] == "water_level"
        assert event["source"] == "wwtp-camera-01"
        assert Path(event["evidence_path"]).is_file() or (
            tmp_path / event["evidence_path"]
        ).is_file()
        # absolute evidence_dir → absolute path stored
        assert Path(event["evidence_path"]).is_file()

        # cooldown blocks second emit
        blocked = emit_overflow_event(
            frame=_frame(),
            calibration=_calib(),
            result=_result("alarm_overflow", 96.0),
            source="wwtp-camera-01",
            state=state,
            cooldown_sec=60.0,
            evidence_dir=evidence_dir,
            project_root=tmp_path,
            event_logger=logger,
            now=1_010.0,
        )
        assert blocked is None

        recent = logger.get_recent_events(limit=10)
        water = [e for e in recent if e.get("event_type") == "water_level"]
        assert len(water) == 1
        assert water[0]["camera_id"] == "wwtp-camera-01"
        assert water[0]["evidence"]["status"] == "alarm_overflow"
        assert water[0]["evidence"]["evidence_path"] == event["evidence_path"]
    finally:
        # Release SQLite (+ WAL) so Windows can delete the unique temp DB.
        if logger is not None:
            try:
                logger._conn.close()
            except Exception:
                pass
            try:
                logger._conn = None  # type: ignore[assignment]
            except Exception:
                pass
        gc.collect()
        shutil.rmtree(tmp_path, ignore_errors=True)


def main() -> None:
    tests = [
        test_events_config_reads_cooldown_from_yaml,
        test_build_overflow_event_matches_spec_schema,
        test_next_event_id_format,
        test_cooldown_suppresses_same_severity,
        test_escalation_bypasses_cooldown,
        test_unknown_and_normal_never_emit,
        test_emit_writes_evidence_and_sqlite,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"FAIL {fn.__name__}: {exc}")
    print(f"RESULT {len(tests) - failed}/{len(tests)}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
