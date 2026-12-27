"""Network availability probe (offline first).

Nothing in ``analyze`` calls the network. This module only answers "is the
network reachable right now" with a short timeout so the header badge can
show OFFLINE or ONLINE and the ``fetch-online`` step can fail quickly and
politely. ``OFFLINE_ONLY`` in the environment forces offline mode.
"""
from __future__ import annotations

import socket
from typing import Any, Dict

from engine.core.util import now_iso


def offline_only(cfg) -> bool:
    return bool(cfg.env_flag("OFFLINE_ONLY", False))


def probe_network(cfg, *, timeout_s: float | None = None, offline: bool = False) -> Dict[str, Any]:
    """Short TCP probe. Never raises and never blocks longer than the timeout."""
    host = str(cfg.get("network.probe_host", "api.open-meteo.com"))
    port = int(cfg.get("network.probe_port", 443))
    timeout = float(timeout_s if timeout_s is not None else cfg.get("network.probe_timeout_s", 1.5))
    checked_at = now_iso()
    if offline or offline_only(cfg):
        return {
            "online": False,
            "host": host,
            "port": port,
            "timeout_s": timeout,
            "checked_at": checked_at,
            "detail": "OFFLINE_ONLY is set" if offline_only(cfg) else "offline mode requested",
        }
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
        return {
            "online": True,
            "host": host,
            "port": port,
            "timeout_s": timeout,
            "checked_at": checked_at,
            "detail": f"TCP connection to {host}:{port} succeeded within {timeout} s",
        }
    except OSError as exc:
        return {
            "online": False,
            "host": host,
            "port": port,
            "timeout_s": timeout,
            "checked_at": checked_at,
            "detail": f"TCP connection to {host}:{port} failed: {type(exc).__name__}",
        }
