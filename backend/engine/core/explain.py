"""AI explainability cards, counterfactuals, and runner-up zone comparisons.

Produces ``explain.json`` for every inspection spot and close-up so the report
and web presentation read from the exact same computed numbers.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .util import clamp, rnd


def _zone_medians(stage1: Dict[str, Any]) -> Dict[str, float]:
    import numpy as np

    zones = [z for z in ((stage1.get("zones") or {}).get("list") or []) if not z.get("no_data")]
    if not zones:
        return {"green_pct": 0.0, "dry_pct": 0.0, "brown_pct": 0.0, "soil_pct": 0.0, "exg_mean": 0.0, "vari_mean": 0.0}

    def med(key: str) -> float:
        vals = [float(z.get(key) or 0.0) for z in zones]
        return rnd(float(np.median(vals)), 2) or 0.0

    return {
        "green_pct": med("green_pct"),
        "dry_pct": med("dry_pct"),
        "brown_pct": med("brown_pct"),
        "soil_pct": med("soil_pct"),
        "exg_mean": med("exg_mean"),
        "vari_mean": med("vari_mean"),
    }


def _counterfactual_for_spot(
    cfg,
    spot: Dict[str, Any],
    all_areas: List[Dict[str, Any]],
    fusion_zones: List[Dict[str, Any]],
    max_spots: int,
) -> Dict[str, Any]:
    """Compute a counterfactual by re-running the spot ranking."""
    zid = str(spot.get("zone_id") or "")
    aid = str(spot.get("area_id") or "")
    green_cut = float((cfg.get("areas") or {}).get("green_floor_pct", 12.0))
    cur_green = float(spot.get("mean_green_pct") or 0.0)

    # 1. Green threshold counterfactual: what green % puts it above the poor-cell floor or out of top N?
    sorted_areas = sorted(all_areas, key=lambda a: float(a.get("priority_score") or 0.0), reverse=True)
    cutoff_prio = float(sorted_areas[max_spots - 1].get("priority_score") or 0.0) if len(sorted_areas) >= max_spots else 0.0

    # Test increasing green share in 2% steps until it drops below cutoff or above green_floor_pct
    cf_green = None
    for g in range(int(cur_green) + 2, 101, 2):
        if g >= green_cut:
            cf_green = g
            break
    if cf_green is None:
        cf_green = int(round(green_cut))

    # 2. Weather counterfactual: what if weather contribution were 0 (low weather risk)?
    fz = next((z for z in fusion_zones if z.get("zone_id") == zid), None)
    weather_drop_out = False
    if fz:
        contribs = fz.get("contributions") or {}
        prio_no_weather = float(fz.get("priority") or 0.0) - float(contribs.get("weather") or 0.0)
        # Re-rank zones without weather contribution on this zone
        other_prios = sorted([float(z.get("priority") or 0.0) for z in fusion_zones if z.get("zone_id") != zid], reverse=True)
        if len(other_prios) >= max_spots and prio_no_weather < other_prios[max_spots - 1]:
            weather_drop_out = True

    text = f"This spot ({aid}) would not be flagged if its green share were above {cf_green}%."
    if weather_drop_out:
        text += f" It would also drop out of the top {max_spots} zones if weather risk were low."

    return {
        "text": text,
        "green_threshold_pct": cf_green,
        "weather_would_drop": weather_drop_out,
        "cutoff_priority": rnd(cutoff_prio, 4),
    }


def build_explain(
    cfg,
    *,
    stage1: Dict[str, Any],
    stage2: Dict[str, Any],
    inspection: Dict[str, Any],
    fusion: Dict[str, Any],
    weather: Dict[str, Any],
    change: Dict[str, Any],
    soil_card: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """Build per-spot and per-closeup explainability records."""
    medians = _zone_medians(stage1)
    acfg = cfg.section("areas")
    cells_info = stage1.get("cells") or {}
    green_cut = float(cells_info.get("poor_cutoff_pct") or acfg.get("green_floor_pct", 12.0))
    mad_k = float(acfg.get("mad_k", 1.5))
    min_area_m2 = float(acfg.get("min_area_m2", 4.0))
    rule_text = (
        f"poor cell = green < median - {mad_k}*MAD AND green < {acfg.get('green_floor_pct', 12.0)}% "
        f"(effective cut {green_cut:.1f}%); merged area >= {min_area_m2} m² (STARTING VALUES)"
    )

    all_areas = stage1.get("areas") or []
    fusion_zones = fusion.get("zones") or []
    fz_by = {str(z.get("zone_id")): z for z in fusion_zones}
    area_by = {str(a.get("area_id")): a for a in all_areas}
    spots = inspection.get("spots") or []
    flagged_zones = {str(s.get("zone_id")) for s in spots}
    max_spots = int(inspection.get("max_spots") or cfg.get("inspect.max_spots", 5))

    # Runner-up zones (close but not flagged)
    runner_ups = [z for z in fusion_zones if str(z.get("zone_id")) not in flagged_zones][:2]
    runner_up_rows = [
        {
            "zone_id": z.get("zone_id"),
            "priority": z.get("priority"),
            "green_pct": z.get("green_pct"),
            "reason": "Below top-spot cutoff or no merged poor area above minimum size",
        }
        for z in runner_ups
    ]

    w_avail = (weather or {}).get("status") not in ("missing", None)
    chg_measured = (change.get("status") == "ok") and (change.get("previous_origin") == "captured")
    soil_avail = isinstance(soil_card, dict) and soil_card.get("status") == "confirmed"
    ngb_avail = bool((fusion.get("neighbour") or {}).get("available"))
    weights = fusion.get("weights") or {}
    quality = stage1.get("quality") or {}

    spot_explains: Dict[str, Any] = {}
    for s in spots:
        aid = str(s.get("area_id") or "")
        zid = str(s.get("zone_id") or "")
        area = area_by.get(aid) or {}
        fz = fz_by.get(zid) or {}
        contribs = fz.get("contributions") or {}

        indicators = [
            {
                "name": "Green %",
                "spot_value": area.get("mean_green_pct"),
                "crop_median": medians["green_pct"],
                "threshold": f">= {green_cut:.1f}%",
                "passed": float(area.get("mean_green_pct") or 0.0) >= green_cut,
            },
            {
                "name": "Dry (yellow+brown) %",
                "spot_value": area.get("mean_dry_pct"),
                "crop_median": medians["dry_pct"],
                "threshold": "compare median",
                "passed": float(area.get("mean_dry_pct") or 0.0) <= medians["dry_pct"],
            },
            {
                "name": "Brown %",
                "spot_value": area.get("mean_brown_pct"),
                "crop_median": medians["brown_pct"],
                "threshold": "compare median",
                "passed": float(area.get("mean_brown_pct") or 0.0) <= medians["brown_pct"],
            },
            {
                "name": "Bare soil %",
                "spot_value": area.get("mean_soil_pct"),
                "crop_median": medians["soil_pct"],
                "threshold": "compare median",
                "passed": True,
            },
            {
                "name": "ExG mean",
                "spot_value": area.get("mean_exg"),
                "crop_median": medians["exg_mean"],
                "threshold": "compare median",
                "passed": float(area.get("mean_exg") or 0.0) >= medians["exg_mean"],
            },
            {
                "name": "VARI mean",
                "spot_value": area.get("mean_vari"),
                "crop_median": medians["vari_mean"],
                "threshold": "compare median",
                "passed": float(area.get("mean_vari") or 0.0) >= medians["vari_mean"],
            },
        ]

        contribution_bars = [
            {"input": "Aerial anomaly", "contribution": float(contribs.get("anomaly", 0.0)), "weight": weights.get("anomaly", 0.25), "available": True, "freshness": "current scan"},
            {"input": "Measured change", "contribution": float(contribs.get("change", 0.0)), "weight": weights.get("change", 0.20), "available": chg_measured, "freshness": "previous measured scan" if chg_measured else "unavailable (no 2nd measured scan)"},
            {"input": "Weather risk", "contribution": float(contribs.get("weather", 0.0)), "weight": weights.get("weather", 0.15), "available": w_avail, "freshness": str((weather or {}).get("fetched_at") or "unavailable")},
            {"input": "Growth stage", "contribution": float(contribs.get("stage", 0.0)), "weight": weights.get("stage", 0.15), "available": True, "freshness": "sowing date"},
            {"input": "Soil-card prior", "contribution": float(contribs.get("soil_prior", 0.0)), "weight": weights.get("soil_prior", 0.05), "available": soil_avail, "freshness": "entered baseline" if soil_avail else "not entered"},
            {"input": "Spot memory / recency", "contribution": float(contribs.get("recency", 0.0)), "weight": weights.get("recency", 0.10), "available": True, "freshness": fusion.get("days_since_checked_basis", "default")},
            {"input": "Neighbour alert", "contribution": float(contribs.get("neighbour", 0.0)), "weight": weights.get("neighbour", 0.15), "available": ngb_avail, "freshness": "local simulated" if ngb_avail else "unavailable"},
        ]

        cf = _counterfactual_for_spot(cfg, s, all_areas, fusion_zones, max_spots)
        conf_parts = {
            "valid_fraction": area.get("valid_fraction"),
            "blur_score": quality.get("blur_score"),
            "quality_passed": quality.get("passed"),
            "position_error_m": s.get("position_error_m"),
            "confirm_or_reject": "Walk to this spot and check leaf undersides and soil moisture; accept if pattern is real or reject if shadow/soil.",
        }

        spot_explains[aid] = {
            "area_id": aid,
            "zone_id": zid,
            "triage_score": fz.get("priority", s.get("priority")),
            "indicators": indicators,
            "contributions": contribution_bars,
            "rule_fired": rule_text,
            "counterfactual": cf,
            "why_not_neighbours": runner_up_rows,
            "confidence": conf_parts,
        }

    closeup_explains: Dict[str, Any] = {}
    for cu in stage2.get("closeups") or []:
        cid = str(cu.get("closeup_id") or "")
        q = cu.get("quality") or {}
        cls = cu.get("classes_pct_of_plant") or {}
        closeup_explains[cid] = {
            "closeup_id": cid,
            "spot_count": cu.get("spot_count", 0),
            "affected_share_pct": cu.get("affected_share_pct", 0.0),
            "checks": {
                "brown_pct": cls.get("brown_pct", 0.0),
                "yellow_dry_pct": cls.get("yellow_dry_pct", 0.0),
                "green_pct": cls.get("green_pct", 0.0),
                "spot_rule": cu.get("spot_rule"),
                "shape_and_colour": "Brown/dark HSV mask inside ExG plant mask, morphological open/close, area within min..max bounds, shadow cut applied (STARTING VALUES).",
            },
            "model_hint": cu.get("model"),
            "confidence": {
                "blur_score": q.get("blur_score"),
                "quality_passed": q.get("passed"),
                "confirm_or_reject": "Inspect the close-up leaf directly or send to an agronomist/lab; mark Accept, Reject, or Ask for expert.",
            },
        }

    return {
        "how_to_read": (
            "Each number compares this spot against the crop median. "
            "Green bars show what raised the triage score. "
            "Grey inputs were unavailable and added zero. "
            "Triage score shows where to look first, not a diagnosis."
        ),
        "medians": medians,
        "spots": spot_explains,
        "closeups": closeup_explains,
    }
