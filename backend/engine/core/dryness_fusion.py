"""Weather + growth stage + surface dryness fusion and water card.

Reads rules from `data/water_rules.json` (marked agronomist_reviewed: false).
Never outputs litres, hours of watering, moisture percentages, doses, or
"confirmed" wording. Modelled soil moisture is shown only as an extra line
("model value for the area, not measured here"), never as the deciding input.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from .util import load_data_json, parse_date, rnd


def summarize_weather_for_water(cfg, weather: Dict[str, Any], *, last_watering_date: Optional[str] = None, anchor_date: Optional[str] = None) -> Dict[str, Any]:
    """Derive rain, dry-spell, water balance, forecast rain, and heat hours from cached weather."""
    if not weather or weather.get("status") == "missing":
        return {
            "available": False,
            "label": "weather unknown",
            "fetched_at": None,
            "age_hours": None,
            "rain_last_3d_mm": None,
            "rain_last_7d_mm": None,
            "days_since_rain": None,
            "dry_spell_days": None,
            "water_balance_mm": None,
            "forecast_rain_2d_mm": None,
            "heat_hours": None,
            "modelled_soil_moisture_note": "unknown (weather not fetched)",
        }

    rules_data = load_data_json(cfg, "water_rules.json") or {}
    thr = rules_data.get("thresholds") or {}
    rain_day_thr = float(thr.get("rain_day_threshold_mm", 1.0))
    heat_thr = float(thr.get("heat_flag_c", 35.0))

    ind = weather.get("indicators") or {}
    charts = weather.get("charts") or {}
    past_daily = charts.get("past_daily") or []
    fut_daily = charts.get("forecast_daily") or []
    past_hourly = charts.get("past_hourly") or []

    rain_7d = ind.get("rain_7d_mm")
    if rain_7d is None and past_daily:
        rain_7d = sum(float(d.get("rain_mm") or 0.0) for d in past_daily[-7:])
    rain_3d = sum(float(d.get("rain_mm") or 0.0) for d in past_daily[-3:]) if past_daily else ind.get("rain_3d_mm")
    rain_2d = sum(float(d.get("rain_mm") or 0.0) for d in past_daily[-2:]) if past_daily else ind.get("rain_2d_mm")

    et0_7d = ind.get("et0_7d_mm")
    if et0_7d is None and past_daily:
        et0_7d = sum(float(d.get("et0_mm") or 0.0) for d in past_daily[-7:])
    et0_3d = sum(float(d.get("et0_mm") or 0.0) for d in past_daily[-3:]) if past_daily else ind.get("et0_3d_mm")

    # Days since last rain >= rain_day_thr
    days_since_rain: Optional[int] = None
    if past_daily:
        for idx, d in enumerate(reversed(past_daily)):
            if float(d.get("rain_mm") or 0.0) >= rain_day_thr:
                days_since_rain = idx
                break
        if days_since_rain is None:
            days_since_rain = len(past_daily)

    dry_spell = ind.get("dry_spell_days")
    if dry_spell is None:
        dry_spell = days_since_rain

    # Water balance since last watering (or over available past window)
    balance_mm = ind.get("water_balance_mm")
    if past_daily:
        ref_d = parse_date(last_watering_date) if last_watering_date else None
        rows = past_daily
        if ref_d is not None:
            filt = [d for d in past_daily if (parse_date(d.get("date")) or date.min) >= ref_d]
            if filt:
                rows = filt
        r_sum = sum(float(d.get("rain_mm") or 0.0) for d in rows)
        e_sum = sum(float(d.get("et0_mm") or 0.0) for d in rows)
        balance_mm = r_sum - e_sum

    forecast_rain_2d = ind.get("forecast_rain_2d_mm")
    if forecast_rain_2d is None and fut_daily:
        forecast_rain_2d = sum(float(d.get("rain_mm") or 0.0) for d in fut_daily[:2])

    heat_hours = ind.get("heat_hours")
    if heat_hours is None and past_hourly:
        heat_hours = sum(1 for h in past_hourly if h.get("temp_c") is not None and float(h["temp_c"]) >= heat_thr)

    sm_val = weather.get("soil_moisture")
    sm_lbl = weather.get("soil_moisture_label") or "unknown"
    sm_note = (
        f"model value for the area, not measured here ({sm_lbl})"
        if sm_val is not None else "model value for the area, not measured here (unknown)"
    )

    return {
        "available": True,
        "label": weather.get("label", "cached weather"),
        "fetched_at": weather.get("fetched_at"),
        "age_hours": weather.get("age_hours"),
        "rain_last_2d_mm": rnd(rain_2d, 1) if rain_2d is not None else None,
        "rain_last_3d_mm": rnd(rain_3d, 1) if rain_3d is not None else None,
        "rain_last_7d_mm": rnd(rain_7d, 1) if rain_7d is not None else None,
        "et0_last_3d_mm": rnd(et0_3d, 1) if et0_3d is not None else None,
        "et0_last_7d_mm": rnd(et0_7d, 1) if et0_7d is not None else None,
        "days_since_rain": days_since_rain,
        "dry_spell_days": dry_spell,
        "water_balance_mm": rnd(balance_mm, 1) if balance_mm is not None else None,
        "forecast_rain_2d_mm": rnd(forecast_rain_2d, 1) if forecast_rain_2d is not None else None,
        "heat_hours": int(heat_hours) if heat_hours is not None else 0,
        "modelled_soil_moisture_note": sm_note,
    }


def _classify_weather_condition(image_state: str, wsum: Dict[str, Any], thr: Dict[str, Any], stage: Dict[str, Any]) -> str:
    if image_state == "possible standing water or shadow":
        return "any"
    if not wsum.get("available"):
        return "other"

    r2 = float(wsum.get("rain_last_2d_mm") or 0.0)
    r3 = float(wsum.get("rain_last_3d_mm") or 0.0)
    et0_3 = float(wsum.get("et0_last_3d_mm") or 0.0)
    fc2 = float(wsum.get("forecast_rain_2d_mm") or 0.0)
    dry_days = int(wsum.get("dry_spell_days") or 0)
    sensitive = float(stage.get("risk_factor") or 0.0) >= 0.6 or str(stage.get("stage", "")).lower() in {"tuber_initiation", "tuber_bulking", "flowering"}

    if image_state == "likely dry":
        if r2 >= float(thr.get("recent_rain_2d_mm", 5.0)):
            return "recent_rain_1_2d"
        if fc2 >= float(thr.get("forecast_rain_2d_mm", 5.0)):
            return "forecast_rain_1_2d"
        if r3 <= float(thr.get("little_rain_3d_mm", 2.0)) and et0_3 >= float(thr.get("high_et0_3d_mm", 8.0)):
            return "little_rain_high_et0"
        return "other"

    if image_state == "ok":
        if dry_days >= int(thr.get("dry_spell_days", 3)) and sensitive:
            return "dry_spell_sensitive_stage"
        return "other"

    if image_state == "likely wet":
        if r3 >= float(thr.get("heavy_rain_3d_mm", 12.0)):
            return "heavy_recent_rain"
        return "other"

    if image_state == "soil not visible":
        if r2 >= float(thr.get("recent_rain_2d_mm", 5.0)):
            return "recent_rain_1_2d"
        if dry_days >= int(thr.get("dry_spell_days", 3)):
            return "dry_spell"
        return "other"

    return "other"


def _match_rule(rules: List[Dict[str, Any]], image_state: str, weather_cond: str) -> Dict[str, Any]:
    for r in rules:
        if r.get("image_state") == image_state and r.get("weather_condition") == weather_cond:
            return r
    for r in rules:
        if r.get("image_state") == image_state and r.get("weather_condition") == "other":
            return r
    return {
        "id": "fallback_unknown",
        "action": "Not enough information",
        "card_label": "Not enough information",
        "reason": "Not enough data to decide on watering.",
        "source": "STARTING VALUE",
        "agronomist_reviewed": False,
    }


def compute_dryness_fusion(
    cfg,
    *,
    dryness: Dict[str, Any],
    weather: Dict[str, Any],
    stage: Optional[Dict[str, Any]] = None,
    crop: Optional[Dict[str, Any]] = None,
    last_watering_date: Optional[str] = None,
    anchor_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Fuse surface dryness + weather + growth stage into crop and zone water cards."""
    rules_doc = load_data_json(cfg, "water_rules.json") or {}
    thr = rules_doc.get("thresholds") or {}
    rules = rules_doc.get("rules") or []
    stage = stage or {"stage": "unknown", "risk_factor": 0.5}
    crop = crop or {}

    wsum = summarize_weather_for_water(cfg, weather, last_watering_date=last_watering_date, anchor_date=anchor_date)
    crop_state = dryness.get("dominant_state", "soil not visible") if dryness.get("usable") else "soil not visible"
    crop_wcond = _classify_weather_condition(crop_state, wsum, thr, stage)
    matched = _match_rule(rules, crop_state, crop_wcond)

    # Confidence: lowered if weather is missing or soil is not visible or uncalibrated
    if crop_state == "soil not visible" and not wsum.get("available"):
        conf = "weak"
    elif crop_state == "soil not visible" or not wsum.get("available"):
        conf = "weak"
    else:
        conf = dryness.get("confidence", "weak")
        if conf == "clear difference" and not dryness.get("calibrated"):
            conf = "some"

    # Per-zone water cards + dryness stress score (0..1) for fusion
    zone_cards: List[Dict[str, Any]] = []
    dryness_stress_by_zone: Dict[str, float] = {}
    for z in dryness.get("zones") or []:
        zstate = z.get("dominant_state", "soil not visible")
        zwcond = _classify_weather_condition(zstate, wsum, thr, stage)
        zrule = _match_rule(rules, zstate, zwcond)
        stress = 0.0
        if zstate == "likely dry":
            stress = 0.85 if zwcond == "little_rain_high_et0" else 0.65
        elif zstate == "possible standing water or shadow":
            stress = 0.55
        elif zstate == "ok":
            stress = 0.30 if zwcond == "dry_spell_sensitive_stage" else 0.10
        elif zstate == "likely wet":
            stress = 0.25 if zwcond == "heavy_recent_rain" else 0.05
        dryness_stress_by_zone[z["zone_id"]] = round(stress, 3)
        zone_cards.append({
            "zone_id": z["zone_id"],
            "image_state": zstate,
            "weather_condition": zwcond,
            "rule_id": zrule.get("id"),
            "action": zrule.get("action"),
            "card_label": zrule.get("card_label"),
            "reason": zrule.get("reason"),
            "confidence": z.get("confidence", "weak") if wsum.get("available") else "weak",
            "dryness_stress": round(stress, 3),
        })

    # Three-word moisture note for health.json
    if crop_state in ("likely dry", "ok", "likely wet"):
        moisture_note = crop_state
    else:
        moisture_note = "unknown"

    return {
        "status": "ok",
        "agronomist_reviewed": bool(rules_doc.get("agronomist_reviewed", False)),
        "rules_label": "rules not yet reviewed",
        "calibration_label": dryness.get("calibration_label", "uncalibrated estimate"),
        "image_state": crop_state,
        "weather_condition": crop_wcond,
        "matched_rule_id": matched.get("id"),
        "action": matched.get("action", "Not enough information"),
        "card_label": matched.get("card_label", "Not enough information"),
        "reason": matched.get("reason", ""),
        "confidence": conf,
        "moisture_note": moisture_note,
        "irrigation_type": crop.get("irrigation_type", "unknown"),
        "last_watering_date": last_watering_date or "unknown",
        "growth_stage": stage.get("stage", "unknown"),
        "weather_summary": wsum,
        "modelled_soil_moisture_note": wsum.get("modelled_soil_moisture_note"),
        "zones": zone_cards,
        "dryness_stress_by_zone": dryness_stress_by_zone,
        "limits_note": "Surface only. Shadows, soil type and canopy affect this. Not a moisture measurement.",
    }
