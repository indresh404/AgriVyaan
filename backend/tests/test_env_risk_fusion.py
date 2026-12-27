"""Tests for Environmental Risk Fusion (Open-Meteo rainfall + NDMA SACHET RSS)."""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault("ENABLE_HF_CLASSIFIER", "false")

from app.main import create_app
from app.services.fusion.env_risk import (
    evaluate_environmental_risk_fusion,
    fetch_sachet_alerts,
    match_alerts_to_field,
    parse_sachet_xml,
    write_sachet_cache,
)


def test_expired_alerts_and_nearby_unaffected_fields():
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    alerts = [
        {
            "alert_id": "expired-1",
            "hazard_type": "cyclone",
            "title": "Old Cyclone",
            "reason": "Expired alert",
            "affected_area": "Pratapgarh",
            "source_link": "https://sachet.ndma.gov.in/",
            "issue_time": (now - timedelta(hours=48)).isoformat(),
            "expiry_time": (now - timedelta(hours=1)).isoformat(),
            "circle": {"lat": 25.95, "lon": 82.18, "radius_km": 30.0},
        },
        {
            "alert_id": "nearby-far-1",
            "hazard_type": "flood",
            "title": "Distant Flood",
            "reason": "120 km away",
            "affected_area": "Varanasi",
            "source_link": "https://sachet.ndma.gov.in/",
            "issue_time": (now - timedelta(hours=1)).isoformat(),
            "expiry_time": (now + timedelta(hours=12)).isoformat(),
            "circle": {"lat": 25.3176, "lon": 82.9739, "radius_km": 20.0},
        },
    ]
    res = match_alerts_to_field(alerts, lat=25.951682, lon=82.183633, now=now)
    assert res["expired_filtered_count"] == 1
    assert res["outside_area_filtered_count"] == 1
    assert res["matched_alerts"] == []


def test_dam_release_missing_downstream_data_vs_verified_downstream():
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    unverified_dam = {
        "alert_id": "dam-unknown",
        "hazard_type": "dam_release",
        "title": "Dam Gate Notice",
        "reason": "Gate opened upstream",
        "affected_area": "Pratapgarh",
        "source_link": "https://sachet.ndma.gov.in/",
        "issue_time": (now - timedelta(hours=1)).isoformat(),
        "expiry_time": (now + timedelta(hours=6)).isoformat(),
        "circle": {"lat": 25.95, "lon": 82.18, "radius_km": 25.0},
        "verified_release": True,
        "downstream_evidence": False,
    }
    res_unk = match_alerts_to_field([unverified_dam], lat=25.951682, lon=82.183633, now=now)
    assert len(res_unk["matched_alerts"]) == 1
    assert res_unk["matched_alerts"][0]["exposure_status"] == "downstream_exposure_unknown"
    assert "Downstream exposure unknown" in res_unk["matched_alerts"][0]["suggested_action"]

    verified_dam = {**unverified_dam, "alert_id": "dam-verified", "downstream_evidence": True}
    res_ver = match_alerts_to_field([verified_dam], lat=25.951682, lon=82.183633, now=now)
    assert res_ver["matched_alerts"][0]["exposure_status"] == "verified_downstream"
    assert "Review irrigation and drainage plans" in res_ver["matched_alerts"][0]["suggested_action"]


def test_heavy_rain_cyclone_and_risk_unknown_rules():
    now = datetime(2026, 12, 26, 12, 0, tzinfo=timezone.utc)
    # 1. Both weather & SACHET unavailable -> "risk unknown"
    res_unknown = evaluate_environmental_risk_fusion(
        weather_payload=None,
        sachet_result={"data_status": "unavailable", "is_stale": True, "alerts": []},
        lat=25.951682,
        lon=82.183633,
        now=now,
    )
    assert res_unknown["overall_environmental_risk"] == "risk unknown"

    # 2. Heavy rain + cyclone rule
    weather = {"hourly": {"precipitation": [2.0] * 24}}  # 48.0 mm in 24h
    rss_xml = f"""<rss><channel><item>
        <title>Cyclone Alert</title>
        <description>Cyclone depression approaching</description>
        <link>https://sachet.ndma.gov.in/</link>
        <pubDate>{(now - timedelta(hours=1)).isoformat()}</pubDate>
        <expires>{(now + timedelta(hours=10)).isoformat()}</expires>
        <areaDesc>Pratapgarh</areaDesc>
        <hazard_type>cyclone</hazard_type>
    </item></channel></rss>"""
    parsed = parse_sachet_xml(rss_xml)
    res_high = evaluate_environmental_risk_fusion(
        weather_payload=weather,
        sachet_result={"data_status": "live", "is_stale": False, "alerts": parsed},
        lat=25.951682,
        lon=82.183633,
        district="Pratapgarh",
        heavy_rain_threshold_mm=30.0,
        now=now,
    )
    assert res_high["overall_environmental_risk"] == "HIGH"
    actions = [a["suggested_action"] for a in res_high["advisories"]]
    assert any("Check soil moisture before irrigating" in a for a in actions)
    assert any("Avoid unsafe fieldwork" in a for a in actions)


@pytest.mark.asyncio
async def test_offline_cache_marked_stale_and_simulated_flood_endpoint(tmp_path):
    cache_file = tmp_path / "sachet_cache.json"
    write_sachet_cache(
        [{"alert_id": "cached-1", "hazard_type": "heavy_rain", "title": "Cached Rain"}],
        source_url="https://sachet.ndma.gov.in/",
        cache_path=cache_file,
    )
    res = await fetch_sachet_alerts(offline_only=True, cache_path=cache_file)
    assert res["data_status"] == "cached"
    assert res["is_stale"] is True

    app = create_app()
    client = TestClient(app)
    r = client.get("/v1/risk/alerts?lat=25.951682&lon=82.183633&offline_only=true&simulate_flood=true")
    assert r.status_code == 200
    body = r.json()
    assert body["overall_environmental_risk"] == "HIGH"
    assert body["matched_alerts"][0]["is_simulated"] is True
    assert "SIMULATED" in body["matched_alerts"][0]["source"]
