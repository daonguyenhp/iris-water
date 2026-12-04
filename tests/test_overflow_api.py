"""API contract tests for overflow routes (T-409).

Runnable without pytest: ``python -c "import tests.test_overflow_api as t; t.main()"``
Uses FastAPI TestClient when fastapi is available.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _require_fastapi():
    try:
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("fastapi not available") from exc
    return FastAPI, TestClient


def _valid_calib(**overrides):
    data = {
        "schema_version": "1.0",
        "camera_id": "api-test-cam",
        "image_size": {"width": 40, "height": 100},
        "overflow_line": [[0.0, 0.10], [1.0, 0.10]],
        "warn_line": [[0.0, 0.30], [1.0, 0.30]],
        "low_line": [[0.0, 0.90], [1.0, 0.90]],
        "measurement_strips": [
            {
                "id": "strip-1",
                "roi": [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]],
                "top_pct": 100,
                "bottom_pct": 0,
            }
        ],
        "floor_roi": None,
        "reference": {
            "image_path": "data/overflow/reference.jpg",
            "orb_descriptors_path": None,
        },
    }
    data.update(overrides)
    return data


def _strip_jpeg_bytes(waterline_y: int = 50) -> bytes:
    import cv2

    image = np.full((100, 40, 3), 210, dtype=np.uint8)
    image[waterline_y:, :] = (50, 70, 90)
    ok, buf = cv2.imencode(".jpg", image)
    assert ok
    return buf.tobytes()


class _RestoringClient:
    """TestClient wrapper that restores calibration-dir patch on context exit."""

    def __init__(self, client, restore):
        self._client = client
        self._restore = restore

    def __enter__(self):
        return self._client.__enter__()

    def __exit__(self, exc_type, exc, tb):
        try:
            return self._client.__exit__(exc_type, exc, tb)
        finally:
            self._restore()

    def __getattr__(self, name):
        return getattr(self._client, name)


def _make_client(store: Path):
    FastAPI, TestClient = _require_fastapi()
    from src.api.overflow_routes import router
    from src.vision import overflow_calibration as oc
    from src.vision.overflow_monitor import overflow_monitor

    # Isolate calibration store for this process; always restore on client exit.
    _orig_resolve = oc.resolve_calibrations_dir
    oc.resolve_calibrations_dir = lambda cfg=None, root=None: store  # type: ignore

    def _restore() -> None:
        oc.resolve_calibrations_dir = _orig_resolve

    overflow_monitor.stop()
    overflow_monitor.set_enabled(True)
    overflow_monitor.set_log_event(True)
    overflow_monitor.set_camera_id(None)
    overflow_monitor.set_calibration(None)
    overflow_monitor.reset_source()

    app = FastAPI()
    app.include_router(router)
    return _RestoringClient(TestClient(app), _restore), overflow_monitor


def test_status_and_monitor_control() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp) / "calibrations"
        store.mkdir()
        client, _mon = _make_client(store)
        with client:
            r = client.get("/api/vision/overflow/status")
            assert r.status_code == 200
            body = r.json()
            assert body["ok"] is True
            assert "monitor" in body
            assert "calibration_available" in body

            r2 = client.post(
                "/api/vision/overflow/monitor",
                json={
                    "enabled": False,
                    "log_event": False,
                    "camera_id": "api-test-cam",
                },
            )
            assert r2.status_code == 200
            snap = r2.json()
            assert snap["enabled"] is False
            assert snap["log_event"] is False
            assert snap["camera_id"] == "api-test-cam"

            r3 = client.post(
                "/api/vision/overflow/monitor",
                json={"enabled": True, "reset_source": True},
            )
            assert r3.status_code == 200
            assert r3.json()["enabled"] is True


def test_calibration_validation_and_roundtrip() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp) / "calibrations"
        store.mkdir()
        client, _mon = _make_client(store)
        with client:
            bad = _valid_calib(
                overflow_line=[[0.1, 0.5], [0.9, 0.5]],
                warn_line=[[0.1, 0.5], [0.9, 0.5]],
                low_line=[[0.1, 0.5], [0.9, 0.5]],
            )
            r_bad = client.post("/api/vision/overflow/calibration", json=bad)
            assert r_bad.status_code == 400
            detail = r_bad.json()["detail"]
            assert isinstance(detail, dict)
            assert detail["error"] == "invalid_geometry_zero_span"
            assert "normal" not in detail["error"].lower()

            good = _valid_calib()
            r_ok = client.post("/api/vision/overflow/calibration", json=good)
            assert r_ok.status_code == 200
            assert r_ok.json()["ok"] is True
            assert (store / "api-test-cam.json").is_file()

            r_get = client.get(
                "/api/vision/overflow/calibration",
                params={"camera_id": "api-test-cam"},
            )
            assert r_get.status_code == 200
            assert r_get.json()["calibration"]["camera_id"] == "api-test-cam"

            r_miss = client.get(
                "/api/vision/overflow/calibration",
                params={"camera_id": "no-such-cam"},
            )
            assert r_miss.status_code == 404
            assert r_miss.json()["detail"]["error"] == "calibration_not_found"


def test_image_analyze_and_overlay() -> None:
    import cv2

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        store = tmp_path / "calibrations"
        store.mkdir()
        client, mon = _make_client(store)
        with client:
            ref = tmp_path / "reference.jpg"
            ref_img = np.full((100, 40, 3), 180, dtype=np.uint8)
            cv2.imwrite(str(ref), ref_img)

            calib = _valid_calib(
                reference={"image_path": str(ref), "orb_descriptors_path": None},
            )
            assert (
                client.post("/api/vision/overflow/calibration", json=calib).status_code
                == 200
            )
            mon.set_calibration(calib, reference_bgr=ref_img)

            files = {"file": ("frame.jpg", _strip_jpeg_bytes(50), "image/jpeg")}
            r = client.post("/api/vision/overflow/image", files=files)
            assert r.status_code == 200
            payload = r.json()
            assert payload["status"] in {
                "normal",
                "warn",
                "alarm_overflow",
                "alarm_low",
                "unknown",
                "calibration_lost",
            }
            if payload.get("error"):
                assert payload["status"] != "normal"

            r_overlay = client.get("/api/vision/overflow/overlay")
            assert r_overlay.status_code in (200, 404)
            if r_overlay.status_code == 404:
                assert r_overlay.json()["detail"]["error"] == "overlay_not_found"

            r403 = client.get(
                "/api/vision/overflow/overlay",
                params={"path": str(ROOT / "configs" / "overflow.yaml")},
            )
            assert r403.status_code == 403
            assert r403.json()["detail"]["error"] == "path_not_allowed"


def test_image_rejects_bad_suffix() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        store = Path(tmp) / "calibrations"
        store.mkdir()
        client, _mon = _make_client(store)
        with client:
            files = {"file": ("notes.txt", b"not-an-image", "text/plain")}
            r = client.post("/api/vision/overflow/image", files=files)
            assert r.status_code == 400
            assert r.json()["detail"]["error"] == "unsupported_image_type"


def test_persist_cb_emits_water_level_event() -> None:
    """T-408b: factory persist_cb → emit_overflow_event + EventLogger."""
    import copy
    import gc
    import shutil
    import time
    import uuid

    from src.alerts.event_logger import EventLogger
    from src.api import overflow_routes as oroutes

    # Unique per-run paths so Windows never fights a locked shared events.db.
    tmp_path = Path(tempfile.mkdtemp(prefix=f"iris_overflow_persist_{uuid.uuid4().hex}_"))
    logger = None
    mon = oroutes._monitor()
    orig_load_cfg = oroutes._load_overflow_cfg
    try:
        cfg = copy.deepcopy(orig_load_cfg())
        cfg.setdefault("paths", {})["evidence_dir"] = str(tmp_path / "evidence")
        oroutes._load_overflow_cfg = lambda: cfg  # type: ignore[assignment]

        logger = EventLogger(
            log_dir=tmp_path / "events",
            retention_days=7,
            save_snapshots=True,
        )
        mon.stop()
        mon.set_calibration(_valid_calib())
        state = oroutes._event_state()
        state.reset()

        cb = oroutes.make_overflow_persist_cb(
            logger, get_camera_name=lambda: "Cam test"
        )
        # ensure_overflow_monitor_started wires the same factory when event_logger set
        started = oroutes.ensure_overflow_monitor_started(
            get_frame=lambda: None,
            event_logger=logger,
        )
        assert started._persist_cb is not None

        frame = np.full((100, 40, 3), 128, dtype=np.uint8)
        payload = {
            "level_pct": 92.0,
            "rate": 0.2,
            "confidence": 0.88,
            "status": "alarm_overflow",
            "camera_id": "api-test-cam",
            "waterline_y": 12.0,
        }
        cb(payload, frame, True)

        # EventLogger ids are second-granularity; sleep so warn does not REPLACE alarm.
        time.sleep(1.05)
        state.reset()
        cb({**payload, "status": "warn", "level_pct": 70.0}, frame, True)

        recent = logger.get_recent_events(limit=10)
        water = [e for e in recent if e.get("event_type") == "water_level"]
        assert len(water) >= 2
        statuses = {e["evidence"]["status"] for e in water}
        assert "alarm_overflow" in statuses
        assert "warn" in statuses
    finally:
        mon.stop()
        if mon._thread is not None:
            mon._thread.join(timeout=2.0)
        oroutes._load_overflow_cfg = orig_load_cfg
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
        test_status_and_monitor_control,
        test_calibration_validation_and_roundtrip,
        test_image_analyze_and_overlay,
        test_image_rejects_bad_suffix,
        test_persist_cb_emits_water_level_event,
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
