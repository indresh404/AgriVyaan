from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import get_settings
from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user
from app.services.fusion.env_risk import (
    build_simulated_flood_scenario,
    evaluate_environmental_risk_fusion,
    fetch_sachet_alerts,
)
from app.services.fusion.neighbours import compute_neighbour_alert
from app.services.fusion.risk import fuse_zones
from app.services.fusion.stage import get_growth_stage
from app.services.fusion.weather import compute_weather_risk, fetch_weather

router = APIRouter(tags=["risk"])


@router.get("/fields/{fieldid}/risk")
async def get_field_risk(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    # latest scan summary
    scans = DB().table("scans").select("*").eq("fieldid", fieldid).order("created_at", desc=True).limit(1).execute()
    scan = (scans.data or [None])[0]

    # weather
    weather_risk = 0.0
    weather_raw: Optional[Dict[str, Any]] = None
    weather_info: Dict[str, Any] = {"status": "no_data", "weather_risk": 0.0}
    if field.get("lat") is not None and field.get("long") is not None:
        try:
            weather_raw = await fetch_weather(float(field["lat"]), float(field["long"]))
            weather_info = compute_weather_risk(weather_raw)
            weather_risk = float(weather_info.get("weather_risk", 0.0))
        except Exception:
            weather_info = {"status": "unavailable", "weather_risk": 0.0, "reasons": ["Weather service unavailable"]}

    # Environmental Risk Fusion (Open-Meteo rainfall + NDMA SACHET RSS)
    settings = get_settings()
    sachet_res = await fetch_sachet_alerts(
        rss_url=settings.sachet_rss_url,
        api_key=settings.sachet_api_key,
        cache_ttl_minutes=settings.sachet_cache_ttl_minutes,
    )
    env_fusion = evaluate_environmental_risk_fusion(
        weather_payload=weather_raw,
        sachet_result=sachet_res,
        lat=float(field["lat"]) if field.get("lat") is not None else None,
        lon=float(field["long"]) if field.get("long") is not None else None,
        district=field.get("district"),
        state=field.get("state"),
        heavy_rain_threshold_mm=settings.heavy_rain_threshold_mm,
    )

    stage = get_growth_stage(field.get("planting_date"))
    stage_risk = float(stage.get("risk_factor", 0.5))

    # neighbour alert
    neighbour = {"neighbour_alert": 0.0, "count": 0, "items": []}
    h3_index = field.get("h3_index")
    if h3_index:
        try:
            from app.services.fusion.neighbours import neighbour_cells
            cells = neighbour_cells(h3_index, 2)
            # get verified findings from nearby fields (last 14 days) - anonymised
            # We look up fields in those h3 cells, then verified reports/findings.
            # Minimal: look for crop_memory verification events.
            if cells:
                res = DB().table("fields").select("fieldid,h3_index").in_("h3_index", cells).execute()
                nearby_fieldids = [r["fieldid"] for r in (res.data or [])]
                findings = []
                if nearby_fieldids:
                    mem = DB().table("crop_memory").select("payload,fieldid,event_at").in_("fieldid", nearby_fieldids).eq("event_type", "verification").order("event_at", desc=True).limit(50).execute()
                    for m in (mem.data or []):
                        p = m.get("payload") or {}
                        if p.get("decision") == "accept":
                            # find h3 for that field
                            h = next((r.get("h3_index") for r in (res.data or []) if r.get("fieldid") == m.get("fieldid")), None)
                            findings.append({"h3_index": h, "verified_at": m.get("event_at")})
                neighbour = compute_neighbour_alert(h3_index, findings)
        except Exception:
            neighbour = {"neighbour_alert": 0.0, "count": 0, "items": [], "note": "Neighbour lookup unavailable"}

    neighbour_alert = float(neighbour.get("neighbour_alert", 0.0))

    # zone priorities from latest scan summary
    zone_scores = []
    if scan and isinstance(scan.get("summary"), dict):
        zone_scores = scan["summary"].get("zone_priorities") or []
    if not zone_scores and scan and isinstance(scan.get("summary"), dict):
        # fallback: use zone_features if present
        zf = scan["summary"].get("zones") or []
        zone_scores = fuse_zones(zf, weather_risk=weather_risk, stage_risk=stage_risk, neighbour_alert=neighbour_alert)

    # overall risk label (deterministic)
    top_priority = max((z.get("priority", 0.0) for z in zone_scores), default=0.0)
    if top_priority >= 0.7 or weather_risk >= 0.8:
        overall = "HIGH"
    elif top_priority >= 0.4 or weather_risk >= 0.5:
        overall = "MODERATE"
    else:
        overall = "LOW"

    return {
        "fieldid": fieldid,
        "overall_risk": overall,
        "top_zone_priority": top_priority,
        "weather": weather_info,
        "environmental_risk_fusion": env_fusion,
        "growth_stage": stage,
        "neighbour": neighbour,
        "zone_priorities": zone_scores[:20],
        "weights_note": "STARTING VALUES, UNVALIDATED",
        "disclaimer": "Risk is indicative, not a diagnosis. Only operator-verified findings become advice.",
    }


@router.get("/fields/{fieldid}/neighbours")
async def get_neighbours(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    h3_index = field.get("h3_index")
    if not h3_index:
        return {"neighbour_alert": 0.0, "count": 0, "items": [], "note": "Field location not set."}
    from app.services.fusion.neighbours import neighbour_cells, compute_neighbour_alert
    cells = neighbour_cells(h3_index, 2)
    res = DB().table("fields").select("fieldid,h3_index").in_("h3_index", cells).execute()
    nearby_fieldids = [r["fieldid"] for r in (res.data or [])]
    findings = []
    if nearby_fieldids:
        mem = DB().table("crop_memory").select("payload,fieldid,event_at").in_("fieldid", nearby_fieldids).eq("event_type", "verification").order("event_at", desc=True).limit(50).execute()
        for m in (mem.data or []):
            p = m.get("payload") or {}
            if p.get("decision") == "accept":
                h = next((r.get("h3_index") for r in (res.data or []) if r.get("fieldid") == m.get("fieldid")), None)
                findings.append({"h3_index": h, "verified_at": m.get("event_at")})
    return compute_neighbour_alert(h3_index, findings)


@router.get("/risk/alerts")
async def get_environmental_risk_alerts(
    lat: Optional[float] = Query(default=None, ge=-90, le=90),
    lon: Optional[float] = Query(default=None, ge=-180, le=180),
    district: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    offline_only: bool = Query(default=False),
    simulate_flood: bool = Query(default=False),
):
    """Return Environmental Risk Fusion (Open-Meteo rainfall + NDMA SACHET alerts)."""
    settings = get_settings()
    weather_raw: Optional[Dict[str, Any]] = None
    if not offline_only and lat is not None and lon is not None:
        try:
            weather_raw = await fetch_weather(lat, lon)
        except Exception:
            weather_raw = None

    sachet_res = await fetch_sachet_alerts(
        rss_url=settings.sachet_rss_url,
        api_key=settings.sachet_api_key,
        cache_ttl_minutes=settings.sachet_cache_ttl_minutes,
        offline_only=offline_only,
    )
    if simulate_flood and lat is not None and lon is not None:
        sim_alert = build_simulated_flood_scenario(lat=lat, lon=lon, district=district)
        sachet_res = {
            **sachet_res,
            "data_status": "simulated_demo",
            "is_stale": False,
            "alerts": [sim_alert, *(sachet_res.get("alerts") or [])],
        }

    return evaluate_environmental_risk_fusion(
        weather_payload=weather_raw,
        sachet_result=sachet_res,
        lat=lat,
        lon=lon,
        district=district,
        state=state,
        heavy_rain_threshold_mm=settings.heavy_rain_threshold_mm,
    )


@router.get("/fields/{fieldid}/next-check")
async def next_check(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    # simple deterministic suggestion
    stage = get_growth_stage(field.get("planting_date"))
    scans = DB().table("scans").select("*").eq("fieldid", fieldid).order("created_at", desc=True).limit(1).execute()
    scan = (scans.data or [None])[0]
    suggested_days = 7
    if stage.get("stage") in ("tuber_initiation", "bulking"):
        suggested_days = 5
    reason = [f"Crop stage: {stage.get('stage')}", "Routine monitoring interval (starting rule)"]
    if scan and isinstance(scan.get("summary"), dict):
        priorities = scan["summary"].get("zone_priorities") or []
        high = [z for z in priorities if z.get("band") == "escalate"]
        if high:
            suggested_days = 3
            reason.insert(0, "High-priority zones found in last scan")
    return {
        "fieldid": fieldid,
        "suggested_in_days": suggested_days,
        "suggested_zones": (scan or {}).get("summary", {}).get("zone_priorities", [])[:5] if scan else [],
        "reason": reason,
        "requires_operator_approval": True,
        "note": "Suggestion only. Operator approves the next scan plan."
    }
