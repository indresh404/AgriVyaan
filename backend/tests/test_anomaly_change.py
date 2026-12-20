import pytest

np = pytest.importorskip("numpy")

from app.services.vision.anomaly import score_zone_anomalies
from app.services.vision.change import compute_change_scores


def test_anomaly_scores_yellow_zone_higher():
    # baseline zones are healthy green
    zones = []
    for i in range(8):
        zones.append({"zone_id": f"z{i}", "exg_mean": 120.0, "vari_mean": 0.3, "yellow_pct": 0.02, "brown_pct": 0.01})
    # one zone has yellow patch / lower greenness
    zones.append({"zone_id": "z_yellow", "exg_mean": 40.0, "vari_mean": 0.05, "yellow_pct": 0.35, "brown_pct": 0.10})

    results = score_zone_anomalies(zones)
    by_id = {r.zone_id: r for r in results}
    assert by_id["z_yellow"].anomaly_score > by_id["z0"].anomaly_score
    assert 0.0 <= by_id["z_yellow"].anomaly_score <= 1.0


def test_change_detection_flags_worsened_zone():
    previous = [
        {"zone_id": "a", "exg_mean": 120, "vari_mean": 0.3, "yellow_pct": 0.02, "brown_pct": 0.01},
        {"zone_id": "b", "exg_mean": 120, "vari_mean": 0.3, "yellow_pct": 0.02, "brown_pct": 0.01},
        {"zone_id": "c", "exg_mean": 120, "vari_mean": 0.3, "yellow_pct": 0.02, "brown_pct": 0.01},
    ]
    current = [
        {"zone_id": "a", "exg_mean": 120, "vari_mean": 0.3, "yellow_pct": 0.02, "brown_pct": 0.01},  # stable
        {"zone_id": "b", "exg_mean": 50,  "vari_mean": 0.05, "yellow_pct": 0.30, "brown_pct": 0.15}, # worse
        {"zone_id": "c", "exg_mean": 120, "vari_mean": 0.3, "yellow_pct": 0.02, "brown_pct": 0.01},
    ]
    results = compute_change_scores(current, previous)
    by_id = {r.zone_id: r for r in results}
    assert by_id["b"].direction == "worse"
    assert by_id["b"].change_score > by_id["a"].change_score
    assert by_id["a"].direction == "stable"


def test_change_detection_no_previous_scan():
    current = [{"zone_id": "a", "exg_mean": 100, "vari_mean": 0.2, "yellow_pct": 0.1, "brown_pct": 0.05}]
    results = compute_change_scores(current, [])
    assert results[0].direction == "unknown"
    assert results[0].change_confidence == "low"
