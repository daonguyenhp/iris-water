"""REST endpoints for overflow / water-level monitoring (SPEC + foam route style).

Paths live under ``/api/vision/overflow/*`` to match foam's ``/api/vision/foam/*``.
"""

from __future__ import annotations

import base64
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from src.utils.config import get_project_root, load_config

router = APIRouter(prefix="/api/vision/overflow", tags=["overflow"])

_IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# overflow-: shared cooldown/sequence for monitor → SQLite emit path (lazy-filled)
_overflow_event_state: Any = None


class OverflowMonitorRequest(BaseModel):
    enabled: Optional[bool] = None
    log_event: Optional[bool] = None
    camera_id: Optional[str] = None
    reset_source: bool = False


def _structured_error(
    status_code: int,
    code: str,
    message: str,
) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": code, "message": message},
    )


def _load_overflow_cfg() -> Dict[str, Any]:
    try:
        return load_config("overflow.yaml") or {}
    except Exception:
        return {}


def _monitor():
    from src.vision.overflow_monitor import overflow_monitor

    return overflow_monitor


def _event_state() -> Any:
    """Lazy OverflowEventState so importing routes does not pull cv2."""
    global _overflow_event_state
    if _overflow_event_state is None:
        from src.vision.overflow_events import OverflowEventState

        _overflow_event_state = OverflowEventState()
    return _overflow_event_state


def make_overflow_persist_cb(
    event_logger: Any,
    *,
    get_camera_name: Optional[Callable[[], Optional[str]]] = None,
) -> Callable[[Dict[str, Any], Optional[Any], bool], None]:
    """overflow-: foam-style persist_cb → ``emit_overflow_event`` + EventLogger."""
    from src.vision.overflow_events import (
        emit_overflow_event,
        events_config_from_yaml,
    )

    state = _event_state()

    def persist_cb(
        payload: Dict[str, Any],
        frame: Optional[Any],
        create_event: bool,
    ) -> None:
        if not create_event or frame is None:
            return
        mon = _monitor()
        calib = mon.get_calibration()
        if not calib:
            return
        cfg = events_config_from_yaml(_load_overflow_cfg())
        source = str(
            payload.get("camera_id") or calib.get("camera_id") or "overflow"
        )
        camera_name = get_camera_name() if get_camera_name is not None else None
        emit_overflow_event(
            frame=frame,
            calibration=calib,
            result={
                "level_pct": payload.get("level_pct"),
                "rate": payload.get("rate"),
                "confidence": payload.get("confidence"),
                "status": payload.get("status"),
            },
            source=source,
            state=state,
            cooldown_sec=float(cfg["cooldown_sec"]),
            evidence_dir=cfg["evidence_dir"],
            project_root=get_project_root(),
            event_logger=event_logger,
            camera_name=camera_name,
            waterline_y=payload.get("waterline_y"),
        )

    return persist_cb


def ensure_overflow_monitor_started(
    *,
    get_frame: Callable[[], Optional[Any]],
    persist_cb: Optional[
        Callable[[Dict[str, Any], Optional[Any], bool], None]
    ] = None,
    event_logger: Any = None,
    get_camera_name: Optional[Callable[[], Optional[str]]] = None,
    camera_id: Optional[str] = None,
) -> Any:
    """Idempotent: wire + start overflow monitor (safe to call from server startup)."""
    mon = _monitor()
    # overflow-: default persist → emit_overflow_event when EventLogger provided
    cb = persist_cb
    if cb is None and event_logger is not None:
        cb = make_overflow_persist_cb(
            event_logger, get_camera_name=get_camera_name
        )
    mon.configure(get_frame=get_frame, persist_cb=cb, camera_id=camera_id)
    mon.start()
    return mon


def _overlays_root() -> Path:
    return (get_project_root() / "data" / "overflow" / "overlays").resolve()


def _status_payload() -> Dict[str, Any]:
    mon = _monitor()
    snap = mon.snapshot()
    cfg = _load_overflow_cfg()
    camera_id = snap.get("camera_id")
    calib_available = bool(snap.get("calibration_loaded"))
    if camera_id and not calib_available:
        from src.vision.overflow_calibration import (
            CalibrationError,
            load_calibration,
        )

        try:
            load_calibration(str(camera_id), cfg=cfg, root=get_project_root())
            calib_available = True
        except CalibrationError:
            calib_available = False
        except Exception:
            calib_available = False

    return {
        "ok": True,
        "monitor": snap,
        "calibration_available": calib_available,
        "health": (snap.get("last") or {}).get("health"),
        "last_result": snap.get("last"),
    }


@router.get("/status")
def overflow_monitor_status() -> Dict[str, Any]:
    """Latest result, monitor health, and calibration availability."""
    try:
        return _status_payload()
    except Exception as exc:  # noqa: BLE001
        raise _structured_error(500, "status_failed", str(exc)) from exc


@router.get("/calibration")
def get_overflow_calibration(
    camera_id: Optional[str] = Query(None, description="Camera id; default from monitor"),
) -> Dict[str, Any]:
    """Return current SPEC calibration for a camera."""
    from src.vision.overflow_calibration import CalibrationError, load_calibration

    mon = _monitor()
    cid = (camera_id or mon.snapshot().get("camera_id") or "").strip()
    if not cid:
        raise _structured_error(
            400,
            "missing_camera_id",
            "Provide camera_id query param or set monitor camera_id first",
        )
    try:
        calib = load_calibration(cid, cfg=_load_overflow_cfg(), root=get_project_root())
    except CalibrationError as exc:
        status = 404 if exc.code == "calibration_not_found" else 400
        raise _structured_error(status, exc.code, exc.message) from exc
    return {"ok": True, "calibration": calib.to_dict()}


@router.post("/calibration")
def post_overflow_calibration(body: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and atomically replace calibration JSON."""
    from src.vision.overflow_calibration import (
        CalibrationError,
        parse_calibration,
        save_calibration,
    )

    try:
        record = parse_calibration(body)
        path = save_calibration(
            record,
            cfg=_load_overflow_cfg(),
            root=get_project_root(),
        )
    except CalibrationError as exc:
        raise _structured_error(400, exc.code, exc.message) from exc
    except OSError as exc:
        raise _structured_error(500, "calibration_save_failed", str(exc)) from exc

    # Keep live monitor in sync when camera matches.
    mon = _monitor()
    try:
        mon.set_calibration(record)
    except Exception:
        pass

    return {
        "ok": True,
        "path": str(path),
        "calibration": record.to_dict(),
    }


@router.post("/monitor")
def overflow_monitor_control(req: OverflowMonitorRequest) -> Dict[str, Any]:
    """Enable/disable monitoring and event logging (foam-style)."""
    mon = _monitor()
    if req.camera_id is not None:
        mon.set_camera_id(req.camera_id.strip() or None)
    if req.enabled is not None:
        mon.set_enabled(req.enabled)
    if req.log_event is not None:
        mon.set_log_event(req.log_event)
    if req.reset_source:
        mon.reset_source()
    return mon.snapshot()


@router.post("/image")
async def analyze_overflow_image(
    file: UploadFile = File(...),
    camera_id: Optional[str] = Form(None),
    log_event: bool = Form(False),
) -> Dict[str, Any]:
    """Upload one image, run overflow pipeline, return runtime result."""
    suffix = Path(file.filename or "frame.jpg").suffix.lower() or ".jpg"
    if suffix not in _IMAGE_SUFFIXES:
        raise _structured_error(
            400,
            "unsupported_image_type",
            "Supported: jpg, jpeg, png, bmp, webp",
        )

    mon = _monitor()
    if camera_id and camera_id.strip():
        mon.set_camera_id(camera_id.strip())

    tmp_dir = Path(tempfile.mkdtemp(prefix="iris_overflow_img_"))
    tmp_path = tmp_dir / f"upload_{uuid.uuid4().hex}{suffix}"
    try:
        with open(tmp_path, "wb") as out:
            shutil.copyfileobj(file.file, out)

        import cv2
        import numpy as np

        data = np.fromfile(str(tmp_path), dtype=np.uint8)
        if data.size == 0:
            raise _structured_error(400, "empty_image", "Uploaded file is empty")
        frame = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if frame is None:
            raise _structured_error(400, "invalid_image", "Cannot decode image bytes")

        payload = mon.analyze_frame(frame, persist=bool(log_event))
        payload = dict(payload)
        payload["filename"] = file.filename
        payload["ok"] = payload.get("error") is None and payload.get("status") not in (
            "unknown",
            "calibration_lost",
        )

        preview_b64 = None
        overlay_path = payload.get("overlay_path")
        if overlay_path and Path(overlay_path).is_file():
            raw = Path(overlay_path).read_bytes()
            preview_b64 = "data:image/jpeg;base64," + base64.b64encode(raw).decode(
                "ascii"
            )
        payload["preview_data_url"] = preview_b64
        payload["elapsed_ms"] = payload.get("latency_ms")
        return payload
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        # Fail-safe: never invent a normal result on processing failure.
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "level_pct": None,
                "rate": None,
                "confidence": 0.0,
                "status": "unknown",
                "latency_ms": None,
                "error": str(exc),
                "detail": {"error": "analyze_failed", "message": str(exc)},
            },
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.get("/overlay")
def get_overflow_overlay(
    path: Optional[str] = Query(
        None,
        description="Optional overlay path under data/overflow/overlays",
    ),
) -> FileResponse:
    """Serve latest annotated JPEG; 404 when unavailable (path-traversal safe)."""
    root = _overlays_root()
    if path:
        target = Path(path)
        if not target.is_absolute():
            target = (get_project_root() / path).resolve()
        else:
            target = target.resolve()
    else:
        target = (root / "live_latest_overflow.jpg").resolve()

    if root not in target.parents and target != root:
        raise _structured_error(403, "path_not_allowed", "Path not under overlays root")
    if not target.is_file():
        raise _structured_error(404, "overlay_not_found", "Overlay not found")
    return FileResponse(str(target), media_type="image/jpeg")
