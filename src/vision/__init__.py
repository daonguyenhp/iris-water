"""WWTP surface vision blocks (foam → color → debris).

Lazy exports keep overflow/debris imports free of foam's OpenCV dependency.
"""

from typing import Any

__all__ = ["FoamCoverageResult", "estimate_foam_coverage"]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from src.vision import foam_coverage

        return getattr(foam_coverage, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
