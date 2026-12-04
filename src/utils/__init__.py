"""Utility modules for Elderly AI Monitor.

Lazy exports keep overflow (and other light) imports free of torch/cv2
pulled by profiler / privacy / visualizer.
"""

from typing import Any

__all__ = [
    "load_config",
    "get_project_root",
    "resolve_model_path",
    "LatencyProfiler",
    "ResourceMonitor",
    "FaceBlurrer",
    "PipelineVisualizer",
]


def __getattr__(name: str) -> Any:
    if name in ("load_config", "get_project_root", "resolve_model_path"):
        from src.utils import config as _config

        return getattr(_config, name)
    if name in ("LatencyProfiler", "ResourceMonitor"):
        from src.utils import profiler as _profiler

        return getattr(_profiler, name)
    if name == "FaceBlurrer":
        from src.utils.privacy import FaceBlurrer

        return FaceBlurrer
    if name == "PipelineVisualizer":
        from src.utils.visualizer import PipelineVisualizer

        return PipelineVisualizer
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
