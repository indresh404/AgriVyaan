"""Change over time versus the previous scan stored in local.db.

Reuses ``app.services.vision.change.compute_change_scores``: each zone is
compared with the previous scan and normalised by the whole-crop change.
Output labels are better / same / worse, or "not enough data" when no usable
earlier scan exists. Earlier scans are entered records (see records/).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .util import app_import, days_between, rnd
from ..store import local_db


def _current_zone_features(stage1: Dict[str, Any]) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for z in (stage1.get("zones") or {}).get("list", []):
        if z.get("no_data"):
            continue
        out.append({
            "zone_id": z["zone_id"],
            "exg_mean": float(z.get("exg_mean") or 0.0),
            "vari_mean": float(z.get("vari_mean") or 0.0),
            "yellow_pct": float(z.get("yellow_pct") or 0.0) / 100.0,
            "brown_pct": float(z.get("brown_pct") or 0.0) / 100.0,
        })
    return out


def compute_change(
    cfg,
    conn,
    crop_id: int,
    *,
    current_scan_id: str,
    current_flown_at: str,
    stage1: Dict[str, Any],
) -> Dict[str, Any]:
    ccfg = cfg.section("change")
    min_gap = float(ccfg.get("min_gap_days", 1))
    lookback = float(ccfg.get("lookback_days", 30))
    worse_at = float(ccfg.get("worse_at", 0.15))
    current = _current_zone_features(stage1)
    prev = local_db.previous_scan_for_change(
        conn, crop_id, current_scan_id, current_flown_at, min_gap_days=min_gap, lookback_days=lookback,
    )
    tile_rule = (
        f"Compared with the most recent earlier scan between {min_gap:g} and {lookback:g} days before; "
        f"direction uses the relative change after removing whole-crop change (threshold {worse_at:g}, STARTING VALUE)."
    )
    if prev is None:
        areas_none = {a["area_id"]: "not enough data" for a in stage1.get("areas", [])}
        return {
            "status": "no_history",
            "label": "Fly the same crop again to see change",
            "reason": f"No earlier measured scan (origin: captured) of this crop within {lookback:g} days in local.db. Entered records do not count toward measured change.",
            "previous_scan": None,
            "previous_origin": None,
            "zones": [{"zone_id": z["zone_id"], "direction": "not enough data", "change_score": None,
                       "change_confidence": "low", "reason": "No previous measured scan"} for z in current],
            "areas": areas_none,
            "summary": {"worse": 0, "same": 0, "better": 0, "not_enough_data": len(current),
                        "areas_worse": [], "label": "Fly the same crop again to see change"},
            "field": None,
            "rule": tile_rule,
            "thresholds": {"worsen_threshold": worse_at, "min_gap_days": min_gap, "lookback_days": lookback,
                           "status": "STARTING VALUES"},
        }

    previous_features = local_db.zone_features_from_findings(local_db.findings_for_scan(conn, prev["scan_id"]))
    mod = app_import("app.services.vision.change")
    results = mod.compute_change_scores(
        current, previous_features, worsen_threshold=worse_at,
        gps_spread_m=float((stage1.get("summary") or {}).get("position_error_m") or 0.0),
    )
    direction_map = {"worse": "worse", "stable": "same", "better": "better", "unknown": "not enough data"}
    zones_out: List[Dict[str, Any]] = []
    by_zone: Dict[str, str] = {}
    for r in results:
        direction = direction_map.get(r.direction, "not enough data")
        by_zone[r.zone_id] = direction
        zones_out.append({
            "zone_id": r.zone_id,
            "direction": direction,
            "change_score": rnd(r.change_score, 4),
            "change_confidence": r.change_confidence,
            "reason": r.reason,
        })
    areas_out: Dict[str, str] = {}
    for a in stage1.get("areas", []):
        areas_out[a["area_id"]] = by_zone.get(a.get("zone_id"), "not enough data")
    worse_zones = [z["zone_id"] for z in zones_out if z["direction"] == "worse"]
    prev_summary = prev.get("summary") or {}
    cur_summary = stage1.get("summary") or {}
    prev_green = prev_summary.get("green_pct")
    cur_green = cur_summary.get("green_pct")
    field = {
        "previous_scan_id": prev["scan_id"],
        "previous_flown_at": prev.get("flown_at"),
        "days_before": rnd(days_between(prev.get("flown_at"), current_flown_at), 2),
        "previous_origin": prev.get("origin", "entered"),
        "previous_green_pct": prev_green,
        "current_green_pct": cur_green,
        "green_delta_pct": rnd(float(cur_green) - float(prev_green), 2) if cur_green is not None and prev_green is not None else None,
        "previous_poor_area_count": prev_summary.get("poor_area_count"),
        "previous_poor_area_total_m2": prev_summary.get("poor_area_total_m2"),
        "current_poor_area_count": cur_summary.get("poor_area_count"),
        "current_poor_area_total_m2": cur_summary.get("poor_area_total_m2"),
        "poor_area_delta_m2": rnd(float(cur_summary.get("poor_area_total_m2") or 0.0) - float(prev_summary.get("poor_area_total_m2") or 0.0), 2)
        if prev_summary.get("poor_area_total_m2") is not None else None,
    }
    return {
        "status": "ok",
        "label": f"compared with scan {prev['scan_id']} ({field['days_before']} days before)",
        "reason": "",
        "previous_scan": {
            "scan_id": prev["scan_id"],
            "flown_at": prev.get("flown_at"),
            "origin": prev.get("origin", "entered"),
            "summary": prev_summary,
        },
        "zones": zones_out,
        "areas": areas_out,
        "summary": {
            "worse": sum(1 for z in zones_out if z["direction"] == "worse"),
            "same": sum(1 for z in zones_out if z["direction"] == "same"),
            "better": sum(1 for z in zones_out if z["direction"] == "better"),
            "not_enough_data": sum(1 for z in zones_out if z["direction"] == "not enough data"),
            "areas_worse": [a_id for a_id, d in areas_out.items() if d == "worse"],
            "label": "worse: " + (", ".join(worse_zones) if worse_zones else "none"),
        },
        "field": field,
        "rule": tile_rule,
        "thresholds": {"worsen_threshold": worse_at, "min_gap_days": min_gap, "lookback_days": lookback,
                       "status": "STARTING VALUES"},
        "note": "Earlier scans are entered records (records/prepare_records.py), not measured scans from this engine. The comparison shows direction only.",
    }
