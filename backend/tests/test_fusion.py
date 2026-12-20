from datetime import date

from app.services.fusion.risk import compute_zone_priority, fuse_zones
from app.services.fusion.stage import get_growth_stage


def test_fuse_zones_ranks_higher_anomaly_first():
    zones = [
        {"zone_id": "low", "anomaly_score": 0.1, "change_score": 0.0, "days_since_checked": 1},
        {"zone_id": "high", "anomaly_score": 0.9, "change_score": 0.5, "days_since_checked": 10},
    ]
    out = fuse_zones(zones, weather_risk=0.5, stage_risk=0.5, neighbour_alert=0.2)
    assert out[0]["zone_id"] == "high"
    assert out[0]["priority"] > out[1]["priority"]
    assert out[0]["band"] in {"review", "escalate"}
    assert len(out[0]["why"]) <= 3


def test_priority_band_thresholds():
    p = compute_zone_priority(zone_id="z", anomaly=0.9, change=0.9, weather_risk=0.9, stage_risk=0.9, neighbour_alert=0.9, days_since_checked=14)
    assert p.priority >= 0.7
    assert p.band == "escalate"
    p2 = compute_zone_priority(zone_id="z2", anomaly=0.0, change=0.0, weather_risk=0.0, stage_risk=0.0, neighbour_alert=0.0, days_since_checked=0)
    assert p2.band == "monitor"


def test_growth_stage_from_planting_date():
    # 50 days ago -> tuber initiation (46-70)
    from datetime import timedelta
    planting = (date.today() - timedelta(days=50)).isoformat()
    s = get_growth_stage(planting, today=date.today())
    assert s["stage"] == "tuber_initiation"
    assert s["days_since_planting"] == 50
