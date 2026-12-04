"""T-702 FIX — diagnose uvicorn death + in-process TestClient overflow smoke."""
from __future__ import annotations

import json
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

WT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(WT))

LOG = WT / "docs" / "overflow" / "logs" / "T-702.log"
ASSET = WT / "docs" / "overflow" / "media" / "overlay_normal.jpg"
if not ASSET.is_file():
    ASSET = next((WT / "datasets" / "overflow" / "synthetic" / "levels").glob("*.jpg"))

results: list[dict] = []
ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def rec(name: str, method: str, path: str, status, ok: bool, detail: str = "") -> None:
    results.append(
        {
            "name": name,
            "endpoint": f"{method} {path}",
            "http": status,
            "verdict": "OK" if ok else "FAIL",
            "detail": str(detail)[:500],
        }
    )


def write_log(extra_note: str = "") -> int:
    ok_n = sum(1 for x in results if x["verdict"] == "OK")
    fail_n = sum(1 for x in results if x["verdict"] == "FAIL")
    lines = [
        "T-702 FIX — uvicorn died diagnosis + TestClient smoke",
        f"Timestamp: {ts} UTC+7",
        f"Canonical root: {WT}",
        r"Python: Project-monitoring-model\.venv\Scripts\python.exe",
        "Mode: FastAPI TestClient in-process base_url=http://127.0.0.1:8000 (no port bind)",
        f"Asset: {ASSET}",
        "",
        "DIAGNOSIS (failed terminal 285281.txt):",
        "- Uvicorn DID start: Application startup complete; listening 127.0.0.1:8000.",
        "- Live HTTP already OK before death: status 200, calib 404/400 expected, monitor 200x2, image 200, overlay 200.",
        "- exit_code 4294967295 (= uint32 -1) = process killed externally after prior smoke (agent cleanup), NOT app crash.",
        "- No traceback/bind error. Post-death: no LISTEN on :8000 (TIME_WAIT only).",
        "",
        f"SUMMARY: {ok_n}/{len(results)} OK, {fail_n} FAIL",
        "",
    ]
    if extra_note:
        lines.append(extra_note)
        lines.append("")
    for x in results:
        lines.append(f"[{x['verdict']}] {x['name']}  {x['endpoint']}  HTTP={x['http']}")
        lines.append(f"  detail: {x['detail']}")
        lines.append("")
    LOG.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"LOG_WRITTEN={LOG}")
    return fail_n


def main() -> None:
    from fastapi.testclient import TestClient
    from src.api.server import app

    # Host + client must be loopback — auth rejects "testserver"/non-local client
    client = TestClient(
        app,
        base_url="http://127.0.0.1:8000",
        client=("127.0.0.1", 50000),
    )
    try:
        r = client.get("/api/vision/overflow/status")
        body = (
            r.json()
            if "json" in r.headers.get("content-type", "")
            else {}
        )
        ok = r.status_code == 200 and body.get("ok") is True
        rec(
            "status",
            "GET",
            "/api/vision/overflow/status",
            r.status_code,
            ok,
            json.dumps(body, ensure_ascii=False)[:400],
        )

        r = client.get(
            "/api/vision/overflow/calibration", params={"camera_id": "smoke-cam"}
        )
        ok = r.status_code in (200, 404)
        try:
            detail = json.dumps(r.json(), ensure_ascii=False)[:400]
        except Exception:
            detail = r.text[:400]
        rec(
            "calibration_GET",
            "GET",
            "/api/vision/overflow/calibration?camera_id=smoke-cam",
            r.status_code,
            ok,
            detail,
        )

        r = client.get("/api/vision/overflow/calibration")
        try:
            j = r.json()
        except Exception:
            j = {}
        detail_obj = j.get("detail") if isinstance(j, dict) else {}
        ok = r.status_code == 400 and (
            (isinstance(detail_obj, dict) and detail_obj.get("error") == "missing_camera_id")
            or "missing_camera_id" in r.text
        )
        rec(
            "calibration_GET_nocam",
            "GET",
            "/api/vision/overflow/calibration",
            r.status_code,
            ok,
            r.text[:300],
        )

        r = client.post(
            "/api/vision/overflow/monitor",
            json={"enabled": False, "log_event": False, "camera_id": "smoke-cam"},
        )
        body = r.json()
        ok = r.status_code == 200 and body.get("enabled") is False
        rec(
            "monitor_disable",
            "POST",
            "/api/vision/overflow/monitor",
            r.status_code,
            ok,
            json.dumps(body, ensure_ascii=False)[:400],
        )

        r = client.post(
            "/api/vision/overflow/monitor",
            json={"enabled": True, "reset_source": True, "camera_id": "smoke-cam"},
        )
        body = r.json()
        ok = r.status_code == 200 and body.get("enabled") is True
        rec(
            "monitor_enable",
            "POST",
            "/api/vision/overflow/monitor",
            r.status_code,
            ok,
            json.dumps(body, ensure_ascii=False)[:400],
        )

        data = ASSET.read_bytes()
        r = client.post(
            "/api/vision/overflow/image",
            files={"file": (ASSET.name, data, "image/jpeg")},
            data={"camera_id": "smoke-cam", "log_event": "false"},
        )
        try:
            body = r.json()
        except Exception:
            body = {"raw": r.text[:200]}
        ok = r.status_code == 200 and isinstance(body, dict) and "status" in body
        rec(
            "image_POST",
            "POST",
            "/api/vision/overflow/image",
            r.status_code,
            ok,
            f"asset={ASSET.name} size={len(data)} body={json.dumps(body, ensure_ascii=False)[:400]}",
        )

        r = client.get("/api/vision/overflow/overlay")
        ok = r.status_code in (200, 404)
        ctype = r.headers.get("content-type", "")
        detail = f"content-type={ctype} bytes={len(r.content)}"
        if r.status_code == 404:
            try:
                detail += " " + json.dumps(r.json(), ensure_ascii=False)[:200]
            except Exception:
                detail += " " + r.text[:200]
        rec(
            "overlay",
            "GET",
            "/api/vision/overflow/overlay",
            r.status_code,
            ok,
            detail,
        )
    except Exception as e:
        rec("FATAL", "—", "—", None, False, repr(e) + traceback.format_exc()[-400:])
    finally:
        try:
            from src.vision.overflow_monitor import overflow_monitor

            overflow_monitor.set_enabled(False)
            overflow_monitor.stop()
        except Exception:
            pass

    fail_n = write_log()
    os._exit(0 if fail_n == 0 else 1)


if __name__ == "__main__":
    main()
