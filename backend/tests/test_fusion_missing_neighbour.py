"""Tests for missing neighbour alerts in backend zone priority fusion."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from engine.config import load_config
from engine.core.fusion import calculate_inspection_priority, compute_fusion


def test_missing_neighbour_alerts_excluded_and_weights_preserved():
    cfg = load_config()
    stage1 = {
        "kml": {"centroid_lonlat": [82.1837, 25.9517]},
        "zones": {
            "list": [
                {"zone_id": "B4", "exg_mean": 10.0, "vari_mean": 0.01, "yellow_pct": 12.0, "brown_pct": 8.0, "green_pct": 16.36},
                {"zone_id": "A1", "exg_mean": 45.0, "vari_mean": 0.12, "yellow_pct": 1.0, "brown_pct": 0.5, "green_pct": 55.0},
            ]
        },
    }
    change = {"zones": [{"zone_id": "B4", "change_score": 0.5, "direction": "worse"}]}
    weather = {"status": "ok", "blight": {"weather_risk": 0.8}}
    stage = {"risk_factor": 0.8}

    out = compute_fusion(
        cfg,
        stage1=stage1,
        change=change,
        weather=weather,
        stage=stage,
        last_checked_iso="2026-12-23T09:30:00+00:00",
        anchor_iso="2026-12-26",
        neighbours_path=None,
        dryness_fusion=None,
    )

    assert out["neighbour"]["available"] is False
    assert out["neighbour"]["label"] == "Unavailable · Excluded from this run"
    assert out["neighbour"]["neighbour_alert"] == 0.0
    # Configured weight must remain in configuration (not silently renormalised)
    assert out["weights"]["neighbour"] == 0.15

    b4 = next(z for z in out["zones"] if z["zone_id"] == "B4")
    w = out["weights"]
    c = b4["components"]
    expected = round(
        w["anomaly"] * c["anomaly"]
        + w["change"] * c["change"]
        + w["weather"] * c["weather_risk"]
        + w["stage"] * c["stage_risk"]
        + w["neighbour"] * 0.0
        + w["recency"] * c["days_since_checked_norm"],
        4,
    )
    assert b4["priority"] == expected
    assert c["neighbour_alert"] == 0.0


def test_survey_closeups_soil_linking_and_idempotent_priority():
    import json

    eval_path = BACKEND_DIR / "ml" / "evaluations" / "survey_closeups_inference.json"
    data = json.loads(eval_path.read_text(encoding="utf-8"))
    items = {item["image_id"]: item for item in data["items"]}

    # 1.png & 2.png retain healthy_on_inspection and receive 0.0 priority boost
    for key in ("Survey Images/1.png", "Survey Images/2.png"):
        it = items[key]
        assert it["operator_review"]["status"] == "healthy_on_inspection"
        res = calculate_inspection_priority(
            base_priority=0.5554,
            operator_review_status=it["operator_review"]["status"],
            image_zone_id=it["operator_review"]["zone_id"],
            soil_data=it["soil_data"],
        )
        assert res["operator_adjustment"] == 0.0
        assert res["soil_adjustment"] == 0.0
        assert res["zone_score_modified"] is False

    # 3.png retains suspected_disease + linked Zone B4 soil stress (0.5554 -> 0.7754)
    it3 = items["Survey Images/3.png"]
    assert it3["operator_review"]["status"] == "suspected_disease"
    assert it3["model_score"] == 0.771646
    res1 = calculate_inspection_priority(
        base_priority=0.5554,
        operator_review_status=it3["operator_review"]["status"],
        image_zone_id=it3["operator_review"]["zone_id"],
        soil_data=it3["soil_data"],
    )
    res2 = calculate_inspection_priority(
        base_priority=0.5554,
        operator_review_status=it3["operator_review"]["status"],
        image_zone_id=it3["operator_review"]["zone_id"],
        soil_data=it3["soil_data"],
    )
    assert res1 == res2  # idempotent
    assert res1["base_priority"] == 0.5554
    assert res1["operator_adjustment"] == 0.12
    assert res1["soil_adjustment"] == 0.10
    assert res1["final_priority"] == 0.7754
    assert res1["final_band"] == "escalate"

    # Unlinked zone soil data does not affect score
    unlinked = calculate_inspection_priority(
        base_priority=0.5554,
        operator_review_status="suspected_disease",
        image_zone_id="A1",
        soil_data=it3["soil_data"],
    )
    assert unlinked["soil_status"] == "unlinked_zone"
    assert unlinked["soil_adjustment"] == 0.0
    assert unlinked["final_priority"] == 0.6754

    # Missing soil data does not increase or decrease risk
    missing_soil = calculate_inspection_priority(
        base_priority=0.5554,
        operator_review_status="suspected_disease",
        image_zone_id="B4",
        soil_data={"available": False, "zone_id": "B4"},
    )
    assert missing_soil["soil_status"] == "unavailable"
    assert missing_soil["soil_adjustment"] == 0.0
    assert missing_soil["final_priority"] == 0.6754
