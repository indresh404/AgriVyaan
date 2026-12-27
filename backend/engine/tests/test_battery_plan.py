"""Tests for smart battery flight planner (reserve budget, pending spots, CSV/waypoints export)."""
from __future__ import annotations

from engine.core import battery_plan as bp_mod


def test_battery_planner_respects_reserve_and_leaves_pending(synthetic_cfg, tmp_path):
    cfg = synthetic_cfg
    # Create 8 spots spread far apart so 1 battery (4.5 min * 0.70 = 189 s) cannot visit all
    spots = [
        {"area_id": f"P{i+1}", "zone_id": f"B{i+1}", "x_m": 40.0 * (i + 1), "y_m": 20.0,
         "area_m2": 10.0, "position_error_m": 0.2, "priority": 0.9 - i * 0.05, "centroid_lonlat": [77.0 + i * 0.0004, 28.0]}
        for i in range(8)
    ]
    plan = bp_mod.plan_battery_flights(cfg, spots, start_xy=(0.0, 0.0), origin_lonlat=(77.0, 28.0), num_batteries=1)
    assert plan["status"] == "estimate"
    assert len(plan["flights"]) == 1
    fl = plan["flights"][0]
    assert fl["estimated_time_s"] <= fl["budget_s"]
    assert fl["margin_s"] >= 0.0
    assert plan["pending_count"] > 0

    files = bp_mod.export_battery_files(plan, tmp_path)
    assert (tmp_path / files["json"]).is_file()
    assert (tmp_path / files["csv"]).is_file()
    wp_txt = (tmp_path / files["waypoints"]).read_text(encoding="utf-8")
    assert wp_txt.startswith("QGC WPL 110")
    assert "NOT FLOWN OR TESTED" in wp_txt
