"""Per-camera overflow calibration store (SPEC schema 1.0).

Load/save JSON under a yaml-configured directory (default
``data/overflow/calibrations/``). Validation returns structured error codes;
invalid geometry is never treated as a usable normal calibration.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from src.vision.overflow_calib_math import line_mean_y, validate_level_geometry

SCHEMA_VERSION = "1.0"
DEFAULT_CALIBRATIONS_DIR = "data/overflow/calibrations"
_SAFE_CAMERA_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")


class CalibrationError(Exception):
    """Structured calibration failure; ``code`` is machine-readable."""

    def __init__(self, code: str, message: str = "") -> None:
        self.code = code
        self.message = message or code
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, str]:
        return {"error": self.code, "message": self.message}


@dataclass
class ImageSize:
    width: int
    height: int


@dataclass
class MeasurementStrip:
    id: str
    roi: List[List[float]]
    top_pct: float = 100.0
    bottom_pct: float = 0.0


@dataclass
class ReferencePaths:
    image_path: str
    orb_descriptors_path: Optional[str] = None


@dataclass
class Calibration:
    """SPEC calibration record for one fixed camera."""

    schema_version: str
    camera_id: str
    image_size: ImageSize
    overflow_line: List[List[float]]
    warn_line: List[List[float]]
    low_line: List[List[float]]
    measurement_strips: List[MeasurementStrip]
    floor_roi: Optional[List[List[float]]] = None
    reference: ReferencePaths = field(
        default_factory=lambda: ReferencePaths(image_path="")
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "camera_id": self.camera_id,
            "image_size": asdict(self.image_size),
            "overflow_line": self.overflow_line,
            "warn_line": self.warn_line,
            "low_line": self.low_line,
            "measurement_strips": [asdict(s) for s in self.measurement_strips],
            "floor_roi": self.floor_roi,
            "reference": {
                "image_path": self.reference.image_path,
                "orb_descriptors_path": self.reference.orb_descriptors_path,
            },
        }


def resolve_calibrations_dir(
    cfg: Optional[Dict[str, Any]] = None,
    *,
    root: Optional[Union[str, Path]] = None,
) -> Path:
    """Resolve store directory from ``paths.calibrations_dir`` (or default)."""
    rel = DEFAULT_CALIBRATIONS_DIR
    if cfg:
        paths = cfg.get("paths") or {}
        if isinstance(paths, dict) and paths.get("calibrations_dir"):
            rel = str(paths["calibrations_dir"])
    base = Path(root) if root is not None else Path.cwd()
    path = Path(rel)
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def calibration_file_path(camera_id: str, store_dir: Union[str, Path]) -> Path:
    _require_safe_camera_id(camera_id)
    return Path(store_dir) / f"{camera_id}.json"


def _require_safe_camera_id(camera_id: str) -> None:
    if not isinstance(camera_id, str) or not _SAFE_CAMERA_ID.match(camera_id):
        raise CalibrationError(
            "invalid_camera_id",
            "camera_id must be 1–128 chars of [A-Za-z0-9._-]",
        )


def _as_point(value: Any, *, field_name: str) -> List[float]:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        raise CalibrationError(
            "invalid_point",
            f"{field_name}: each point must be [x, y]",
        )
    try:
        x, y = float(value[0]), float(value[1])
    except (TypeError, ValueError) as exc:
        raise CalibrationError(
            "invalid_point",
            f"{field_name}: non-numeric coordinates",
        ) from exc
    if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
        raise CalibrationError(
            "point_out_of_range",
            f"{field_name}: coordinates must be in [0, 1]",
        )
    return [x, y]


def _as_line(value: Any, *, field_name: str) -> List[List[float]]:
    if not isinstance(value, (list, tuple)) or len(value) < 2:
        raise CalibrationError(
            "invalid_line",
            f"{field_name}: line must be two points [[x,y],[x,y]]",
        )
    return [
        _as_point(value[0], field_name=f"{field_name}[0]"),
        _as_point(value[1], field_name=f"{field_name}[1]"),
    ]


def _as_polygon(
    value: Any,
    *,
    field_name: str,
    min_points: int = 3,
) -> List[List[float]]:
    if not isinstance(value, (list, tuple)) or len(value) < min_points:
        raise CalibrationError(
            "invalid_polygon",
            f"{field_name}: polygon needs at least {min_points} points",
        )
    return [
        _as_point(pt, field_name=f"{field_name}[{i}]")
        for i, pt in enumerate(value)
    ]


def _warn_between_overflow_and_low(
    overflow_y: float,
    warn_y: float,
    low_y: float,
) -> Optional[str]:
    """Warn mean-y must lie strictly between overflow and low (either orientation)."""
    lo = min(overflow_y, low_y)
    hi = max(overflow_y, low_y)
    if not (lo < warn_y < hi):
        return "invalid_warn_line_order"
    return None


def validate_calibration_dict(data: Any) -> Optional[str]:
    """Return an error code when invalid; ``None`` when SPEC geometry is usable."""
    try:
        parse_calibration(data)
    except CalibrationError as exc:
        return exc.code
    return None


def parse_calibration(data: Any) -> Calibration:
    """Parse and validate a SPEC calibration mapping; raise ``CalibrationError``."""
    if not isinstance(data, dict):
        raise CalibrationError("invalid_type", "calibration must be a JSON object")

    schema = data.get("schema_version")
    if schema != SCHEMA_VERSION:
        raise CalibrationError(
            "unsupported_schema_version",
            f"expected {SCHEMA_VERSION}, got {schema!r}",
        )

    camera_id = data.get("camera_id")
    _require_safe_camera_id(camera_id if isinstance(camera_id, str) else "")

    size_raw = data.get("image_size")
    if not isinstance(size_raw, dict):
        raise CalibrationError("invalid_image_size", "image_size must be an object")
    try:
        width = int(size_raw["width"])
        height = int(size_raw["height"])
    except (KeyError, TypeError, ValueError) as exc:
        raise CalibrationError(
            "invalid_image_size",
            "image_size needs positive integer width/height",
        ) from exc
    if width <= 0 or height <= 0:
        raise CalibrationError(
            "invalid_image_size",
            "image_size width/height must be > 0",
        )

    overflow_line = _as_line(data.get("overflow_line"), field_name="overflow_line")
    warn_line = _as_line(data.get("warn_line"), field_name="warn_line")
    low_line = _as_line(data.get("low_line"), field_name="low_line")

    try:
        overflow_y = line_mean_y(overflow_line)
        warn_y = line_mean_y(warn_line)
        low_y = line_mean_y(low_line)
    except (TypeError, ValueError) as exc:
        raise CalibrationError("invalid_line", str(exc)) from exc

    span_err = validate_level_geometry(low_y, overflow_y)
    if span_err is not None:
        raise CalibrationError(span_err, "low/overflow span unusable")

    order_err = _warn_between_overflow_and_low(overflow_y, warn_y, low_y)
    if order_err is not None:
        raise CalibrationError(
            order_err,
            "warn_line mean y must lie between overflow_line and low_line",
        )

    strips_raw = data.get("measurement_strips")
    if not isinstance(strips_raw, list) or len(strips_raw) < 1:
        raise CalibrationError(
            "missing_measurement_strips",
            "at least one measurement strip is required",
        )
    strips: List[MeasurementStrip] = []
    for i, strip in enumerate(strips_raw):
        if not isinstance(strip, dict):
            raise CalibrationError(
                "invalid_strip",
                f"measurement_strips[{i}] must be an object",
            )
        sid = strip.get("id")
        if not isinstance(sid, str) or not sid.strip():
            raise CalibrationError(
                "invalid_strip_id",
                f"measurement_strips[{i}].id required",
            )
        roi = _as_polygon(strip.get("roi"), field_name=f"measurement_strips[{i}].roi")
        try:
            top_pct = float(strip.get("top_pct", 100))
            bottom_pct = float(strip.get("bottom_pct", 0))
        except (TypeError, ValueError) as exc:
            raise CalibrationError(
                "invalid_strip_pct",
                f"measurement_strips[{i}] top_pct/bottom_pct must be numeric",
            ) from exc
        if not (0.0 <= bottom_pct <= top_pct <= 100.0):
            raise CalibrationError(
                "invalid_strip_pct",
                f"measurement_strips[{i}]: require 0 ≤ bottom_pct ≤ top_pct ≤ 100",
            )
        strips.append(
            MeasurementStrip(
                id=sid.strip(),
                roi=roi,
                top_pct=top_pct,
                bottom_pct=bottom_pct,
            )
        )

    floor_raw = data.get("floor_roi", None)
    floor_roi: Optional[List[List[float]]] = None
    if floor_raw is not None:
        floor_roi = _as_polygon(floor_raw, field_name="floor_roi")

    ref_raw = data.get("reference")
    if not isinstance(ref_raw, dict):
        raise CalibrationError("invalid_reference", "reference must be an object")
    image_path = ref_raw.get("image_path")
    if not isinstance(image_path, str) or not image_path.strip():
        raise CalibrationError(
            "missing_reference_image",
            "reference.image_path is required",
        )
    orb_path = ref_raw.get("orb_descriptors_path")
    if orb_path is not None and not isinstance(orb_path, str):
        raise CalibrationError(
            "invalid_orb_path",
            "reference.orb_descriptors_path must be a string or null",
        )
    if isinstance(orb_path, str) and not orb_path.strip():
        orb_path = None

    return Calibration(
        schema_version=SCHEMA_VERSION,
        camera_id=camera_id,
        image_size=ImageSize(width=width, height=height),
        overflow_line=overflow_line,
        warn_line=warn_line,
        low_line=low_line,
        measurement_strips=strips,
        floor_roi=floor_roi,
        reference=ReferencePaths(
            image_path=image_path.strip(),
            orb_descriptors_path=orb_path.strip() if isinstance(orb_path, str) else None,
        ),
    )


def load_calibration(
    camera_id: str,
    *,
    store_dir: Optional[Union[str, Path]] = None,
    cfg: Optional[Dict[str, Any]] = None,
    root: Optional[Union[str, Path]] = None,
) -> Calibration:
    """Load and validate a per-camera calibration JSON file."""
    directory = (
        Path(store_dir)
        if store_dir is not None
        else resolve_calibrations_dir(cfg, root=root)
    )
    path = calibration_file_path(camera_id, directory)
    if not path.is_file():
        raise CalibrationError(
            "calibration_not_found",
            f"no calibration at {path}",
        )
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CalibrationError(
            "invalid_json",
            f"cannot parse {path}: {exc}",
        ) from exc
    calib = parse_calibration(raw)
    if calib.camera_id != camera_id:
        raise CalibrationError(
            "camera_id_mismatch",
            f"file camera_id {calib.camera_id!r} != requested {camera_id!r}",
        )
    return calib


def save_calibration(
    calib: Union[Calibration, Dict[str, Any]],
    *,
    store_dir: Optional[Union[str, Path]] = None,
    cfg: Optional[Dict[str, Any]] = None,
    root: Optional[Union[str, Path]] = None,
) -> Path:
    """Validate and atomically write calibration JSON; returns the file path."""
    record = calib if isinstance(calib, Calibration) else parse_calibration(calib)
    # Re-validate even for dataclass instances built outside parse_calibration.
    record = parse_calibration(record.to_dict())

    directory = (
        Path(store_dir)
        if store_dir is not None
        else resolve_calibrations_dir(cfg, root=root)
    )
    directory.mkdir(parents=True, exist_ok=True)
    path = calibration_file_path(record.camera_id, directory)
    payload = json.dumps(record.to_dict(), indent=2, ensure_ascii=False) + "\n"

    fd, tmp_name = tempfile.mkstemp(prefix=f".{record.camera_id}.", suffix=".tmp", dir=directory)
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return path


def list_calibrations(
    *,
    store_dir: Optional[Union[str, Path]] = None,
    cfg: Optional[Dict[str, Any]] = None,
    root: Optional[Union[str, Path]] = None,
) -> List[str]:
    """Return camera_ids that have a ``*.json`` file in the store directory."""
    directory = (
        Path(store_dir)
        if store_dir is not None
        else resolve_calibrations_dir(cfg, root=root)
    )
    if not directory.is_dir():
        return []
    ids = sorted(p.stem for p in directory.glob("*.json") if p.is_file())
    return [cid for cid in ids if _SAFE_CAMERA_ID.match(cid)]
