"""Vegetation indices and color features (pure functions).

All operate on BGR images (OpenCV convention) or RGB arrays as noted.
Visible-band only (no NDVI) - suitable for RGB drone cameras.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict

import cv2
import numpy as np


@dataclass
class ZoneFeatures:
    exg_mean: float
    vari_mean: float
    green_pct: float
    yellow_pct: float
    brown_pct: float
    canopy_cover: float
    plant_pixel_count: int
    total_pixel_count: int


def _to_float_rgb(image_bgr: np.ndarray) -> np.ndarray:
    rgb = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB).astype(np.float32)
    return rgb


def exg(image_bgr: np.ndarray) -> np.ndarray:
    """Excess Green index: 2G - R - B. Higher = greener vegetation."""
    rgb = _to_float_rgb(image_bgr)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    return 2 * g - r - b


def vari(image_bgr: np.ndarray) -> np.ndarray:
    """Visible Atmospherically Resistant Index: (G-R)/(G+R-B).
    Visible-band proxy (not NDVI).
    """
    rgb = _to_float_rgb(image_bgr)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]
    denom = g + r - b
    out = np.zeros_like(denom, dtype=np.float32)
    safe = np.abs(denom) > 1e-6
    out[safe] = (g[safe] - r[safe]) / denom[safe]
    return np.clip(out, -2.0, 2.0)


def plant_mask(image_bgr: np.ndarray, exg_threshold: float = 20.0) -> np.ndarray:
    """Boolean mask of plant pixels based on ExG threshold."""
    return exg(image_bgr) > exg_threshold


def hsv_color_fractions(image_bgr: np.ndarray, plant_only: bool = False, exg_threshold: float = 20.0) -> Dict[str, float]:
    """Return fractions of green/yellow/brown pixels.

    If plant_only is True, compute fractions over plant pixels only.
    """
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    h = hsv[:, :, 0].astype(np.float32)  # 0-179 in OpenCV
    s = hsv[:, :, 1].astype(np.float32)  # 0-255
    v = hsv[:, :, 2].astype(np.float32)

    # masks on HSV (OpenCV hue range 0-179)
    # green: hue ~35-85, yellow: ~20-35, brown: ~5-20 or low value/sat brownish
    green = (h >= 35) & (h <= 85) & (s >= 25) & (v >= 25)
    yellow = (h >= 18) & (h < 35) & (s >= 30) & (v >= 30)
    brown = (((h >= 5) & (h < 20)) | ((h >= 0) & (h < 5))) & (s >= 20) & (v >= 20) & (v <= 200)

    if plant_only:
        pm = plant_mask(image_bgr, exg_threshold=exg_threshold)
        denom = int(np.count_nonzero(pm))
        if denom == 0:
            return {"green_pct": 0.0, "yellow_pct": 0.0, "brown_pct": 0.0}
        return {
            "green_pct": float(np.count_nonzero(green & pm) / denom),
            "yellow_pct": float(np.count_nonzero(yellow & pm) / denom),
            "brown_pct": float(np.count_nonzero(brown & pm) / denom),
        }

    total = image_bgr.shape[0] * image_bgr.shape[1]
    return {
        "green_pct": float(np.count_nonzero(green) / total),
        "yellow_pct": float(np.count_nonzero(yellow) / total),
        "brown_pct": float(np.count_nonzero(brown) / total),
    }


def compute_zone_features(image_bgr: np.ndarray, exg_threshold: float = 20.0) -> ZoneFeatures:
    """Compute all Stage 1 features for an image/zone crop."""
    exg_map = exg(image_bgr)
    vari_map = vari(image_bgr)
    pm = exg_map > exg_threshold
    total = int(image_bgr.shape[0] * image_bgr.shape[1])
    plant_count = int(np.count_nonzero(pm))
    canopy_cover = float(plant_count / total) if total > 0 else 0.0

    # means over plant pixels when available, else over whole image
    if plant_count > 0:
        exg_mean = float(np.mean(exg_map[pm]))
        vari_mean = float(np.mean(vari_map[pm]))
    else:
        exg_mean = float(np.mean(exg_map))
        vari_mean = float(np.mean(vari_map))

    colors = hsv_color_fractions(image_bgr, plant_only=False, exg_threshold=exg_threshold)
    return ZoneFeatures(
        exg_mean=exg_mean,
        vari_mean=vari_mean,
        green_pct=colors["green_pct"],
        yellow_pct=colors["yellow_pct"],
        brown_pct=colors["brown_pct"],
        canopy_cover=canopy_cover,
        plant_pixel_count=plant_count,
        total_pixel_count=total,
    )
