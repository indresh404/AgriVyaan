from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from conftest import CROP_H_M, CROP_W_M, ORIGIN_LAT, ORIGIN_LON, write_json, write_rect_kml
from engine.core import georef as geo
from engine.core import kml as kml_mod


def test_kml_geodesic_area_perimeter_centroid(tmp_path):
    kml_path = tmp_path / "crop.kml"
    write_rect_kml(kml_path, 30.0, 20.0)
    parsed = kml_mod.parse_kml(kml_path)
    poly = kml_mod.largest_polygon(parsed)
    assert poly is not None
    summary = kml_mod.polygon_summary(poly["ring"])
    # A 30 m x 20 m rectangle on the ground: geodesic area and perimeter from pyproj.
    assert summary["geodesic_area_m2"] == pytest.approx(600.0, abs=0.5)
    assert summary["perimeter_m"] == pytest.approx(100.0, abs=0.3)
    assert summary["vertex_count"] == 4
    # Centroid sits in the middle of the local rectangle.
    summary_centroid = summary["centroid_lonlat"]
    frame = geo.build_local_frame(summary["polygon_lonlat"])
    cx, cy = frame.to_frame(summary_centroid[0], summary_centroid[1])
    assert cx == pytest.approx(15.0, abs=0.05)
    assert cy == pytest.approx(10.0, abs=0.05)
    assert summary["geodesic_area_acres"] == pytest.approx(summary["geodesic_area_m2"] / 4046.8564224, abs=1e-4)


def test_compare_acres_reports_difference():
    agree = kml_mod.compare_acres(0.1483, 0.148)
    assert agree["difference_pct"] is not None and agree["difference_pct"] < 1.0
    assert "agree" in agree["note"]
    differ = kml_mod.compare_acres(0.1483, 0.30)
    assert differ["difference_pct"] > 5.0
    assert "differ" in differ["note"]
    missing = kml_mod.compare_acres(0.1483, None)
    assert missing["entered_acres"] is None
    assert "not entered" in missing["note"]


def test_local_frame_round_trip(tmp_path):
    kml_path = tmp_path / "crop.kml"
    info = write_rect_kml(kml_path)
    frame = geo.build_local_frame(info["lonlat"][:-1])
    # Vertex A is the origin; B lies on +x at 30 m; D lies on +y at 20 m.
    assert frame.polygon[0] == pytest.approx([0.0, 0.0], abs=1e-6)
    assert frame.polygon[1] == pytest.approx([CROP_W_M, 0.0], abs=1e-3)
    assert frame.polygon[3] == pytest.approx([0.0, CROP_H_M], abs=1e-3)
    for lon, lat in info["lonlat"][:-1]:
        x, y = frame.to_frame(lon, lat)
        lon2, lat2 = frame.to_lonlat(x, y)
        assert lon2 == pytest.approx(lon, abs=1e-8)
        assert lat2 == pytest.approx(lat, abs=1e-8)
    # A point in the middle of the crop polygon gives a plausible centroid.
    c_lon, c_lat = frame.centroid_lonlat()
    x, y = frame.to_frame(c_lon, c_lat)
    assert x == pytest.approx(15.0, abs=0.05)
    assert y == pytest.approx(10.0, abs=0.05)
    assert frame.origin_lonlat == pytest.approx((ORIGIN_LON, ORIGIN_LAT), abs=1e-9)


def _corners_for_frame(info, px_per_m=20.0):
    """Image pixel for each polygon vertex under the known image layout."""
    pts = []
    for vertex, (x, y) in enumerate(info["frame_pts"][:4]):
        pts.append({"px": [x * px_per_m, (CROP_H_M - y) * px_per_m], "vertex": vertex})
    return {"image": "full_crop.jpeg", "points": pts}


def test_corner_homography_accepts_and_measures_error(tmp_path, cfg_factory):
    cfg = cfg_factory(soil=False)
    info = write_rect_kml(tmp_path / "crop.kml")
    frame = geo.build_local_frame(info["lonlat"][:-1])
    corners_path = tmp_path / "corners.json"
    write_json(corners_path, _corners_for_frame(info))
    img_pts, frame_pts, note = geo.load_corners(corners_path, frame, cfg)
    assert img_pts is not None and len(img_pts) == 4
    georef = geo.build_georef(cfg, frame, (600, 400), (img_pts, frame_pts), note)
    assert georef.mode == "corner_homography"
    assert georef.info["approx"] is False
    assert georef.info["source_points"] == 4
    assert georef.info["reprojection_rms_px"] < 0.5
    # position error = measured reprojection in metres + one source pixel (0.05 m)
    assert georef.info["position_error_m"] < 0.3
    # The mapped image point of the patch centroid lands on the known frame point.
    frame_pt = georef.img_to_frame([[500.0, 100.0]])[0]
    assert frame_pt == pytest.approx([25.0, 15.0], abs=0.05)
    px = georef.frame_to_img([[25.0, 15.0]])[0]
    assert px == pytest.approx([500.0, 100.0], abs=0.5)


def test_corner_homography_rejected_when_error_too_large(tmp_path, cfg_factory):
    cfg = cfg_factory(soil=False)
    info = write_rect_kml(tmp_path / "crop.kml")
    frame = geo.build_local_frame(info["lonlat"][:-1])
    corners = _corners_for_frame(info)
    # A fifth point is deliberately misplaced: RANSAC fits the four good points
    # and the all-point reprojection RMS then exceeds max_reprojection_error_px.
    corners["points"].append({"px": [60.0, 60.0], "vertex": 0})
    corners_path = tmp_path / "corners.json"
    write_json(corners_path, corners)
    img_pts, frame_pts, note = geo.load_corners(corners_path, frame, cfg)
    assert img_pts is not None and len(img_pts) == 5
    rejected = geo.build_georef(cfg, frame, (600, 400), (img_pts, frame_pts), note)
    assert rejected.mode == "approximate_rectangle"
    assert rejected.info["approx"] is True
    assert "exceeds" in rejected.info["corner_notes"]
    assert rejected.info["position_error_m"] >= 3.0


def test_approximate_fallback_without_corners(tmp_path, cfg_factory):
    cfg = cfg_factory(soil=False)
    info = write_rect_kml(tmp_path / "crop.kml")
    frame = geo.build_local_frame(info["lonlat"][:-1])
    georef = geo.build_georef(cfg, frame, (600, 400), None, "corners.json not found")
    assert georef.mode == "approximate_rectangle"
    assert georef.info["approx"] is True
    assert "Approximate placement" in georef.info["label"]
    assert georef.info["position_error_m"] >= 3.0
    # Image corners map onto the rotated bounding rectangle of the polygon.
    tl = georef.img_to_frame([[0.0, 0.0]])[0]
    br = georef.img_to_frame([[600.0, 400.0]])[0]
    assert tl == pytest.approx([0.0, 20.0], abs=0.2)
    assert br == pytest.approx([30.0, 0.0], abs=0.2)
    # Ortho geometry: 20 px/m over 30 m x 20 m.
    geom = geo.ortho_geometry(georef, cfg)
    assert geom["size_px"] == [600, 400]
    assert geom["extent_m"] == pytest.approx([0.0, 0.0, 30.0, 20.0], abs=1e-3)


def test_load_corners_rejects_wrong_image_or_too_few(tmp_path, cfg_factory):
    cfg = cfg_factory(soil=False)
    info = write_rect_kml(tmp_path / "crop.kml")
    frame = geo.build_local_frame(info["lonlat"][:-1])
    path = tmp_path / "corners.json"
    write_json(path, {"image": "full_crop.jpeg", "points": [{"px": [0, 0], "vertex": 0}]})
    img_pts, frame_pts, note = geo.load_corners(path, frame, cfg)
    assert img_pts is None and frame_pts is None
    assert "fewer than 4" in note
    path2 = tmp_path / "missing.json"
    img_pts, frame_pts, note = geo.load_corners(path2, frame, cfg)
    assert img_pts is None
    assert "not found" in note
