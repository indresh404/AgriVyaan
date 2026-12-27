"""Synthetic image tests for surface dryness (known truth, offline)."""
from __future__ import annotations

import numpy as np
import pytest

from engine.config import load_config
from engine.core.surface_dryness import analyze_surface_dryness, exg_plant_mask


def _soil_canvas(h: int = 360, w: int = 360, bgr=(115, 120, 125), noise_sd: float = 4.0, seed: int = 42) -> np.ndarray:
    rng = np.random.default_rng(seed)
    base = np.full((h, w, 3), bgr, dtype=np.float32)
    noise = rng.normal(0.0, noise_sd, size=(h, w, 3)).astype(np.float32)
    return np.clip(base + noise, 0, 255).astype(np.uint8)


def test_otsu_floor_does_not_turn_plain_soil_into_plants():
    img = _soil_canvas(noise_sd=5.0)
    plant = exg_plant_mask(img, floor=0.08)
    assert float(plant.mean()) < 0.02


def test_uniform_soil_is_all_ok_and_no_false_cracks():
    cfg = load_config()
    img = _soil_canvas(noise_sd=4.5)
    res = analyze_surface_dryness(cfg, img)
    assert res["usable"] is True
    assert res["calibration_label"] == "uncalibrated estimate"
    assert res["counts"]["likely dry"] == 0
    assert res["counts"]["likely wet"] == 0
    assert res["counts"]["possible standing water or shadow"] == 0
    assert res["counts"]["ok"] == 36
    assert res["crack_upgrades"] == 0


def test_lighter_patch_becomes_likely_dry_and_darker_becomes_likely_wet():
    cfg = load_config()
    img = _soil_canvas(noise_sd=3.0)
    # Top-left 2x2 cells (rows 0..1, cols 0..1) -> much lighter (+30 BGR)
    img[0:120, 0:120] = np.clip(img[0:120, 0:120].astype(np.int16) + 35, 0, 255).astype(np.uint8)
    # Bottom-right 2x2 cells (rows 4..5, cols 4..5) -> darker (-30 BGR)
    img[240:360, 240:360] = np.clip(img[240:360, 240:360].astype(np.int16) - 35, 0, 255).astype(np.uint8)

    res = analyze_surface_dryness(cfg, img)
    assert res["usable"] is True
    by_rc = {(c["row"], c["col"]): c for c in res["cells"]}
    for r in (0, 1):
        for c in (0, 1):
            assert by_rc[(r, c)]["state"] == "likely dry"
    for r in (4, 5):
        for c in (4, 5):
            assert by_rc[(r, c)]["state"] == "likely wet"
    # Uncalibrated confidence never exceeds "some"
    assert all(c["confidence"] != "clear difference" for c in res["cells"])


def test_very_dark_smooth_patch_flagged_standing_water_or_shadow():
    cfg = load_config()
    img = _soil_canvas(bgr=(135, 140, 145), noise_sd=2.5)
    # Smooth dark patch above hsv.shadow.v_max (55) with very low std (< 4.0)
    img[120:240, 120:240] = (62, 64, 66)
    res = analyze_surface_dryness(cfg, img)
    assert res["usable"] is True
    by_rc = {(c["row"], c["col"]): c for c in res["cells"]}
    assert by_rc[(2, 2)]["state"] == "possible standing water or shadow"
    assert by_rc[(2, 3)]["state"] == "possible standing water or shadow"


def test_soil_with_plant_rows_still_detects_dry_and_wet():
    cfg = load_config()
    img = _soil_canvas(noise_sd=3.0)
    # Add green plant strips in each row (leaving >50% bare soil)
    for y in range(10, 360, 30):
        img[y:y + 10, :] = (35, 145, 40)
    # Make top-left dry (lighter soil)
    soil_mask = img[:, :, 1] < 130
    patch = np.zeros((360, 360), dtype=bool)
    patch[0:120, 0:120] = True
    img[patch & soil_mask] = np.clip(img[patch & soil_mask].astype(np.int16) + 38, 0, 255).astype(np.uint8)

    res = analyze_surface_dryness(cfg, img)
    assert res["usable"] is True
    by_rc = {(c["row"], c["col"]): c for c in res["cells"]}
    assert by_rc[(0, 0)]["state"] == "likely dry"
    assert by_rc[(0, 1)]["state"] == "likely dry"


def test_fully_covered_image_returns_not_usable():
    cfg = load_config()
    img = _soil_canvas(bgr=(35, 145, 40), noise_sd=3.0)
    res = analyze_surface_dryness(cfg, img)
    assert res["usable"] is False
    assert res["dominant_state"] == "soil not visible"
