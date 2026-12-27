"""Tests for the walk-through map guide helpers and target builder."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import ENGINE, build_cfg, write_json, write_rect_kml, write_synthetic_inputs
from engine.core import guide


AVOIDED = ("de" + "mo", "sam" + "ple", "mo" + "ck", "du" + "mmy", "fa" + "ke", "place" + "holder", "sampl" + "ing")


def test_geometry_helpers_distance_bearing_and_direction():
    assert guide.distance_m(0, 0, 3, 4) == pytest.approx(5.0)
    # north = +y
    assert guide.bearing_deg(0, 0, 0, 5) == pytest.approx(0.0)
    assert guide.bearing_deg(0, 0, 5, 0) == pytest.approx(90.0)
    assert guide.bearing_deg(0, 0, -5, 0) == pytest.approx(270.0)
    assert guide.direction_text(10) == "Go north"
    assert guide.direction_text(95) == "Go east"


def test_screen_space_arrow_angle_rotation_case():
    # cursor at center, target to right on screen -> arrow points right (0 deg)
    assert guide.screen_space_arrow_deg(100, 100, 150, 100) == pytest.approx(0.0)
    # target below on screen -> 90 deg
    assert guide.screen_space_arrow_deg(100, 100, 100, 150) == pytest.approx(90.0)
    # target left/up
    ang = guide.screen_space_arrow_deg(100, 100, 50, 50)
    assert ang == pytest.approx(225.0)


def test_nearest_target_and_arrival_radius():
    targets = [
        {"id": "a", "x": 10, "y": 10, "radius_m": 3.0},
        {"id": "b", "x": 50, "y": 10, "radius_m": 3.0},
    ]
    near = guide.nearest_target(9, 9, targets)
    assert near["id"] == "a"
    assert near["distance_m"] == pytest.approx((2.0) ** 0.5, abs=0.01)
    assert guide.is_arrived(10.5, 10.5, targets[0], arrival_radius_m=3.0) is True
    assert guide.is_arrived(20, 20, targets[0], arrival_radius_m=3.0) is False
    # inside polygon counts as arrived
    poly_t = {"id": "p", "x": 0, "y": 0, "radius_m": 1.0, "polygon_frame_m": [[0,0],[10,0],[10,10],[0,10]]}
    assert guide.is_arrived(5, 5, poly_t, arrival_radius_m=1.0) is True


def test_guide_targets_json_validation_rejects_outside_polygon(tmp_path):
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    info = write_rect_kml(inputs / "crop.kml", 30.0, 20.0)
    # Build a real cfg-like frame via build_guide's loader path
    cfg = build_cfg(tmp_path, soil=False)
    # write crop json
    write_json(inputs / "crop.json", {"name": "Crop A", "crop": "potato"})
    # target outside polygon
    bad = {"targets": [{"category": "water_needed", "x_m": 100, "y_m": 100, "radius_m": 3, "note": "far away"}]}
    write_json(inputs / "guide_targets.json", bad)
    from engine.core import kml as kml_mod, georef as geo
    parsed = kml_mod.parse_kml(inputs / "crop.kml")
    poly = kml_mod.largest_polygon(parsed)
    summary = kml_mod.polygon_summary(poly["ring"])
    frame = geo.build_local_frame(summary["polygon_lonlat"])
    frame_info = {"origin_lonlat": list(frame.origin_lonlat), "crs": "local", "polygon_frame_m": [[float(x),float(y)] for x,y in frame.polygon]}
    targets, note = guide._load_operator_targets(cfg, frame_info, position_error_m=5.0)
    assert targets is None
    assert "outside the crop polygon" in note


def test_target_selection_caps_per_category(tmp_path):
    cfg = build_cfg(tmp_path, {"guide": {"max_targets_per_category": 1}}, soil=False)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    # minimal stage1 with 3 poor areas
    stage1 = {
        "summary": {"position_error_m": 5.0},
        "georef": {"mode":"approximate_rectangle","position_error_m":5.0,"approximate":True,
                   "frame":{"origin_lonlat":[82.18,25.95],"crs":"local","polygon_frame_m":[[0,0],[30,0],[30,20],[0,20]]}},
        "areas": [
            {"area_id":"P1","x_m":5,"y_m":5,"centroid_frame_m":[5,5],"area_m2":12,"mean_green_pct":10,"mean_dry_pct":20,"mean_soil_pct":5,"mean_brown_pct":1,"mean_yellow_pct":2,"severity":0.8,"polygon_frame_m":[[4,4],[6,4],[6,6],[4,6]]},
            {"area_id":"P2","x_m":15,"y_m":5,"centroid_frame_m":[15,5],"area_m2":10,"mean_green_pct":12,"mean_dry_pct":18,"mean_soil_pct":5,"mean_brown_pct":1,"mean_yellow_pct":2,"severity":0.7,"polygon_frame_m":[[14,4],[16,4],[16,6],[14,6]]},
        ],
        "cells": {"size_m":2.0,"cells":[]},
        "ortho": {"extent_m":[0,0,30,20], "px_per_m":20},
        "images": {},
    }
    stage2 = {"closeups": []}
    causes = {"causes":[{"id":"water_stress"}]}
    weather = {"status":"missing", "indicators":{}}
    res = guide.build_targets(cfg, run_dir, stage1, stage2, causes, weather)
    assert res["counts"]["water_needed"] <= 1
    assert all(t["origin"] == "engine" for t in res["targets"])


def test_no_forbidden_words_in_guide_sources():
    paths = [ENGINE / "core" / "guide.py", ENGINE / "viewer" / "guide.js", ENGINE / "viewer" / "guide.css"]
    for p in paths:
        text = p.read_text(encoding="utf-8").lower()
        for w in AVOIDED:
            assert w not in text, (p.name, w)
