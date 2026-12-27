"""Optional Open-Meteo place-name lookup (online only, run from fetch-online)."""
from __future__ import annotations

from typing import Any, Dict

import httpx

from engine.core.util import now_iso
from engine.online.network import offline_only


def geocode(cfg, query: str, *, count: int = 3, timeout_s: float | None = None) -> Dict[str, Any]:
    """Look up a place name. Returns matches or an error note; never raises."""
    out: Dict[str, Any] = {"query": query, "checked_at": now_iso(), "origin": "fetched", "matches": [], "status": "ok"}
    if not query or not query.strip():
        out["status"] = "empty"
        out["detail"] = "no place name given"
        return out
    if offline_only(cfg):
        out["status"] = "offline"
        out["detail"] = "OFFLINE_ONLY is set"
        return out
    base = str(cfg.get("weather.geocoding_base", "https://geocoding-api.open-meteo.com")).rstrip("/")
    timeout = float(timeout_s if timeout_s is not None else cfg.get("network.request_timeout_s", 20.0))
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(base + "/v1/search", params={"name": query.strip(), "count": int(count), "language": "en", "format": "json"})
            resp.raise_for_status()
            data = resp.json()
        for item in (data.get("results") or [])[: int(count)]:
            out["matches"].append({
                "name": item.get("name"),
                "admin1": item.get("admin1"),
                "country": item.get("country"),
                "latitude": item.get("latitude"),
                "longitude": item.get("longitude"),
                "timezone": item.get("timezone"),
            })
        out["source"] = base + "/v1/search"
        out["note"] = "Place names are a lookup aid only; they are not stored as crop facts automatically."
    except Exception as exc:  # noqa: BLE001
        out["status"] = "error"
        out["detail"] = f"{type(exc).__name__}: {exc}"
    return out
