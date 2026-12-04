"""Web API server module.

Lazy ``app`` export so importing ``overflow_routes`` (and other submodules)
does not eagerly load ``server`` → asyncio/ssl/torch.

Also primes stdlib ``ssl`` when a harness has replaced ``socket.socket`` with a
non-type (offline NETWORK_BLOCKED patches); otherwise ``import fastapi`` raises
``TypeError: function() argument 'code' must be code, not str``.
"""

from __future__ import annotations

from typing import Any

__all__ = ["app"]


def _prime_ssl() -> None:
    import socket

    if isinstance(socket.socket, type):
        import ssl  # noqa: F401

        return
    import _socket

    blocked = socket.socket
    socket.socket = _socket.socket  # type: ignore[misc]
    try:
        import ssl  # noqa: F401
    finally:
        socket.socket = blocked  # type: ignore[misc]


_prime_ssl()


def __getattr__(name: str) -> Any:
    if name == "app":
        from src.api.server import app as _app

        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
