"""Zone priority fusion (reuses the existing backend fusion and anomaly code).

Weights are STARTING VALUES from config.yaml and are printed with every
ranking. Neighbour alerts are used only when inputs/neighbours.json exists;
that file is labelled simulated local data and is not a real report source.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from .util import app_import, read_json, rnd


def _h3_cell(lat: float, lon: float) -> Optional[str]:
    try:
        import h3
    except Exception:  # noqa: BLE001
        return None
    try:
        if hasattr(h3, "latlng_to_cell"):
            return str(h3.latlng_to_cell(float(lat), float(lon), 7))
        return str(h3.geo_to_h3(float(lat), float(lon), 7))  # older h3
    except Exception:  # noqa: BLE001
        return None


def _neighbour_info(cfg, neighbours_path: Optional[Path], centroid: Optional[List[float]]) -> Dict[str, Any]:
    if not centroid:
        return {"available": False, "simulated": False, "neighbour_alert": 0.0, "label": "no centre location"}
    lon, lat = float(centroid[0]), float(centroid[1])
    data = read_json(neighbours_path, None) if neighbours_path else None
    if not isinstance(data, dict):
        return {
            "available": False,
            "simulated": False,
            "neighbour_alert": 0.0,
            "label": "Unavailable · Excluded from this run",
            "note": "Neighbour alerts need a local neighbours.json file. None was supplied, so neighbour alerts are unavailable and excluded from this run (0 contribution; remaining weights not renormalised).",
        }
    findings = data.get("findings") or []
    center = _h3_cell(lat, lon)
    alert = 0.0
    count = 0
    items: List[Dict[str, Any]] = []
    if center:
        try:
            nmod = app_import("app.services.fusion.neighbours")
            res = nmod.compute_neighbour_alert(center, findings)
            alert = float(res.get("neighbour_alert", 0.0))
            count = int(res.get("count", 0))
            items = list(res.get("items") or [])
        except Exception as exc:  # noqa: BLE001
            return {"available": True, "simulated": bool(data.get("simulated", True)), "neighbour_alert": 0.0,
                    "label": "neighbour computation failed", "error": f"{type(exc).__name__}: {exc}"}
    simulated = bool(data.get("simulated", True))
    return {
        "available": True,
        "simulated": simulated,
        "neighbour_alert": round(alert, 3),
        "count": count,
        "items": items,
        "center_h3": center,
        "label": ("simulated local neighbour data (entered; not real reports)" if simulated
                  else "local neighbour data (entered)"),
        "note": "Neighbour signal from inputs/neighbours.json; labelled simulated and not a verified report source.",
    }


def compute_fusion(
    cfg,
    *,
    stage1: Dict[str, Any],
    change: Dict[str, Any],
    weather: Dict[str, Any],
    stage: Dict[str, Any],
    last_checked_iso: Optional[str] = None,
    anchor_iso: Optional[str] = None,
    neighbours_path: Optional[Path] = None,
    dryness_fusion: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    fcfg = cfg.section("fusion")
    weights = {k: float(v) for k, v in (fcfg.get("weights") or {}).items()}
    escalate_at = float(fcfg.get("escalate_at", 0.70))
    review_at = float(fcfg.get("review_at", 0.40))
    max_days = float(fcfg.get("max_days", 14.0))
    from .util import days_between

    days_since = float(fcfg.get("default_days_since_checked", 14.0))
    if last_checked_iso and anchor_iso:
        d = days_between(last_checked_iso, anchor_iso)
        if d is not None:
            days_since = max(0.0, float(d))
    days_since = min(days_since, max_days)

    zone_features: List[Dict[str, Any]] = []
    for z in (stage1.get("zones") or {}).get("list", []):
        if z.get("no_data"):
            continue
        zone_features.append({
            "zone_id": z["zone_id"],
            "exg_mean": float(z.get("exg_mean") or 0.0),
            "vari_mean": float(z.get("vari_mean") or 0.0),
            "yellow_pct": float(z.get("yellow_pct") or 0.0) / 100.0,
            "brown_pct": float(z.get("brown_pct") or 0.0) / 100.0,
            "green_pct": z.get("green_pct"),
        })

    # anomaly (existing backend function)
    anom_mod = app_import("app.services.vision.anomaly")
    anomalies = anom_mod.score_zone_anomalies(zone_features) if zone_features else []
    anomaly_by = {a.zone_id: a for a in anomalies}

    change_by = {z["zone_id"]: z for z in (change.get("zones") or [])}
    weather_risk = float(((weather or {}).get("blight") or {}).get("weather_risk") or 0.0)
    if (weather or {}).get("status") == "missing":
        weather_risk = 0.0
    stage_risk = float(stage.get("risk_factor") or 0.0)
    neighbour = _neighbour_info(cfg, neighbours_path, (stage1.get("kml") or {}).get("centroid_lonlat"))

    fusion_input = []
    anomaly_rows = []
    for zf in zone_features:
        zid = zf["zone_id"]
        a = anomaly_by.get(zid)
        c = change_by.get(zid) or {}
        anomaly_rows.append({
            "zone_id": zid,
            "anomaly_score": a.anomaly_score if a else 0.0,
            "z_exg": a.z_exg if a else None,
            "z_vari": a.z_vari if a else None,
            "reason": a.reason if a else "no anomaly data",
        })
        fusion_input.append({
            "zone_id": zid,
            "anomaly_score": a.anomaly_score if a else 0.0,
            "change_score": float(c.get("change_score") or 0.0),
            "days_since_checked": days_since,
            "green_pct": zf.get("green_pct"),
            "change_direction": c.get("direction", "not enough data"),
        })

    fused: List[Dict[str, Any]] = []
    if fusion_input:
        rmod = app_import("app.services.fusion.risk")
        res = rmod.fuse_zones(
            fusion_input, weather_risk=weather_risk, stage_risk=stage_risk,
            neighbour_alert=float(neighbour.get("neighbour_alert") or 0.0),
            weights=weights, escalate_at=escalate_at, review_at=review_at,
        )
        green_by = {z["zone_id"]: z.get("green_pct") for z in fusion_input}
        direction_by = {z["zone_id"]: z.get("change_direction") for z in fusion_input}
        dry_by = (dryness_fusion or {}).get("dryness_stress_by_zone") or {}
        dry_w = float(cfg.get("surface_dryness.dryness_fusion_weight", 0.10)) if dryness_fusion else 0.0
        for row in res:
            zid = row["zone_id"]
            comps = dict(row["components"])
            prio = float(row["priority"])
            if dryness_fusion is not None:
                ds = float(dry_by.get(zid, 0.0))
                comps["dryness"] = round(ds, 3)
                prio = round(min(1.0, max(0.0, prio * (1.0 - dry_w) + dry_w * ds)), 4)
                band = "escalate" if prio >= escalate_at else ("review" if prio >= review_at else "monitor")
            else:
                band = row["band"]
            fused.append({
                **row,
                "priority": prio,
                "band": band,
                "components": comps,
                "green_pct": green_by.get(zid),
                "change_direction": direction_by.get(zid),
            })
        if dryness_fusion is not None:
            fused.sort(key=lambda r: r["priority"], reverse=True)
    top = fused[:3]
    return {
        "zones": fused,
        "top_three": [{"zone_id": r["zone_id"], "priority": r["priority"], "band": r["band"], "why": r["why"],
                       "components": r["components"], "green_pct": r.get("green_pct")} for r in top],
        "anomaly": anomaly_rows,
        "weights": weights,
        "weights_status": "STARTING VALUES (same as the existing backend fusion weights); not validated on this survey",
        "escalate_at": escalate_at,
        "review_at": review_at,
        "weather_risk": weather_risk,
        "stage_risk": stage_risk,
        "neighbour": neighbour,
        "days_since_checked": rnd(days_since, 2),
        "days_since_checked_basis": ("last recorded crop check" if last_checked_iso else
                                     "default value: no crop check recorded"),
        "rule": "priority = sum(weight * component); bands: escalate >= escalate_at, review >= review_at, else monitor. 'why' lists the top three contributing inputs.",
        "note": "Zone priority is a triage aid. It is not a diagnosis and it is not an accuracy claim.",
    }


def calculate_inspection_priority(
    *,
    base_priority: float,
    operator_review_status: str = "pending",
    image_zone_id: Optional[str] = None,
    soil_data: Optional[Dict[str, Any]] = None,
    escalate_at: float = 0.70,
    review_at: float = 0.40,
    operator_disease_boost: float = 0.12,
    operator_confirmed_boost: float = 0.16,
) -> Dict[str, Any]:
    """Compute idempotent inspection priority from base zone score, operator review, and linked soil data.

    Never alters raw disease classifier scores and never converts visual soil observations
    into numeric soil measurements. Missing or unlinked soil data contributes 0.0.
    """
    base = round(min(1.0, max(0.0, float(base_priority))), 4)
    adjustments: List[Dict[str, Any]] = []
    op_adj = 0.0
    if operator_review_status == "suspected_disease":
        op_adj = float(operator_disease_boost)
        adjustments.append({
            "source": "operator_review",
            "delta": round(op_adj, 4),
            "reason": "Disease symptoms flagged by operator",
        })
    elif operator_review_status == "confirmed_finding":
        op_adj = float(operator_confirmed_boost)
        adjustments.append({
            "source": "operator_review",
            "delta": round(op_adj, 4),
            "reason": "Confirmed finding recorded by reviewer",
        })

    soil_adj = 0.0
    soil_status = "unavailable"
    soil_zone = (soil_data or {}).get("zone_id") if isinstance(soil_data, dict) else None
    if isinstance(soil_data, dict) and soil_data.get("available") and image_zone_id and soil_zone == image_zone_id:
        soil_status = "linked"
        vwc = soil_data.get("measured_moisture_vwc_pct")
        if vwc is not None and float(vwc) < 22.0:
            soil_adj += 0.06
            adjustments.append({
                "source": "measured_soil_moisture",
                "delta": 0.06,
                "reason": f"Low measured soil moisture ({float(vwc):.1f}% VWC) in Zone {image_zone_id}",
            })
        shc = soil_data.get("soil_health_card") or {}
        ph = shc.get("ph")
        n_kg = shc.get("nitrogen_kg_ha")
        p_kg = shc.get("phosphorus_kg_ha")
        if (ph is not None and float(ph) < 5.5) or (n_kg is not None and float(n_kg) < 150.0) or (p_kg is not None and float(p_kg) < 12.0):
            soil_adj += 0.04
            adjustments.append({
                "source": "soil_health_card",
                "delta": 0.04,
                "reason": f"Poor Soil Health Card baseline in Zone {image_zone_id} (stress/low fertility)",
            })
    elif isinstance(soil_data, dict) and soil_data.get("available") and soil_zone != image_zone_id:
        soil_status = "unlinked_zone"

    final_score = round(min(1.0, max(0.0, base + op_adj + soil_adj)), 4)
    base_band = "escalate" if base >= escalate_at else ("review" if base >= review_at else "monitor")
    final_band = "escalate" if final_score >= escalate_at else ("review" if final_score >= review_at else "monitor")

    return {
        "zone_id": image_zone_id,
        "zone_score_modified": bool(image_zone_id),
        "base_priority": base,
        "base_band": base_band,
        "operator_adjustment": round(op_adj, 4),
        "soil_adjustment": round(soil_adj, 4),
        "soil_status": soil_status,
        "final_priority": final_score,
        "final_band": final_band,
        "adjustments": adjustments,
        "note": "Inspection priority is calculated separately from raw leaf-classifier scores; visual soil cues contribute 0.0.",
    }
