"""Unit tests for dryness_fusion.py and water_rules.json."""
from __future__ import annotations

import json
import re

from engine.config import load_config
from engine.core.dryness_fusion import compute_dryness_fusion


def _make_dryness(dominant: str, *, usable: bool = True):
    return {
        "usable": usable,
        "calibrated": False,
        "calibration_label": "uncalibrated estimate",
        "dominant_state": dominant,
        "confidence": "some",
        "zones": [{"zone_id": "Z1A", "dominant_state": dominant, "confidence": "some"}],
    }


def _make_weather(*, past_rain_days=None, fut_rain_days=None, et0_per_day=3.5, status="ok"):
    if status == "missing":
        return {"status": "missing", "label": "weather unknown"}
    past_rain = past_rain_days or [0.0] * 7
    fut_rain = fut_rain_days or [0.0] * 3
    return {
        "status": status,
        "label": "cached weather",
        "fetched_at": "2026-12-24T12:00:00Z",
        "age_hours": 1.0,
        "soil_moisture": 0.22,
        "soil_moisture_label": "ok",
        "indicators": {},
        "charts": {
            "past_daily": [
                {"date": f"2026-12-{18 + i:02d}", "rain_mm": r, "et0_mm": et0_per_day}
                for i, r in enumerate(past_rain)
            ],
            "forecast_daily": [
                {"date": f"2026-12-{25 + i:02d}", "rain_mm": r, "et0_mm": et0_per_day}
                for i, r in enumerate(fut_rain)
            ],
            "past_hourly": [{"temp_c": 26.0}, {"temp_c": 36.0}],
        },
    }


def _check_no_forbidden_water_words(res):
    blob = json.dumps(res).lower()
    for pat in (r"\blitres?\b", r"\bhours of watering\b", r"\bdoses?\b", r"\bconfirmed\b"):
        assert not re.search(pat, blob), f"Forbidden wording matched {pat}"


def test_decision_matrix_all_rows():
    cfg = load_config()
    # 1. likely dry + little rain + high ET0 -> Water soon
    r1 = compute_dryness_fusion(cfg, dryness=_make_dryness("likely dry"),
                                weather=_make_weather(past_rain_days=[0]*7, et0_per_day=4.0))
    assert r1["matched_rule_id"] == "dry_little_rain_high_et0"
    assert r1["card_label"] == "Water soon"
    _check_no_forbidden_water_words(r1)

    # 2. likely dry + recent rain 1-2d -> check deeper first
    r2 = compute_dryness_fusion(cfg, dryness=_make_dryness("likely dry"),
                                weather=_make_weather(past_rain_days=[0, 0, 0, 0, 0, 6.0, 2.0]))
    assert r2["matched_rule_id"] == "dry_recent_rain"
    assert "check deeper" in r2["card_label"].lower()

    # 3. likely dry + forecast rain 1-2d -> Wait and look again
    r3 = compute_dryness_fusion(cfg, dryness=_make_dryness("likely dry"),
                                weather=_make_weather(past_rain_days=[0]*7, fut_rain_days=[8.0, 2.0, 0.0]))
    assert r3["matched_rule_id"] == "dry_forecast_rain"
    assert r3["action"] == "Wait"

    # 4. ok + dry spell + sensitive stage -> Check by hand
    r4 = compute_dryness_fusion(cfg, dryness=_make_dryness("ok"),
                                weather=_make_weather(past_rain_days=[0]*7),
                                stage={"stage": "tuber_bulking", "risk_factor": 0.8})
    assert r4["matched_rule_id"] == "ok_dry_spell_sensitive"
    assert r4["card_label"] == "Check by hand"

    # 5. likely wet + heavy recent rain -> Wait, check drainage
    r5 = compute_dryness_fusion(cfg, dryness=_make_dryness("likely wet"),
                                weather=_make_weather(past_rain_days=[0, 0, 0, 0, 8.0, 6.0, 2.0]))
    assert r5["matched_rule_id"] == "wet_heavy_rain"
    assert "drainage" in r5["card_label"].lower()

    # 6. possible standing water or shadow -> Go and look
    r6 = compute_dryness_fusion(cfg, dryness=_make_dryness("possible standing water or shadow"),
                                weather=_make_weather())
    assert r6["matched_rule_id"] == "water_or_shadow_any"
    assert r6["action"] == "Check on site"

    # 7. soil not visible + dry spell -> Weather-only estimate, low confidence
    r7 = compute_dryness_fusion(cfg, dryness=_make_dryness("soil not visible", usable=False),
                                weather=_make_weather(past_rain_days=[0]*7))
    assert r7["matched_rule_id"] == "hidden_dry_spell"
    assert r7["confidence"] == "weak"

    # 8. soil not visible + recent rain -> Wait
    r8 = compute_dryness_fusion(cfg, dryness=_make_dryness("soil not visible", usable=False),
                                weather=_make_weather(past_rain_days=[0, 0, 0, 0, 0, 8.0, 0.0]))
    assert r8["matched_rule_id"] == "hidden_recent_rain"
    assert r8["action"] == "Wait"


def test_weather_unknown_skips_weather_terms():
    cfg = load_config()
    res = compute_dryness_fusion(cfg, dryness=_make_dryness("likely dry"),
                                 weather=_make_weather(status="missing"))
    assert res["weather_summary"]["available"] is False
    assert res["weather_summary"]["label"] == "weather unknown"
    assert res["confidence"] == "weak"
    assert "not measured here" in res["modelled_soil_moisture_note"] or "unknown" in res["modelled_soil_moisture_note"]
    assert res["agronomist_reviewed"] is False
    assert res["rules_label"] == "rules not yet reviewed"
    _check_no_forbidden_water_words(res)
