"""Vegetation indices, ExG thresholding, HSV classes and colour maps.

Reuses app.services.vision.indices (exg, vari, plant_mask) and adds an
Otsu threshold with a guarded fallback, a shadow mask and HSV class labels.
Visible-band only: no NDVI.
"""
from __future__ import annotations

from typing import Any, Dict, Tuple

import cv2
import numpy as np

from .util import app_import, rnd

_indices = app_import("app.services.vision.indices")

# class label codes
SOIL, GREEN, YELLOW_DRY, BROWN, SHADOW = 0, 1, 2, 3, 4
CLASS_NAMES = {SOIL: "soil", GREEN: "green", YELLOW_DRY: "yellow_dry", BROWN: "brown", SHADOW: "shadow"}
# BGR colours for the class image
CLASS_COLOURS_BGR = {
    SOIL: (150, 165, 175),
    GREEN: (60, 165, 60),
    YELLOW_DRY: (40, 205, 235),
    BROWN: (50, 85, 135),
    SHADOW: (70, 60, 60),
}


def exg_map(image_bgr: np.ndarray) -> np.ndarray:
    return _indices.exg(image_bgr).astype(np.float32)


def vari_map(image_bgr: np.ndarray, clip: float = 2.0) -> np.ndarray:
    return np.clip(_indices.vari(image_bgr).astype(np.float32), -float(clip), float(clip))


def shadow_mask(image_bgr: np.ndarray, v_max: int = 55) -> np.ndarray:
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    return hsv[:, :, 2] <= int(v_max)


def otsu_threshold(exg: np.ndarray, cfg) -> Dict[str, Any]:
    """Otsu on ExG (clipped to 0..255) with a guarded fallback threshold.

    Guard: the Otsu value must sit inside [otsu_min_threshold, otsu_max_threshold]
    and the resulting plant share inside [otsu_min_plant_fraction, otsu_max_plant_fraction].
    Otherwise the configured STARTING VALUE exg_threshold is used.
    """
    vcfg = cfg.section("vegetation")
    fallback = float(vcfg.get("exg_threshold", 20.0))
    scaled = np.clip(exg, 0.0, 255.0).astype(np.uint8)
    otsu_val, _ = cv2.threshold(scaled, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    otsu_val = float(otsu_val)
    plant_fraction = float(np.count_nonzero(exg > otsu_val) / max(1, exg.size))
    lo = float(vcfg.get("otsu_min_threshold", 8.0))
    hi = float(vcfg.get("otsu_max_threshold", 70.0))
    fmin = float(vcfg.get("otsu_min_plant_fraction", 0.005))
    fmax = float(vcfg.get("otsu_max_plant_fraction", 0.97))
    ok = (lo <= otsu_val <= hi) and (fmin <= plant_fraction <= fmax)
    reason = "otsu accepted"
    if not ok:
        problems = []
        if not (lo <= otsu_val <= hi):
            problems.append(f"threshold {otsu_val:.1f} outside [{lo}, {hi}]")
        if not (fmin <= plant_fraction <= fmax):
            problems.append(f"plant share {plant_fraction:.4f} outside [{fmin}, {fmax}]")
        reason = "; ".join(problems) + "; fallback used"
    return {
        "threshold": round(otsu_val if ok else fallback, 2),
        "method": "otsu" if ok else "fallback",
        "otsu_threshold": round(otsu_val, 2),
        "otsu_ok": bool(ok),
        "otsu_plant_fraction": round(plant_fraction, 4),
        "fallback_threshold": fallback,
        "reason": reason,
    }


def plant_mask(image_bgr: np.ndarray, threshold: float) -> np.ndarray:
    return _indices.plant_mask(image_bgr, exg_threshold=float(threshold))


def classify_hsv(image_bgr: np.ndarray, cfg) -> np.ndarray:
    """Per-pixel class label (SOIL/GREEN/YELLOW_DRY/BROWN/SHADOW) from HSV ranges in config."""
    hcfg = cfg.section("hsv")
    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    h = hsv[:, :, 0].astype(np.int16)
    s = hsv[:, :, 1].astype(np.int16)
    v = hsv[:, :, 2].astype(np.int16)

    def _range_mask(sec: Dict[str, Any]) -> np.ndarray:
        return (
            (h >= int(sec["h_min"])) & (h <= int(sec["h_max"]))
            & (s >= int(sec["s_min"])) & (s <= int(sec["s_max"]))
            & (v >= int(sec["v_min"])) & (v <= int(sec["v_max"]))
        )

    labels = np.full(h.shape, SOIL, dtype=np.uint8)
    labels[_range_mask(hcfg["brown"])] = BROWN
    labels[_range_mask(hcfg["yellow"])] = YELLOW_DRY
    labels[_range_mask(hcfg["green"])] = GREEN
    labels[v <= int(hcfg.get("shadow", {}).get("v_max", 55))] = SHADOW
    return labels


def class_shares(labels: np.ndarray, mask: np.ndarray) -> Dict[str, float]:
    """Shares of each class inside mask (0..1, sum to 1 when mask is non-empty)."""
    total = int(np.count_nonzero(mask))
    out = {"green_pct": 0.0, "yellow_dry_pct": 0.0, "brown_pct": 0.0, "soil_pct": 0.0, "shadow_pct": 0.0}
    if total == 0:
        return out
    inside = labels[mask]
    out["green_pct"] = float(np.count_nonzero(inside == GREEN) / total)
    out["yellow_dry_pct"] = float(np.count_nonzero(inside == YELLOW_DRY) / total)
    out["brown_pct"] = float(np.count_nonzero(inside == BROWN) / total)
    out["soil_pct"] = float(np.count_nonzero(inside == SOIL) / total)
    out["shadow_pct"] = float(np.count_nonzero(inside == SHADOW) / total)
    return out


def class_share_view(shares: Dict[str, float]) -> Dict[str, float]:
    """Percentages rounded for display, plus dry_pct = yellow_dry + brown."""
    out = {k: rnd(v * 100.0, 2) for k, v in shares.items()}
    out["dry_pct"] = rnd((shares.get("yellow_dry_pct", 0.0) + shares.get("brown_pct", 0.0)) * 100.0, 2)
    return out


def render_classes(labels: np.ndarray, inside_mask: np.ndarray, dim: float = 0.28) -> np.ndarray:
    """Colour image of HSV classes; pixels outside the crop polygon are dimmed."""
    height, width = labels.shape
    out = np.zeros((height, width, 3), dtype=np.uint8)
    for code, colour in CLASS_COLOURS_BGR.items():
        out[labels == code] = colour
    out[~inside_mask] = (out[~inside_mask].astype(np.float32) * dim).astype(np.uint8)
    return out


def exg_heat(exg: np.ndarray, inside_mask: np.ndarray) -> np.ndarray:
    """Colour heat map of ExG (0..255 mapped to TURBO); outside crop dimmed."""
    norm = np.clip((exg + 60.0) / 360.0, 0.0, 1.0)
    u8 = (norm * 255.0).astype(np.uint8)
    colour = cv2.applyColorMap(u8, cv2.COLORMAP_TURBO)
    colour[~inside_mask] = (colour[~inside_mask].astype(np.float32) * 0.3).astype(np.uint8)
    return colour


def exg_histogram(exg: np.ndarray, mask: np.ndarray, threshold: float, bins: int = 48) -> Dict[str, Any]:
    vals = exg[mask].astype(np.float32)
    lo, hi = -60.0, 300.0
    if vals.size == 0:
        return {"bins": [], "counts": [], "lo": lo, "hi": hi, "threshold": float(threshold)}
    counts, edges = np.histogram(vals, bins=bins, range=(lo, hi))
    centres = [(float(edges[i]) + float(edges[i + 1])) / 2.0 for i in range(len(counts))]
    return {
        "bins": [round(c, 1) for c in centres],
        "counts": [int(c) for c in counts],
        "lo": lo,
        "hi": hi,
        "threshold": round(float(threshold), 2),
    }


def plant_mask_view(mask: np.ndarray) -> np.ndarray:
    u8 = (mask.astype(np.uint8) * 255)
    return cv2.cvtColor(u8, cv2.COLOR_GRAY2BGR)
