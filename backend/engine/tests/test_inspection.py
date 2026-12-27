"""Unit tests for inspection spot capping, false-alarm exclusions, and walk order."""
from __future__ import annotations

import numpy as np

from engine.config import load_config
from engine.core.inspection import compute_walk_order, filter_and_rank_spots


def test_inspection_cap_and_exclusions():
    cfg = load_config()
    poly = np.array([[0.0, 0.0], [30.0, 0.0], [30.0, 30.0], [0.0, 30.0]], dtype=np.float64)

    def _rect(cx, cy, w=3.0, h=3.0):
        return [
            [cx - w / 2, cy - h / 2],
            [cx + w / 2, cy - h / 2],
            [cx + w / 2, cy + h / 2],
            [cx - w / 2, cy + h / 2],
        ]

    areas = [
        # 7 valid areas (should cap at 5)
        *[{
            "area_id": f"P{i}",
            "zone_id": "Z2B",
            "x_m": 5.0 + i * 3.0,
            "y_m": 10.0,
            "area_m2": 9.0,
            "mean_green_pct": 10.0,
            "mean_dry_pct": 20.0,
            "mean_soil_pct": 30.0,
            "mean_shadow_pct": 5.0,
            "confidence": "good",
            "severity": 0.6,
            "priority_score": 0.5 + i * 0.02,
            "polygon_frame_m": _rect(5.0 + i * 3.0, 10.0),
        } for i in range(1, 8)],
        # Excluded: too small
        {
            "area_id": "SMALL", "zone_id": "Z1A", "x_m": 10.0, "y_m": 15.0,
            "area_m2": 1.5, "mean_shadow_pct": 5.0, "polygon_frame_m": _rect(10.0, 15.0, 1.0, 1.5),
        },
        # Excluded: heavy shadow
        {
            "area_id": "SHAD", "zone_id": "Z1A", "x_m": 12.0, "y_m": 15.0,
            "area_m2": 8.0, "mean_shadow_pct": 80.0, "polygon_frame_m": _rect(12.0, 15.0),
        },
        # Excluded: boundary buffer
        {
            "area_id": "EDGE", "zone_id": "Z1A", "x_m": 0.4, "y_m": 15.0,
            "area_m2": 8.0, "mean_shadow_pct": 5.0, "polygon_frame_m": _rect(0.4, 15.0),
        },
        # Excluded: straight tractor line (aspect ratio > 8)
        {
            "area_id": "LINE", "zone_id": "Z1A", "x_m": 15.0, "y_m": 20.0,
            "area_m2": 10.0, "mean_shadow_pct": 5.0, "polygon_frame_m": _rect(15.0, 20.0, 20.0, 1.0),
        },
    ]

    res = filter_and_rank_spots(cfg, areas, polygon_frame=poly)
    assert len(res["spots"]) == 5
    assert res["excluded_count"] == 4
    excluded_ids = {e["area_id"] for e in res["excluded"]}
    assert excluded_ids == {"SMALL", "SHAD", "EDGE", "LINE"}
    assert [s["spot_number"] for s in res["spots"]] == [1, 2, 3, 4, 5]


def test_walk_order_nearest_neighbour():
    spots = [
        {"spot_number": 1, "area_id": "P1", "zone_id": "Z1A", "x_m": 20.0, "y_m": 0.0},
        {"spot_number": 2, "area_id": "P2", "zone_id": "Z1B", "x_m": 3.0, "y_m": 4.0},
    ]
    walk = compute_walk_order(spots, start_xy=(0.0, 0.0))
    assert walk["steps"][0]["area_id"] == "P2"
    assert walk["steps"][0]["step_m"] == 5.0
    assert walk["steps"][1]["area_id"] == "P1"
    assert walk["total_distance_m"] > 5.0
