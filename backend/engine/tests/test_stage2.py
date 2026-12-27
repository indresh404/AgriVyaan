from __future__ import annotations

import cv2
import numpy as np
import pytest

from engine.core import spots as spots_mod
from engine.core import stage2 as stage2_mod
from engine.core import vegetation as veg


def _closeup_with_spot():
    image = np.zeros((300, 300, 3), dtype=np.uint8)
    image[:] = (40, 180, 60)          # green leaf background, RGB (60, 180, 40)
    image[140:170, 140:170] = (20, 100, 150)  # brown spot, RGB (150, 100, 20)
    return image


def test_detect_spots_finds_brown_region_inside_plant_mask(synthetic_cfg):
    cfg = synthetic_cfg
    image = _closeup_with_spot()
    plant = veg.plant_mask(image, 18.0)
    res = spots_mod.detect_spots(image, plant, cfg)
    assert res["spot_count"] == 1
    spot = res["spots"][0]
    assert spot["spot_id"] == "S1"
    assert spot["area_px"] == pytest.approx(900, abs=120)
    assert spot["x"] <= 141 and spot["y"] <= 141 and spot["w"] >= 28 and spot["h"] >= 28
    # About 900 / 90000 = 1% of plant pixels are visibly affected.
    assert res["affected_share_pct"] == pytest.approx(1.0, abs=0.15)
    assert res["rule"]["max_area_pct_of_plant"] == 8.0
    annotated = spots_mod.annotate_spots(image, res["spots"])
    assert annotated.shape == image.shape
    assert int(np.abs(annotated.astype(int) - image.astype(int)).sum()) > 0


def test_detect_spots_ignores_brown_outside_plant_mask(synthetic_cfg):
    cfg = synthetic_cfg
    image = np.zeros((300, 300, 3), dtype=np.uint8)
    image[:] = (40, 180, 60)
    image[140:170, 140:170] = (20, 100, 150)
    plant = np.zeros((300, 300), dtype=bool)
    plant[10:60, 10:60] = True  # plant mask does not cover the spot
    res = spots_mod.detect_spots(image, plant, cfg)
    assert res["spot_count"] == 0
    assert res["affected_share_pct"] == 0.0


def test_evidence_card_none_and_small(synthetic_cfg):
    cfg = synthetic_cfg
    none_spot = {"spot_count": 0, "affected_share_pct": 0.0}
    card = stage2_mod.build_evidence(cfg, {"passed": True}, {"brown_pct": 0.0, "yellow_dry_pct": 0.0}, none_spot, None)
    assert card["how_much"] == "none"
    assert card["sure"] == "weak"
    assert card["needs"] == "needs an operator or expert check"
    assert card["not_validated_on_survey"] is True
    assert "No clear brown or dark spots" in card["what_we_saw"]
    labels = [c["label"] for c in card["possible_causes"]]
    assert any("Unknown" in lab for lab in labels)

    small_spot = {"spot_count": 2, "affected_share_pct": 0.3}
    card2 = stage2_mod.build_evidence(cfg, {"passed": True}, {"brown_pct": 1.0, "yellow_dry_pct": 0.0}, small_spot, None)
    assert card2["how_much"] == "trace"
    assert card2["sure"] == "weak"
    assert "not a diagnosis" in card2["what_we_saw"].lower()
    assert "trace" in card2["sure_rule"]

    # "some" needs passed quality and >= 2% visible affected area.
    some_spot = {"spot_count": 3, "affected_share_pct": 2.5}
    card3 = stage2_mod.build_evidence(cfg, {"passed": True}, {"brown_pct": 4.0, "yellow_dry_pct": 1.0}, some_spot, None)
    assert card3["sure"] == "some"
    assert card3["how_much"] == "medium"
    failed_q = stage2_mod.build_evidence(cfg, {"passed": False}, {"brown_pct": 4.0, "yellow_dry_pct": 1.0}, some_spot, None)
    assert failed_q["sure"] == "weak"


def test_evidence_card_uses_model_probability_for_strong(synthetic_cfg):
    cfg = synthetic_cfg
    spot = {"spot_count": 5, "affected_share_pct": 9.0}
    model = {"mean_probabilities": {"healthy": 0.05, "late_blight": 0.90}}
    strong = stage2_mod.build_evidence(cfg, {"passed": True}, {"brown_pct": 10.0, "yellow_dry_pct": 0.0}, spot, model)
    assert strong["sure"] == "clear difference"
    assert strong["how_much"] == "large"
    assert strong["model_used"] is True
    # Without an enabled model the same photo cannot reach "clear difference".
    no_model = stage2_mod.build_evidence(cfg, {"passed": True}, {"brown_pct": 10.0, "yellow_dry_pct": 0.0}, spot, None)
    assert no_model["sure"] == "some"
    assert no_model["model_used"] is False


def test_placement_accepts_matching_crop_and_rejects_unrelated(synthetic_cfg):
    cfg = synthetic_cfg
    rng = np.random.default_rng(7)
    textured = cv2.GaussianBlur(rng.integers(0, 255, (600, 900, 3), dtype=np.uint8), (3, 3), 0)
    closeup = textured[200:400, 300:520].copy()
    accepted = stage2_mod.try_locate_in_full(cfg, closeup, textured)
    assert accepted["accepted"] is True
    assert accepted["inliers"] >= cfg.get("stage2.placement.min_inliers", 12)
    assert accepted["method"] in {"sift", "orb"}
    cx, cy = accepted["center_px"]
    assert cx == pytest.approx(410.0, abs=6.0)
    assert cy == pytest.approx(300.0, abs=6.0)

    unrelated = cv2.GaussianBlur(np.random.default_rng(99).integers(0, 255, (300, 300, 3), dtype=np.uint8), (3, 3), 0)
    rejected = stage2_mod.try_locate_in_full(cfg, unrelated, textured)
    assert rejected["accepted"] is False
    assert rejected["inliers"] < cfg.get("stage2.placement.min_inliers", 12)


def test_resolve_location_without_match_is_not_set(synthetic_cfg, synthetic_inputs):
    cfg = synthetic_cfg
    run_result = {"_runtime": None}
    # Minimal stand-ins for the Stage 1 pieces used by resolve_location.
    from engine.core import georef as geo

    frame = geo.build_local_frame(_ring(synthetic_inputs))
    georef = geo.build_georef(cfg, frame, (600, 400), None, "no corners")
    runtime = {"georef": georef, "frame": frame}
    stage1 = {"areas": [{"area_id": "P1", "polygon_frame_m": [[21, 2], [27, 2], [27, 8], [21, 8]],
                         "position_error_m": 3.0}], "zones": {"list": []}}
    auto_rejected = {"accepted": False, "inliers": 0}
    loc = stage2_mod.resolve_location(cfg, "closeup_1", auto_rejected, {}, runtime, stage1)
    assert loc["status"] == "not_set"
    assert loc["label"] == "location not set"

    # An accepted auto match is placed and linked to the nearby Stage 1 area as proof.
    auto_ok = {"accepted": True, "method": "sift", "inliers": 40, "center_px": [480.0, 300.0]}  # frame (24, 5)
    loc2 = stage2_mod.resolve_location(cfg, "closeup_1", auto_ok, {}, runtime, stage1)
    assert loc2["status"] == "placed"
    assert loc2["x_m"] == pytest.approx(24.0, abs=0.2)
    assert loc2["y_m"] == pytest.approx(5.0, abs=0.2)
    assert loc2.get("proof_area_id") == "P1"


def _ring(synthetic_inputs):
    from engine.core import kml as kml_mod

    parsed = kml_mod.parse_kml(synthetic_inputs["kml"])
    return kml_mod.largest_polygon(parsed)["ring"]
