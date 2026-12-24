"""Offline vs online comparison builder for AgriVyaan engine reports."""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def _rank_map(fusion: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for idx, z in enumerate(fusion.get("zones") or [], start=1):
        out[str(z.get("zone_id"))] = {
            "rank": idx,
            "priority": z.get("priority"),
            "band": z.get("band"),
            "why": z.get("why") or [],
            "components": z.get("components") or {},
        }
    return out


def compute_compare(offline_bundle: Dict[str, Any], online_bundle: Dict[str, Any]) -> Dict[str, Any]:
    """Compare offline and online bundles and summarise what online data changed."""
    if online_bundle.get("status") != "ok":
        return {
            "available": False,
            "changed": False,
            "summary": "Online data was unavailable for this run; only the offline result is shown.",
            "rows": [],
            "rank_shifts": [],
            "changed_decision_example": None,
        }

    off_w = offline_bundle.get("weather") or {}
    on_w = online_bundle.get("weather") or {}
    off_f = offline_bundle.get("fusion") or {}
    on_f = online_bundle.get("fusion") or {}
    off_h = offline_bundle.get("health") or {}
    on_h = online_bundle.get("health") or {}

    rows: List[Dict[str, Any]] = []

    off_blight = (off_w.get("blight") or {}).get("risk_label") or ("unknown" if off_w.get("status") == "missing" else "none")
    on_blight = (on_w.get("blight") or {}).get("risk_label") or ("unknown" if on_w.get("status") == "missing" else "none")
    if off_blight != on_blight:
        rows.append({"field": "Weather blight risk", "offline": str(off_blight), "online": str(on_blight), "changed": True})

    off_adv = (off_w.get("water_advice") or {}).get("action", "unknown")
    on_adv = (on_w.get("water_advice") or {}).get("action", "unknown")
    if off_adv != on_adv:
        rows.append({"field": "Water advice", "offline": str(off_adv), "online": str(on_adv), "changed": True})

    off_top = [z.get("zone_id") for z in (off_f.get("top_three") or [])]
    on_top = [z.get("zone_id") for z in (on_f.get("top_three") or [])]
    if off_top != on_top:
        rows.append({"field": "Top priority zones", "offline": ", ".join(off_top) or "none", "online": ", ".join(on_top) or "none", "changed": True})

    off_next = [str(s.get("text") or s) for s in (off_h.get("next_steps") or [])]
    on_next = [str(s.get("text") or s) for s in (on_h.get("next_steps") or [])]
    if off_next != on_next:
        rows.append({"field": "Next actions", "offline": "; ".join(off_next[:2]) or "none", "online": "; ".join(on_next[:2]) or "none", "changed": True})

    off_sum = ((off_h.get("summaries") or {}).get("en")) or ""
    on_sum = ((on_h.get("summaries") or {}).get("en")) or ""
    if off_sum != on_sum:
        rows.append({"field": "Plain summary", "offline": off_sum, "online": on_sum, "changed": True})

    off_ranks = _rank_map(off_f)
    on_ranks = _rank_map(on_f)
    rank_shifts: List[Dict[str, Any]] = []
    changed_example: Optional[Dict[str, Any]] = None
    for zid, on_info in on_ranks.items():
        off_info = off_ranks.get(zid) or {}
        off_r = off_info.get("rank")
        on_r = on_info.get("rank")
        shift = (off_r - on_r) if (off_r is not None and on_r is not None) else 0
        rank_shifts.append({
            "zone_id": zid,
            "offline_rank": off_r,
            "online_rank": on_r,
            "shift": shift,
            "offline_band": off_info.get("band"),
            "online_band": on_info.get("band"),
            "offline_priority": off_info.get("priority"),
            "online_priority": on_info.get("priority"),
        })
        if changed_example is None and (off_info.get("band") != on_info.get("band") or shift != 0):
            changed_example = {
                "zone_id": zid,
                "offline_band": off_info.get("band"),
                "online_band": on_info.get("band"),
                "offline_rank": off_r,
                "online_rank": on_r,
                "offline_why": off_info.get("why") or [],
                "online_why": on_info.get("why") or [],
            }

    changed = len(rows) > 0 or any(r["shift"] != 0 or r["offline_band"] != r["online_band"] for r in rank_shifts)
    if changed:
        summary = f"Online weather data updated {len(rows)} decision field(s) and shifted zone triage priorities where weather risk changed."
    else:
        summary = "Online data did not change any decision for this survey."

    return {
        "available": True,
        "changed": changed,
        "summary": summary,
        "rows": rows,
        "rank_shifts": rank_shifts,
        "changed_decision_example": changed_example,
    }
