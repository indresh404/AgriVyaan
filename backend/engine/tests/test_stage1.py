from __future__ import annotations

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from conftest import CROP_H_M, CROP_W_M, write_json
from engine.core import stage1 as stage1_mod
from engine.core.timing import StepTimer


def _stage_inputs(synthetic_inputs, corners_path=None, placements_path=None):
    return {
        "full_crop": {"path": synthetic_inputs["full"], "file": "full_crop.jpeg"},
        "kml": {"path": synthetic_inputs["kml"], "file": "crop.kml"},
        "crop": {"name": "Crop A", "crop": "potato", "acres": 0.1483},
        "corners_path": corners_path or (synthetic_inputs["kml"].parent / "corners.json"),
        "placements_path": placements_path or (synthetic_inputs["kml"].parent / "placements.json"),
        "closeups": [],
    }


def test_stage1_finds_yellow_patch_at_known_place_and_size(tmp_path, synthetic_cfg, synthetic_inputs):
    cfg = synthetic_cfg
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    timer = StepTimer(30.0)
    result = stage1_mod.run_stage1(cfg, timer, "run_test", run_dir, _stage_inputs(synthetic_inputs), "2026-12-24")
    runtime = result.pop("_runtime", None)
    assert runtime is not None and "georef" in runtime

    truth = synthetic_inputs["truth_patch"]
    # The generated yellow patch covers frame x 22..28 m, y 2..8 m (36 m^2).
    assert truth["area_m2"] == pytest.approx(36.0, abs=1e-6)
    assert truth["centroid_m"] == pytest.approx((25.0, 5.0), abs=1e-6)

    # Without corners the placement is approximate and labelled so.
    assert result["georef"]["mode"] == "approximate_rectangle"
    assert result["georef"]["approx"] is True
    assert result["summary"]["position_error_m"] >= 3.0
    assert result["quality"]["passed"] is True

    # Geodesic crop area from the generated 30 x 20 m boundary.
    assert result["kml"]["geodesic_area_m2"] == pytest.approx(600.0, abs=1.0)
    assert result["kml"]["geodesic_area_acres"] == pytest.approx(600.0 / 4046.8564224, abs=0.002)

    areas = result["areas"]
    assert len(areas) == 1, [a["area_id"] for a in areas]
    area = areas[0]
    # 3 x 3 analysis cells of 2 m each (cells are 2 m; yellow fills all of them).
    assert area["area_m2"] == pytest.approx(36.0, abs=3.0)
    cx, cy = area["centroid_frame_m"]
    assert (cx, cy) == pytest.approx(truth["centroid_m"], abs=1.0)
    # The reported polygon overlaps the true patch almost completely.
    truth_poly = Polygon([(truth["x0_m"], truth["y0_m"]), (truth["x1_m"], truth["y0_m"]),
                          (truth["x1_m"], truth["y1_m"]), (truth["x0_m"], truth["y1_m"])])
    found_poly = Polygon(area["polygon_frame_m"])
    inter = found_poly.intersection(truth_poly).area
    assert inter / truth_poly.area > 0.9
    assert found_poly.area == pytest.approx(area["area_m2"], abs=0.05)
    # The area lies in the expected zones (right-hand columns, lower rows).
    assert area["zone_id"] in {"E5", "F5", "E4", "F4"}
    assert result["summary"]["worst_zone"] in {"E5", "F5", "E4", "F4", "F6", "E6"}
    # Green cover is about 94% (the patch is 36 of 600 m^2).
    assert result["summary"]["green_pct"] == pytest.approx(94.0, abs=1.5)
    assert result["summary"]["poor_area_total_m2"] == pytest.approx(area["area_m2"], abs=0.01)
    # Centroids convert back to lon/lat near the crop centroid.
    lon, lat = area["centroid_lonlat"]
    assert lon == pytest.approx(82.18, abs=0.01)
    assert lat == pytest.approx(25.95, abs=0.01)

    # Every cell, zone, ranking and overlay is present; unexplained not here.
    assert result["cells"]["count"] == 150
    assert result["cells"]["poor_cell_count"] >= 6
    assert result["cells"]["green_floor_pct"] == 12.0
    zone_ids = [z["zone_id"] for z in result["zones"]["list"]]
    assert len(zone_ids) == 36 and zone_ids[0] == "A1" and zone_ids[-1] == "F6"
    assert result["areas"][0]["area_id"] == "P1"
    for key in ("before", "after", "ortho", "crop_mask", "classes", "cell_grid", "zone_heatmap", "plant_mask", "exg_heat", "original"):
        assert (run_dir / result["images"][key]).is_file(), key

    steps = {s["step"]: s for s in timer.to_list()}
    for name in ("kml_parse", "georef", "quality_gate", "crop_mask", "vegetation", "cells", "zones", "areas", "overlays"):
        assert name in steps
        assert steps[name]["duration_s"] >= 0.0
    assert all(s["slow"] is False for s in timer.to_list())
    assert timer.slow_steps() == []


def test_stage1_with_corner_homography_has_measured_error(tmp_path, synthetic_cfg, synthetic_inputs):
    cfg = synthetic_cfg
    corners = {"image": "full_crop.jpeg", "points": []}
    for vertex, (x, y) in enumerate([(0.0, 0.0), (CROP_W_M, 0.0), (CROP_W_M, CROP_H_M), (0.0, CROP_H_M)]):
        corners["points"].append({"px": [x * 20.0, (CROP_H_M - y) * 20.0], "vertex": vertex})
    corners_path = tmp_path / "corners.json"
    write_json(corners_path, corners)
    run_dir = tmp_path / "run_corners"
    run_dir.mkdir()
    timer = StepTimer(30.0)
    result = stage1_mod.run_stage1(cfg, timer, "run_corners", run_dir,
                                   _stage_inputs(synthetic_inputs, corners_path=corners_path), "2026-12-24")
    result.pop("_runtime", None)
    assert result["georef"]["mode"] == "corner_homography"
    assert result["georef"]["source_points"] == 4
    assert result["georef"]["reprojection_rms_px"] < 0.5
    assert result["summary"]["position_error_m"] < 0.5
    assert len(result["areas"]) == 1
    assert result["areas"][0]["area_m2"] == pytest.approx(36.0, abs=3.0)
    cx, cy = result["areas"][0]["centroid_frame_m"]
    assert (cx, cy) == pytest.approx((25.0, 5.0), abs=1.0)


def test_stage1_corners_for_other_image_fall_back(tmp_path, synthetic_cfg, synthetic_inputs):
    cfg = synthetic_cfg
    wrong = {"image": "other_photo.jpeg", "points": [{"px": [0, 0], "vertex": 0}]}
    corners_path = tmp_path / "corners.json"
    write_json(corners_path, wrong)
    run_dir = tmp_path / "run_wrong"
    run_dir.mkdir()
    timer = StepTimer(30.0)
    result = stage1_mod.run_stage1(cfg, timer, "run_wrong", run_dir,
                                   _stage_inputs(synthetic_inputs, corners_path=corners_path), "2026-12-24")
    result.pop("_runtime", None)
    assert result["georef"]["mode"] == "approximate_rectangle"
    assert "other_photo.jpeg" in result["georef"]["corner_notes"]
