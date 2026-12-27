"""Neighbour (Radar) signal using H3 (pure helpers + DB-backed lookup)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import h3


def neighbour_cells(h3_index: str, k: int = 2) -> List[str]:
    """Return H3 cells within k-ring (excluding the center)."""
    try:
        cells = h3.grid_disk(h3_index, k)
        return [c for c in cells if c != h3_index]
    except Exception:
        return []


def distance_band_km(center: str, other: str) -> Optional[float]:
    """Approx distance between cell centers in km."""
    try:
        a = h3.cell_to_latlng(center)
        b = h3.cell_to_latlng(other)
        # haversine
        from math import radians, sin, cos, asin, sqrt
        lat1, lon1, lat2, lon2 = map(radians, [a[0], a[1], b[0], b[1]])
        d = 2 * 6371 * asin(sqrt(sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2))
        return round(d, 2)
    except Exception:
        return None


def compute_neighbour_alert(center_h3: Optional[str], neighbour_findings: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute anonymised neighbour alert.

    neighbour_findings: list of dicts with keys: h3_index, verified_at (iso), severity (optional)
    Only verified findings should be passed in.
    Returns neighbour_alert 0-1 and anonymised summary (no names).
    """
    if not center_h3 or not neighbour_findings:
        return {"neighbour_alert": 0.0, "count": 0, "items": [], "note": "No nearby verified reports in the last 14 days."}

    nearby = []
    for f in neighbour_findings:
        cell = f.get("h3_index")
        if not cell or cell == center_h3:
            continue
        dist = distance_band_km(center_h3, cell)
        if dist is None:
            continue
        nearby.append({
            "distance_band_km": _band(dist),
            "date": (f.get("verified_at") or "")[:10],
            "problem": "possible blight pattern (verified)",
        })

    # score: more nearby verified findings => higher alert, capped
    count = len(nearby)
    alert = min(1.0, count * 0.2)  # 5+ findings saturates
    return {
        "neighbour_alert": round(alert, 3),
        "count": count,
        "items": nearby[:10],
        "note": "Anonymised: no farmer names or exact locations shown." if count else "No nearby verified reports in the last 14 days.",
    }


def _band(km: float) -> str:
    if km < 1:
        return "<1 km"
    if km < 3:
        return "1-3 km"
    if km < 5:
        return "3-5 km"
    return "5+ km"
