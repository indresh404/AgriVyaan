"""Seeded synthetic potato field, environmental condition, and aerial RGB generator.

Supports 8 diverse scenario types:
  - healthy_only
  - isolated_outbreak
  - scattered_hotspots
  - clustered_infestation
  - early_stage
  - widespread
  - mixed_stress (pest + non-disease water stress)
  - env_anomaly (shadows/soil/moisture lookalikes)
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

import cv2
import numpy as np

from app.services.simulation.models import SimulationConfig, SimulationPreset

CONDITION_HEALTHY = 0
CONDITION_EARLY_BLIGHT = 1
CONDITION_LATE_BLIGHT = 2
CONDITION_WATER_STRESS = 3

CONDITION_NAMES = {
    CONDITION_HEALTHY: "Healthy",
    CONDITION_EARLY_BLIGHT: "Early Blight",
    CONDITION_LATE_BLIGHT: "Late Blight",
    CONDITION_WATER_STRESS: "Non-disease water stress",
}

SPATIAL_PATTERNS = (
    "healthy_only",
    "isolated_outbreak",
    "scattered_hotspots",
    "clustered_infestation",
    "early_stage",
    "widespread",
    "mixed_stress",
    "env_anomaly",
)

WEATHER_CATEGORIES = (
    "normal_daylight",
    "cool_humid",
    "rainy_overcast",
    "hot_dry",
)

QUALITY_CATEGORIES = (
    "clear",
    "shadowed",
    "blurred",
    "low_light",
)


@dataclass
class SyntheticEnvironment:
    weather_category: str
    image_quality_category: str
    temperature_c: float
    humidity_pct: float
    rainfall_mm: float
    soil_moisture: float
    wind_speed_mps: float
    brightness_scale: float
    blur_sigma: float
    noise_std: float
    shadow_strength: float
    georef_error_m: float


@dataclass
class SyntheticFieldTruth:
    scenario_id: int
    scenario_seed: int
    field_id: str
    rows: int
    cols: int
    cell_size_m: float
    width_m: float
    height_m: float
    area_m2: float
    area_ha: float
    spatial_pattern: str
    primary_condition: str
    condition_grid: np.ndarray  # (rows, cols) int32
    affected_mask: np.ndarray  # (rows, cols) bool (any vegetation stress/anomaly)
    disease_mask: np.ndarray  # (rows, cols) bool (pest/disease only)
    treatment_eligible_mask: np.ndarray  # (rows, cols) bool
    environment: SyntheticEnvironment
    patch_count: int


def generate_scenario(
    scenario_id: int,
    cfg: SimulationConfig,
) -> Tuple[SyntheticFieldTruth, np.ndarray]:
    """Generate one independent synthetic potato field and its observed BGR aerial image."""
    scenario_seed = int(cfg.seed) + int(scenario_id) * 10007
    rng = np.random.default_rng(scenario_seed)

    # 1. Field geometry
    area_ha = float(rng.uniform(cfg.field_size_min_ha, max(cfg.field_size_min_ha, cfg.field_size_max_ha)))
    area_m2_target = area_ha * 10000.0
    aspect = float(rng.uniform(0.75, 1.45))
    width_m = float(np.sqrt(area_m2_target * aspect))
    height_m = float(area_m2_target / width_m)
    cols = max(8, int(round(width_m / cfg.cell_size_m)))
    rows = max(8, int(round(height_m / cfg.cell_size_m)))
    actual_width_m = cols * cfg.cell_size_m
    actual_height_m = rows * cfg.cell_size_m
    actual_area_m2 = actual_width_m * actual_height_m
    actual_area_ha = actual_area_m2 / 10000.0

    # 2. Environmental conditions
    weather_cat = str(rng.choice(WEATHER_CATEGORIES, p=[0.40, 0.25, 0.15, 0.20]))
    qual_probs = [0.35, 0.25, 0.25, 0.15] if cfg.preset == SimulationPreset.LOW_QUALITY_STRESS else [0.58, 0.17, 0.15, 0.10]
    quality_cat = str(rng.choice(QUALITY_CATEGORIES, p=qual_probs))

    if weather_cat == "cool_humid":
        temp_c, rh, rain, soil_m = rng.uniform(14, 22), rng.uniform(78, 96), rng.uniform(0, 8), rng.uniform(0.28, 0.42)
    elif weather_cat == "rainy_overcast":
        temp_c, rh, rain, soil_m = rng.uniform(16, 24), rng.uniform(82, 98), rng.uniform(6, 28), rng.uniform(0.32, 0.48)
    elif weather_cat == "hot_dry":
        temp_c, rh, rain, soil_m = rng.uniform(28, 38), rng.uniform(25, 52), 0.0, rng.uniform(0.10, 0.22)
    else:
        temp_c, rh, rain, soil_m = rng.uniform(20, 29), rng.uniform(48, 74), rng.uniform(0, 3), rng.uniform(0.20, 0.34)

    wind_mps = float(rng.uniform(0.5, 6.5))
    brightness_scale = float(rng.uniform(0.45, 0.68)) if quality_cat == "low_light" else 1.0
    blur_sigma = float(rng.uniform(1.4, 2.8)) if quality_cat == "blurred" else 0.0
    noise_std = float(rng.uniform(7.0, 12.0)) if quality_cat == "low_light" else 4.0
    shadow_strength = float(rng.uniform(0.25, 0.50)) if quality_cat == "shadowed" else 0.0

    # 3. 8 Diverse Spatial Patterns
    if cfg.preset == SimulationPreset.HIGH_DISEASE_PRESSURE:
        pat_probs = [0.06, 0.14, 0.18, 0.16, 0.10, 0.18, 0.12, 0.06]
    else:
        pat_probs = [0.10, 0.16, 0.18, 0.14, 0.12, 0.10, 0.12, 0.08]
    pattern = str(rng.choice(SPATIAL_PATTERNS, p=pat_probs))

    condition_grid = np.zeros((rows, cols), dtype=np.int32)
    patch_count = 0

    def _stamp_ellipse(cy: float, cx: float, ry: float, rx: float, val: int) -> None:
        yy, xx = np.ogrid[:rows, :cols]
        mask = (((yy - cy) / max(0.8, ry)) ** 2 + ((xx - cx) / max(0.8, rx)) ** 2) <= 1.0
        condition_grid[mask] = val

    if pattern in ("healthy_only", "env_anomaly"):
        primary_cond = CONDITION_HEALTHY
        if pattern == "env_anomaly":
            shadow_strength = max(shadow_strength, float(rng.uniform(0.32, 0.52)))
    else:
        cond_probs = [0.35, 0.65] if weather_cat in ("cool_humid", "rainy_overcast") else [0.55, 0.45]
        primary_cond = int(rng.choice([CONDITION_EARLY_BLIGHT, CONDITION_LATE_BLIGHT], p=cond_probs))

        if pattern == "isolated_outbreak":
            patch_count = 1
            _stamp_ellipse(rng.uniform(rows * 0.25, rows * 0.75), rng.uniform(cols * 0.25, cols * 0.75),
                           rng.uniform(1.2, max(1.8, rows * 0.16)), rng.uniform(1.2, max(1.8, cols * 0.16)), primary_cond)
        elif pattern == "scattered_hotspots":
            patch_count = int(rng.integers(3, 7))
            for _ in range(patch_count):
                _stamp_ellipse(rng.uniform(1, rows - 2), rng.uniform(1, cols - 2),
                               rng.uniform(1.0, max(1.5, rows * 0.12)), rng.uniform(1.0, max(1.5, cols * 0.12)), primary_cond)
        elif pattern == "clustered_infestation":
            patch_count = int(rng.integers(3, 6))
            cy0, cx0 = float(rng.uniform(rows * 0.25, rows * 0.75)), float(rng.uniform(cols * 0.25, cols * 0.75))
            for _ in range(patch_count):
                _stamp_ellipse(np.clip(cy0 + rng.normal(0, rows * 0.10), 1, rows - 2),
                               np.clip(cx0 + rng.normal(0, cols * 0.10), 1, cols - 2),
                               rng.uniform(1.2, max(1.8, rows * 0.13)), rng.uniform(1.2, max(1.8, cols * 0.13)), primary_cond)
        elif pattern == "early_stage":
            patch_count = int(rng.integers(2, 4))
            for _ in range(patch_count):
                _stamp_ellipse(rng.uniform(1, rows - 2), rng.uniform(1, cols - 2), 1.0, 1.0, primary_cond)
        elif pattern == "widespread":
            patch_count = int(rng.integers(5, 9))
            for _ in range(patch_count):
                _stamp_ellipse(rng.uniform(0, rows), rng.uniform(0, cols),
                               rng.uniform(rows * 0.22, rows * 0.45), rng.uniform(cols * 0.22, cols * 0.45), primary_cond)
        elif pattern == "mixed_stress":
            patch_count = int(rng.integers(3, 6))
            for i in range(patch_count):
                val = primary_cond if i % 2 == 0 else CONDITION_WATER_STRESS
                _stamp_ellipse(rng.uniform(1, rows - 2), rng.uniform(1, cols - 2),
                               rng.uniform(1.2, max(1.8, rows * 0.14)), rng.uniform(1.2, max(1.8, cols * 0.14)), val)

    affected_mask = condition_grid > 0
    disease_mask = (condition_grid == CONDITION_EARLY_BLIGHT) | (condition_grid == CONDITION_LATE_BLIGHT)
    treatment_eligible_mask = disease_mask.copy()

    # 4. Synthesize observed aerial RGB image (BGR)
    px_per_cell = 6
    img_h, img_w = rows * px_per_cell, cols * px_per_cell
    img = np.zeros((img_h, img_w, 3), dtype=np.float32)

    img[:, :, 0] = rng.normal(42.0, 5.0, (img_h, img_w))
    img[:, :, 1] = rng.normal(145.0, 8.0, (img_h, img_w))
    img[:, :, 2] = rng.normal(55.0, 6.0, (img_h, img_w))

    soil_rows = np.zeros((img_h, img_w), dtype=bool)
    soil_rows[::px_per_cell, :] = True
    img[soil_rows, 0] = 52.0
    img[soil_rows, 1] = 74.0
    img[soil_rows, 2] = 98.0

    cond_px = np.repeat(np.repeat(condition_grid, px_per_cell, axis=0), px_per_cell, axis=1)

    eb = (cond_px == CONDITION_EARLY_BLIGHT) & (~soil_rows)
    img[eb, 0] = rng.normal(30.0, 6.0, int(np.count_nonzero(eb)))
    img[eb, 1] = rng.normal(108.0, 9.0, int(np.count_nonzero(eb)))
    img[eb, 2] = rng.normal(132.0, 9.0, int(np.count_nonzero(eb)))

    lb = (cond_px == CONDITION_LATE_BLIGHT) & (~soil_rows)
    img[lb, 0] = rng.normal(32.0, 6.0, int(np.count_nonzero(lb)))
    img[lb, 1] = rng.normal(72.0, 8.0, int(np.count_nonzero(lb)))
    img[lb, 2] = rng.normal(92.0, 8.0, int(np.count_nonzero(lb)))

    ws = (cond_px == CONDITION_WATER_STRESS) & (~soil_rows)
    img[ws, 0] = rng.normal(42.0, 6.0, int(np.count_nonzero(ws)))
    img[ws, 1] = rng.normal(130.0, 8.0, int(np.count_nonzero(ws)))
    img[ws, 2] = rng.normal(118.0, 8.0, int(np.count_nonzero(ws)))

    if shadow_strength > 0.0:
        sy0 = int(rng.integers(0, max(1, img_h // 2)))
        sy1 = min(img_h, sy0 + int(img_h * 0.35))
        sx0 = int(rng.integers(0, max(1, img_w // 2)))
        sx1 = min(img_w, sx0 + int(img_w * 0.40))
        img[sy0:sy1, sx0:sx1, :] *= (1.0 - shadow_strength)

    img *= brightness_scale
    img += rng.normal(0.0, noise_std, img.shape)
    bgr = np.clip(img, 0, 255).astype(np.uint8)
    if blur_sigma > 0.0:
        k = int(max(3, round(blur_sigma * 2) * 2 + 1))
        bgr = cv2.GaussianBlur(bgr, (k, k), blur_sigma)

    env = SyntheticEnvironment(
        weather_category=weather_cat,
        image_quality_category=quality_cat,
        temperature_c=round(float(temp_c), 1),
        humidity_pct=round(float(rh), 1),
        rainfall_mm=round(float(rain), 1),
        soil_moisture=round(float(soil_m), 3),
        wind_speed_mps=round(wind_mps, 2),
        brightness_scale=round(brightness_scale, 3),
        blur_sigma=round(blur_sigma, 2),
        noise_std=round(noise_std, 2),
        shadow_strength=round(shadow_strength, 2),
        georef_error_m=round(float(rng.uniform(1.2, 6.0)), 2),
    )

    truth = SyntheticFieldTruth(
        scenario_id=scenario_id,
        scenario_seed=scenario_seed,
        field_id=f"SIM-{scenario_id:04d}",
        rows=rows,
        cols=cols,
        cell_size_m=cfg.cell_size_m,
        width_m=round(actual_width_m, 2),
        height_m=round(actual_height_m, 2),
        area_m2=round(actual_area_m2, 2),
        area_ha=round(actual_area_ha, 4),
        spatial_pattern=pattern,
        primary_condition=CONDITION_NAMES[primary_cond],
        condition_grid=condition_grid,
        affected_mask=affected_mask,
        disease_mask=disease_mask,
        treatment_eligible_mask=treatment_eligible_mask,
        environment=env,
        patch_count=patch_count,
    )
    return truth, bgr
