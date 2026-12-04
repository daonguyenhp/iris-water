"""The live foam monitor must only analyze new frames from the selected source."""

from unittest.mock import Mock

import numpy as np
import pytest
from fastapi import HTTPException

from src.api import server
from src.vision.foam_monitor import foam_monitor


def test_vision_samples_each_frame_once(monkeypatch: pytest.MonkeyPatch) -> None:
    source = object()
    monkeypatch.setattr(server, "camera_stream", source)
    monkeypatch.setattr(server, "is_running", True)
    monkeypatch.setattr(server, "latest_bgr_frame", None)
    monkeypatch.setattr(server, "latest_vision_seq", 0)
    monkeypatch.setattr(server, "analyzed_vision_seq", 0)
    frame = np.full((2, 2, 3), 42, dtype=np.uint8)

    server.publish_vision_frame(frame, stream=object())
    assert server._get_latest_bgr_frame() is None
    server.publish_vision_frame(frame, stream=source)
    sample = server._get_latest_bgr_frame()
    assert np.array_equal(sample, frame) and sample is not frame
    assert server._get_latest_bgr_frame() is None


def test_failed_webcam_reports_error_and_clears_previous_result(monkeypatch: pytest.MonkeyPatch) -> None:
    source = Mock()
    webcam = Mock()
    webcam.start.return_value = False
    monkeypatch.setattr(server, "WebcamStream", Mock(return_value=webcam))
    monkeypatch.setattr(server, "camera_stream", source)
    monkeypatch.setattr(server, "is_running", True)
    monkeypatch.setattr(server, "latest_bgr_frame", np.zeros((2, 2, 3), dtype=np.uint8))
    monkeypatch.setattr(server, "latest_annotated_frame", b"previous frame")
    monkeypatch.setattr(foam_monitor, "_last", {"coverage_pct": 10})

    with pytest.raises(HTTPException) as error:
        server.switch_camera(server.CameraSwitchRequest(source_type="webcam"))

    assert error.value.status_code == 503
    assert not server.is_running
    assert server.camera_stream is None
    assert server.latest_bgr_frame is None
    assert server.latest_annotated_frame is None
    assert foam_monitor.snapshot()["last"] is None
    source.release.assert_called_once()
    webcam.release.assert_called_once()
