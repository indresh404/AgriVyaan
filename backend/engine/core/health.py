"""Crop health card: growth stage, condition, spots, water, pest, weather risk,
next steps, plain-language summaries and unknowns.

Nothing here is a diagnosis. Sentences in the summaries are kept short (max 8
words) and the English summary is checked with textstat (Fog target ~6,
tolerance in config.yaml).
"""
from __future__ import annotations

import threading
from typing import Any, Dict, List, Optional

from .util import rnd

NO_HARVEST_NOTE = "No harvest window and no yield figure are estimated by this engine."

# textstat pulls in nltk, which can take 8-15 s to import on a cold disk cache.
# The import and a warm-up call run in a daemon thread started at the beginning
# of analyze so the wait overlaps the image analysis steps.
_PRELOAD = {"started": False, "done": threading.Event(), "error": None, "module": None}
_PRELOAD_LOCK = threading.Lock()


def _preload_worker() -> None:
    try:
        import textstat

        textstat.gunning_fog("Green cover is low. This may be stress.")
        _PRELOAD["module"] = textstat
    except Exception as exc:  # noqa: BLE001
        _PRELOAD["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        _PRELOAD["done"].set()


def start_preload() -> None:
    """Start importing/warming textstat in the background (idempotent)."""
    with _PRELOAD_LOCK:
        if _PRELOAD["started"]:
            return
        _PRELOAD["started"] = True
        threading.Thread(target=_preload_worker, name="textstat-preload", daemon=True).start()


def _sentence_words(text: str) -> List[int]:
    import re

    parts = [p for p in re.split(r"[.!?]+", text) if p.strip()]
    return [len(p.split()) for p in parts]


def readability(text: str) -> Dict[str, Any]:
    out: Dict[str, Any] = {"textstat_available": False}
    try:
        if _PRELOAD["started"]:
            _PRELOAD["done"].wait(timeout=120.0)
        textstat = _PRELOAD.get("module")
        if textstat is None:
            if _PRELOAD.get("error"):
                raise RuntimeError(_PRELOAD["error"])
            import textstat  # noqa: F811
        out.update({
            "textstat_available": True,
            "flesch_reading_ease": round(float(textstat.flesch_reading_ease(text)), 2),
            "gunning_fog": round(float(textstat.gunning_fog(text)), 2),
            "flesch_kincaid_grade": round(float(textstat.flesch_kincaid_grade(text)), 2),
            "words": int(textstat.lexicon_count(text)),
            "sentences": int(textstat.sentence_count(text)),
            "syllables_per_word": round(float(textstat.syllable_count(text)) / max(1, int(textstat.lexicon_count(text))), 3),
        })
    except Exception as exc:  # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {exc}"
    return out


def build_summaries(cfg, *, stage1: Dict[str, Any], stage2: Dict[str, Any], weather: Dict[str, Any],
                    change: Dict[str, Any], soil: Optional[Dict[str, Any]], stage: Dict[str, Any]) -> Dict[str, Any]:
    summary = stage1.get("summary") or {}
    areas = int(summary.get("poor_area_count") or 0)
    total_m2 = float(summary.get("poor_area_total_m2") or 0.0)
    green = float(summary.get("green_pct") or 0.0)
    closeups = stage2.get("closeups") or []
    spots_total = int(sum(1 for c in closeups if int(c.get("spot_count") or 0) > 0))
    max_aff = max([float(c.get("affected_share_pct") or 0.0) for c in closeups], default=0.0)
    weather_missing = weather.get("status") == "missing"
    advice = (weather.get("water_advice") or {}).get("action", "unknown")
    risk = ((weather.get("blight") or {}).get("weather_risk"))
    change_status = change.get("status")

    en_parts: List[str] = []
    if areas > 0:
        en_parts.append(f"{areas} weak crop areas were seen.")
        en_parts.append(f"They cover {total_m2:.0f} square metres.")
    else:
        en_parts.append("No weak crop areas were found.")
    en_parts.append(f"Green cover is {green:.0f} percent.")
    en_parts.append("This may be stress, not disease.")
    if change_status == "ok":
        worse = int((change.get("summary") or {}).get("worse") or 0)
        if worse > 0:
            en_parts.append(f"{worse} zones look worse than before.")
        else:
            en_parts.append("No zone looks worse than before.")
    if weather_missing:
        en_parts.append("Weather data is unknown now.")
        en_parts.append("No weather rules were run.")
    else:
        if advice == "Water now":
            en_parts.append("Water advice says water now.")
        elif advice == "Enough":
            en_parts.append("Water advice says water is enough.")
        elif advice == "Wait":
            en_parts.append("Water advice says wait and check.")
        else:
            en_parts.append("Water advice is not known.")
        if risk is not None:
            if float(risk) >= 0.45:
                en_parts.append("Weather may favour blight.")
            else:
                en_parts.append("Weather risk looks low now.")
    if soil:
        en_parts.append("Soil card is a past baseline.")
    if spots_total > 0:
        en_parts.append(f"Spots appear in {spots_total} close-up photos.")
    else:
        en_parts.append("Close-ups show no clear spots.")
    if stage.get("stage") and stage.get("stage") != "unknown":
        en_parts.append("Growth stage comes from the sowing date.")
    else:
        en_parts.append("Growth stage is unknown.")
    en_parts.append("An operator or expert must check.")
    en_text = " ".join(en_parts)

    hi_parts: List[str] = []
    if areas > 0:
        hi_parts.append(f"फसल में {areas} कमजोर हिस्से दिखे।")
    else:
        hi_parts.append("फसल में कोई कमजोर हिस्सा नहीं दिखा।")
    hi_parts.append("यह तनाव हो सकता है, रोग नहीं।")
    if weather_missing:
        hi_parts.append("मौसम की जानकारी अभी उपलब्ध नहीं है।")
    elif advice == "Water now":
        hi_parts.append("अभी पानी देने की सलाह है।")
    elif advice == "Enough":
        hi_parts.append("अभी पानी पर्याप्त लगता है।")
    elif advice == "Wait":
        hi_parts.append("पानी के लिए थोड़ा रुकें।")
    if soil:
        hi_parts.append("मिट्टी कार्ड पुराना आधार है।")
    if spots_total > 0:
        hi_parts.append("नज़दीकी तस्वीरों में कुछ धब्बे दिखे।")
    else:
        hi_parts.append("नज़दीकी तस्वीरों में साफ धब्बे नहीं दिखे।")
    hi_parts.append("किसी विशेषज्ञ से जांच कराएं।")
    hi_text = " ".join(hi_parts)

    en_words = _sentence_words(en_text)
    hi_words = [len(p.strip().split()) for p in hi_text.split("।") if p.strip()]
    fog_target = float(cfg.get("report.fog_target", 6.0))
    fog_max = float(cfg.get("report.fog_max", 8.0))
    sentence_max = int(cfg.get("report.sentence_max_words", 8))
    read = readability(en_text)
    return {
        "en": en_text,
        "hi": hi_text,
        "en_sentences": len(en_parts),
        "en_sentence_word_counts": en_words,
        "en_max_words_in_sentence": max(en_words) if en_words else 0,
        "hi_sentence_word_counts": hi_words,
        "hi_max_words_in_sentence": max(hi_words) if hi_words else 0,
        "sentence_max_words_limit": sentence_max,
        "readability_en": read,
        "fog_target": fog_target,
        "fog_max_allowed": fog_max,
        "sentence_limit_ok": bool(en_words and max(en_words) <= sentence_max and hi_words and max(hi_words) <= sentence_max),
        "note": "Short sentences in English and Hindi. Hindi readability is not scored with textstat.",
    }


def build_health(
    cfg,
    *,
    stage1: Dict[str, Any],
    stage2: Dict[str, Any],
    change: Dict[str, Any],
    weather: Dict[str, Any],
    soil: Optional[Dict[str, Any]],
    fusion: Dict[str, Any],
    causes: Dict[str, Any],
    stage: Dict[str, Any],
    model_status: List[Dict[str, Any]],
    data_sources: List[Dict[str, Any]],
    flag_weather: bool = True,
    dryness_fusion: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    summary = stage1.get("summary") or {}
    closeups = stage2.get("closeups") or []
    areas = stage1.get("areas") or []
    top_zones = fusion.get("top_three") or []
    weather_missing = weather.get("status") == "missing"
    advice = weather.get("water_advice") or {}
    blight = weather.get("blight")
    indicators = weather.get("indicators") or {}
    en_models = [m["name"] for m in model_status if m.get("enabled")]
    unknown_soil = []
    soil_values = (soil or {}).get("values") or {}

    condition = {
        "label": ("some weak areas visible (possible stress pattern)" if areas
                  else "no weak areas found by the Stage 1 rule"),
        "detail": f"{len(areas)} weak area(s), {float(summary.get('poor_area_total_m2') or 0.0):.1f} m2, "
                  f"{float(summary.get('poor_area_share_pct') or 0.0):.2f}% of the crop area. "
                  "Stage 1 shows less vegetation and colour differences, not a diagnosis.",
        "not_a_diagnosis": True,
    }

    spots = {
        "closeup_count": len(closeups),
        "closeups_with_spots": sum(1 for c in closeups if int(c.get("spot_count") or 0) > 0),
        "total_spots": int(sum(int(c.get("spot_count") or 0) for c in closeups)),
        "max_affected_share_pct": rnd(max([float(c.get("affected_share_pct") or 0.0) for c in closeups], default=0.0), 3),
        "label": "visible affected area on close-up photos, not yield loss",
        "note": "Brown or dark regions inside the plant mask in close-up frames. Three close-ups cannot measure accuracy.",
    }

    water = {
        "advice": advice.get("action", "unknown"),
        "reason": advice.get("reason", "no cached weather"),
        "rules_skipped": bool(advice.get("rules_skipped", weather_missing)),
        "soil_moisture_label": weather.get("soil_moisture_label", "unknown"),
        "last_watering_date": (advice.get("inputs") or {}).get("last_watering_date"),
        "thresholds_status": "STARTING VALUES",
        "note": "Water advice uses gridded weather data and the entered watering record; no water amount is given.",
    }

    if weather_missing:
        weather_risk = {"status": "unknown", "weather_risk": None, "reviewed_label": "unreviewed",
                        "note": "Weather rules skipped: no cached weather data."}
    else:
        weather_risk = {
            "status": (blight or {}).get("status", "unknown"),
            "weather_risk": (blight or {}).get("weather_risk"),
            "reviewed_label": (blight or {}).get("reviewed_label", "unreviewed"),
            "reasons": (blight or {}).get("reasons", []),
            "note": (blight or {}).get("note", "Weather risk is indicative, not a diagnosis. Rules are unreviewed."),
        }

    next_steps: List[Dict[str, str]] = []
    if top_zones:
        zids = ", ".join(z["zone_id"] for z in top_zones)
        next_steps.append({
            "title": f"Walk the top priority zones ({zids})",
            "detail": "Look at plants by hand and note what you see. Priority comes from STARTING VALUE fusion weights.",
            "source": "fusion ranking (not a diagnosis)",
        })
    next_steps.append({
        "title": "Have an operator or expert check the close-up spots",
        "detail": "A single photo cannot separate pest, nutrition, water or disease. Record what is seen and consider a lab test.",
        "source": "Stage 2 evidence cards",
    })
    if weather_missing:
        next_steps.append({
            "title": "Get a weather check (fetch-online)",
            "detail": "Weather is unknown offline. Run the fetch-online command while online, then analyze again.",
            "source": "offline-first rule",
        })
    elif advice.get("action") == "Water now":
        next_steps.append({
            "title": "Check soil moisture by hand, then water if dry",
            "detail": "Water advice says Water now; check by hand at root depth before acting. No water amount is given.",
            "source": "weather water advice (STARTING VALUES)",
        })
    elif advice.get("action") == "Wait":
        next_steps.append({
            "title": "Wait and re-check soil moisture",
            "detail": "Water advice says Wait. Rain or current soil moisture may be enough; check again in a day or two.",
            "source": "weather water advice (STARTING VALUES)",
        })
    else:
        next_steps.append({
            "title": "Keep the current watering plan and check again",
            "detail": "Water advice says Enough. Check topsoil by hand before the next watering.",
            "source": "weather water advice (STARTING VALUES)",
        })
    next_steps.append({
        "title": "Get a fresh soil test this season",
        "detail": "The Soil Health Card values are a baseline from about 55 days before the survey, not today's soil.",
        "source": "entered Soil Health Card values",
    })
    next_steps.append({
        "title": "Follow the printed soil card in words",
        "detail": "Use organic manure, balanced nutrients and a fresh test as written on the card. Doses and brands need local advice.",
        "source": "entered card recommendation lines (words only)",
    })
    next_steps.append({
        "title": "Ask an agronomist or KVK to review these rules",
        "detail": "Cause, blight-weather and growth-stage rules are STARTING VALUES and were not reviewed by an agronomist.",
        "source": "config.yaml and data/*.json",
    })

    summaries = build_summaries(cfg, stage1=stage1, stage2=stage2, weather=weather, change=change, soil=soil, stage=stage)

    unknowns: List[str] = []
    crop = stage1.get("crop") or {}
    for key in ("variety", "sowing_date", "irrigation_type", "village", "district"):
        val = crop.get(key, "unknown")
        if val in (None, "", "unknown"):
            unknowns.append(f"{key}: unknown")
    if "unknown" in str((stage1.get("kml") or {}).get("acres_comparison", {}).get("status", "")) or crop.get("acres_entered") is None:
        unknowns.append("acres entered in crop.json: not supplied")
    if weather_missing:
        unknowns.append("weather: unknown (no cached weather for this location)")
    elif weather.get("status") == "partial":
        unknowns.append("weather: partly cached (one of forecast/archive missing)")
    unknowns.extend(weather.get("unknowns") or [])
    if not soil:
        unknowns.append("soil card: not entered")
    else:
        for param in ("N", "P", "K", "S", "Zn", "Fe", "Cu", "Mn", "B", "pH", "EC", "OC"):
            if param not in soil_values or soil_values[param].get("value") is None:
                unknowns.append(f"soil value {param}: unknown")
        unknowns.append("soil card exact test date, lab name and card number: not supplied (only days before survey)")
    if not en_models:
        unknowns.append("trained leaf model: not enabled (no weights and metrics on disk)")
    unknowns.append("pest damage: unknown (not assessed by photos)")
    unknowns.append("yield and harvest window: not estimated")
    unknowns.append("lab test / expert confirmation: not done")
    unknowns.append("neighbour reports: not supplied (no local neighbours.json)")
    unknowns.append("Stage 2 close-up placement: " + (
        "all close-ups placed" if closeups and all((c.get("location") or {}).get("status") == "placed" for c in closeups)
        else "not all close-ups placed (location not set)"))

    verification = {
        "status": "unverified possible pattern",
        "operator_checked": False,
        "expert_checked": False,
        "lab_tested": False,
        "label": "Possible pattern only.",
        "statements": ["This is a possible pattern, not a lab test.", "No accuracy is claimed for this survey."],
        "note": "Nothing in this run confirms a disease. An operator, agronomist or lab must verify.",
    }

    return {
        "growth_stage": {
            "stage": stage.get("stage", "unknown"),
            "risk_factor": stage.get("risk_factor"),
            "days_since_planting": stage.get("days_since_planting"),
            "reviewed": bool(stage.get("reviewed", False)),
            "source": stage.get("source"),
            "note": "Growth stage rules are STARTING VALUES and need agronomist/KVK review.",
        },
        "condition": condition,
        "spots": spots,
        "water": water,
        "water_suggestion": (dryness_fusion or {}).get("action", advice.get("action", "Not enough information")),
        "moisture_note": (dryness_fusion or {}).get("moisture_note", "unknown"),
        "next_water_date": None,  # only set when an agronomist-reviewed rule exists
        "pest": {
            "status": "unknown",
            "label": "unknown (not assessed by photos)",
            "note": "No pest detection is performed; note what you see during a field walk.",
        },
        "weather_risk": weather_risk,
        "harvest_window": {"status": "unknown", "label": "not estimated", "note": NO_HARVEST_NOTE},
        "next_steps": next_steps,
        "summaries": summaries,
        "verification": verification,
        "sources": data_sources,
        "unknowns": unknowns,
        "weather": {
            "status": weather.get("status"),
            "label": weather.get("label"),
            "advice": advice.get("action", "unknown"),
            "indicators": {k: indicators.get(k) for k in ("humid_hours_72h", "rain_7d_mm", "dry_spell_days", "frost_flag", "heat_flag", "forecast_rain_3d_mm")} if indicators else None,
            "fetched_at": weather.get("fetched_at"),
            "age_hours": weather.get("age_hours"),
        },
        "change": {
            "status": change.get("status"),
            "label": change.get("label"),
            "summary": change.get("summary"),
            "origin": "compared with entered earlier scans",
        },
        "causes_summary": {
            "count": len(causes.get("causes") or []),
            "labels": [c["label"] for c in (causes.get("causes") or [])],
            "unknown": (causes.get("unknown") or {}).get("label"),
            "agronomist_reviewed": bool(causes.get("agronomist_reviewed", False)),
        },
        "disclaimer": "This is a possible pattern, not a lab test. No accuracy is claimed for this survey.",
    }
