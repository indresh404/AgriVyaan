"""Tests for missing neighbour alerts in backend zone priority fusion."""
from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from engine.config import load_config
from engine.core.fusion import compute_fusion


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
