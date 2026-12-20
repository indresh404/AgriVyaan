"""Weather risk (Open-Meteo fetch + deterministic blight-risk rules)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional

import httpx

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "blight_weather_rules.json"


def _load_rules() -> Dict[str, Any]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


async def fetch_weather(lat: float, lon: float) -> Dict[str, Any]:
    """Fetch recent weather from Open-Meteo (no key). Returns raw summary."""
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,relative_humidity_2m,precipitation",
        "past_days": 3,
        "forecast_days": 2,
        "timezone": "auto",
    }
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


def compute_weather_risk(weather: Dict[str, Any]) -> Dict[str, Any]:
    """Compute blight weather risk from Open-Meteo hourly data.

    Uses rules from data/blight_weather_rules.json. Returns risk 0-1 and reasons.
    If rules are not agronomist-reviewed, marks reviewed=false.
    """
    rules = _load_rules()
    reviewed = bool(rules.get("agronomist_reviewed", False))
    hourly = weather.get("hourly", {})
    temps = hourly.get("temperature_2m") or []
    hums = hourly.get("relative_humidity_2m") or []
    if not temps or not hums:
        return {"weather_risk": 0.0, "reasons": ["Weather data unavailable"], "reviewed": reviewed, "status": "no_data"}

    avg_temp = sum(t for t in temps if t is not None) / max(1, len([t for t in temps if t is not None]))
    avg_hum = sum(h for h in hums if h is not None) / max(1, len([h for h in hums if h is not None]))
    max_hum = max((h for h in hums if h is not None), default=0)
    # simple wetness proxy: hours with humidity >= 90
    wet_hours = sum(1 for h in hums if h is not None and h >= rules["late_blight"]["humidity_high_pct"])

    reasons = []
    # Late blight: cool + very humid
    lb = rules["late_blight"]
    late_risk = lb["risk_low"]
    if lb["temp_cool_min_c"] <= avg_temp <= lb["temp_cool_max_c"] and max_hum >= lb["humidity_high_pct"]:
        late_risk = lb["risk_high"]
        reasons.append("Cool temperatures with very high humidity (late blight can favour these conditions)")
    elif max_hum >= lb["humidity_high_pct"] or wet_hours >= lb["leaf_wetness_hours_min"]:
        late_risk = lb["risk_moderate"]
        reasons.append("High humidity periods observed")

    # Early blight: warm + moderate humidity
    eb = rules["early_blight"]
    early_risk = eb["risk_low"]
    if eb["temp_warm_min_c"] <= avg_temp <= eb["temp_warm_max_c"] and avg_hum >= eb["humidity_moderate_pct"]:
        early_risk = eb["risk_high"]
        reasons.append("Warm and humid conditions (early blight can favour these conditions)")
    elif avg_hum >= eb["humidity_moderate_pct"]:
        early_risk = eb["risk_moderate"]

    risk = max(late_risk, early_risk)
    if not reasons:
        reasons.append("No strong blight-favouring weather pattern detected in recent data")

    return {
        "weather_risk": round(float(risk), 3),
        "avg_temp_c": round(avg_temp, 1),
        "avg_humidity_pct": round(avg_hum, 1),
        "max_humidity_pct": round(max_hum, 1),
        "wet_hours_proxy": wet_hours,
        "reasons": reasons,
        "reviewed": reviewed,
        "status": "ok",
        "note": "Weather risk is indicative, not a diagnosis." + (" Rules are unreviewed." if not reviewed else ""),
    }
