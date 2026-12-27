import json
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query

from app.config import get_settings
from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user
from app.services.fusion.stage import get_growth_stage

router = APIRouter(tags=["advice"])
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def _load(name: str) -> Dict[str, Any]:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8-sig"))


@router.get("/fields/{fieldid}/plan")
def get_budget_plan(
    fieldid: int,
    budget: str = Query(default="low", pattern="^(low|medium|high)$"),
    problem: str = Query(default="possible_late_blight"),
    user: AuthUser = Depends(get_current_user),
):
    field = assert_farmer_owns_field(user, fieldid)
    stage = get_growth_stage(field.get("planting_date"))
    rules = _load("advice_rules.json")

    # find matching rule
    match = None
    for r in rules.get("rules", []):
        if r.get("problem") == problem and r.get("budget") == budget:
            stage_match = r.get("stage") in (stage.get("stage"), "any")
            if stage_match:
                match = r
                break
    # fallback to any stage
    if not match:
        for r in rules.get("rules", []):
            if r.get("problem") == problem and r.get("budget") == budget:
                match = r
                break

    fallback = rules.get("fallback", {})
    if not match or not match.get("reviewed", False):
        return {
            "fieldid": fieldid,
            "budget": budget,
            "problem": problem,
            "growth_stage": stage.get("stage"),
            "advice_available": False,
            "message": fallback.get("message", "Ask your operator or Kisan Call Centre (1800-180-1551) for locally approved guidance."),
            "rule": match,
            "reviewed": False,
            "disclaimer": "No pesticide doses are provided. Follow label and local agronomist guidance.",
        }

    return {
        "fieldid": fieldid,
        "budget": budget,
        "problem": problem,
        "growth_stage": stage.get("stage"),
        "advice_available": True,
        "product_type": match.get("product_type"),
        "non_chemical_options": match.get("non_chemical", []),
        "source": match.get("source"),
        "reviewed_by": match.get("reviewed_by"),
        "reviewed": True,
        "disclaimer": "Product type only, no dose. Buy from licensed sellers and read the label. Follow local agronomist/KVK guidance.",
    }


@router.get("/fields/{fieldid}/market")
async def get_market_info(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    settings = get_settings()
    stage = get_growth_stage(field.get("planting_date"))

    # Harvest timing (deterministic from stage)
    harvest_note = "Harvest timing depends on crop maturity and local conditions."
    if stage.get("stage") == "maturity":
        harvest_note = "Crop is in maturity stage. Check local mandi prices and storage options before selling."
    elif stage.get("stage") == "bulking":
        harvest_note = "Crop is in bulking stage. Harvest is not immediate; monitor prices and weather."

    market_data = None
    market_error = None
    if settings.data_gov_api_key:
        try:
            # Agmarknet resource - TO VERIFY current resource ID on data.gov.in
            url = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
            params = {
                "api-key": settings.data_gov_api_key,
                "format": "json",
                "limit": 10,
                "filters[commodity]": "Potato",
            }
            if field.get("state"):
                params["filters[state]"] = field["state"]
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.get(url, params=params)
                resp.raise_for_status()
                market_data = resp.json()
        except Exception as e:
            market_error = "Market price service unavailable right now."

    result = {
        "fieldid": fieldid,
        "growth_stage": stage.get("stage"),
        "harvest_note": harvest_note,
        "market_data": None,
        "market_status": "ok" if market_data else "unavailable",
        "disclaimer": "Prices are uncertain and for information only. This is not financial advice. Never a promise of better price.",
        "options_to_consider": [
            "Check nearby mandi prices on the day you plan to sell.",
            "If you have cold storage access, compare storage cost vs expected price trend.",
            "If you have loan pressure, factor repayment timing into your decision.",
        ],
    }
    if market_data:
        records = market_data.get("records") or []
        # return a small, honest summary (no fabricated trends)
        result["market_data"] = {
            "records_count": len(records),
            "sample_records": records[:5],
            "source": "data.gov.in Agmarknet (TO VERIFY resource id/coverage)",
        }
    else:
        result["message"] = market_error or "Market API key not configured. No price data available."
    return result


@router.get("/fields/{fieldid}/stores")
def get_stores(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    stores = _load("stores.json").get("stores", [])
    # rank by distance if field has lat/lon
    lat = field.get("lat")
    lon = field.get("long")
    out = []
    for s in stores:
        item = dict(s)
        if lat is not None and lon is not None and s.get("lat") is not None and s.get("lon") is not None:
            item["distance_km"] = round(_haversine_km(float(lat), float(lon), float(s["lat"]), float(s["lon"])), 2)
        else:
            item["distance_km"] = None
        out.append(item)
    out.sort(key=lambda x: (x["distance_km"] is None, x["distance_km"] or 9999))
    return {
        "items": out,
        "note": "Ranked by distance and verification only. Never by payment. Call to check stock. Buy from licensed sellers and read the label.",
    }


def _haversine_km(lat1, lon1, lat2, lon2):
    from math import radians, sin, cos, asin, sqrt
    lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
    return 2 * 6371 * asin(sqrt(sin((lat2-lat1)/2)**2 + cos(lat1)*cos(lat2)*sin((lon2-lon1)/2)**2))
