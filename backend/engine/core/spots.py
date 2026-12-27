"""Spot candidate detection for close-up photos.

Brown or dark regions inside the ExG plant mask are grouped with morphology
and filtered by size. The output is a visible affected area, not yield loss
and not a diagnosis.
"""
from __future__ import annotations

from typing import Any, Dict, List

import cv2
import numpy as np

from .util import rnd


def _kernel(size: int) -> np.ndarray:
    k = max(1, int(size))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))


def spot_candidate_mask(image_bgr: np.ndarray, plant: np.ndarray, cfg) -> Dict[str, Any]:
    """Return boolean candidate mask and the intermediate brown/dark masks."""
    hsv_cfg = cfg.section("stage2").get("hsv", {})
    sb = hsv_cfg.get("spot_brown", {"h_min": 0, "h_max": 22, "s_min": 40, "v_min": 25, "v_max": 175, "hue_wrap_min": 160})
    sd = hsv_cfg.get("spot_dark", {"v_min": 20, "v_max": 85, "s_max": 170})
    shadow_v = int(cfg.get("stage2.spot.shadow_v_max", 55))

    hsv = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2HSV)
    h = hsv[:, :, 0].astype(np.int16)
    s = hsv[:, :, 1].astype(np.int16)
    v = hsv[:, :, 2].astype(np.int16)

    brown = (((h >= int(sb["h_min"])) & (h <= int(sb["h_max"]))) | (h >= int(sb.get("hue_wrap_min", 160)))) \
        & (s >= int(sb["s_min"])) & (v >= int(sb["v_min"])) & (v <= int(sb["v_max"]))
    dark = (v >= int(sd["v_min"])) & (v <= int(sd["v_max"])) & (s <= int(sd["s_max"]))
    shadow = v <= shadow_v
    cand = (brown | dark) & plant & (~shadow)

    cand_u8 = cand.astype(np.uint8) * 255
    opened = cv2.morphologyEx(cand_u8, cv2.MORPH_OPEN, _kernel(cfg.get("stage2.spot.open_kernel_px", 3)))
    closed = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, _kernel(cfg.get("stage2.spot.close_kernel_px", 5)))
    return {"mask": closed > 0, "brown": brown, "dark": dark, "shadow": shadow}


def detect_spots(image_bgr: np.ndarray, plant: np.ndarray, cfg) -> Dict[str, Any]:
    """Connected brown/dark regions inside the plant mask with size filtering."""
    plant_px = int(np.count_nonzero(plant))
    candidates = spot_candidate_mask(image_bgr, plant, cfg)
    cand = candidates["mask"]
    scfg = cfg.get("stage2.spot", {})
    min_area = int(scfg.get("min_area_px", 8))
    max_share = float(scfg.get("max_area_pct_of_plant", 8.0)) / 100.0

    num, cc, stats, centroids = cv2.connectedComponentsWithStats(cand.astype(np.uint8), connectivity=8)
    spots: List[Dict[str, Any]] = []
    for k in range(1, num):
        area = int(stats[k, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        if plant_px > 0 and area > max_share * plant_px:
            continue
        x = int(stats[k, cv2.CC_STAT_LEFT])
        y = int(stats[k, cv2.CC_STAT_TOP])
        w = int(stats[k, cv2.CC_STAT_WIDTH])
        h = int(stats[k, cv2.CC_STAT_HEIGHT])
        spots.append({
            "x": x, "y": y, "w": w, "h": h,
            "area_px": area,
            "share_of_plant_pct": rnd(area / max(1, plant_px) * 100.0, 3),
            "centroid": [rnd(float(centroids[k][0]), 1), rnd(float(centroids[k][1]), 1)],
            "fill_ratio": rnd(area / max(1.0, float(w * h)), 3),
        })
    spots.sort(key=lambda s: s["area_px"], reverse=True)
    for i, s in enumerate(spots, start=1):
        s["spot_id"] = f"S{i}"
    total = int(sum(s["area_px"] for s in spots))
    return {
        "spots": spots,
        "spot_count": len(spots),
        "spot_area_px": total,
        "plant_area_px": plant_px,
        "affected_share_pct": rnd(total / max(1, plant_px) * 100.0, 3),
        "candidate_pixels": int(np.count_nonzero(cand)),
        "rule": {
            "brown_or_dark_inside_plant_mask": True,
            "open_kernel_px": int(scfg.get("open_kernel_px", 3)),
            "close_kernel_px": int(scfg.get("close_kernel_px", 5)),
            "min_area_px": min_area,
            "max_area_pct_of_plant": float(scfg.get("max_area_pct_of_plant", 8.0)),
        },
        "_candidate_mask": cand,
    }


def annotate_spots(image_bgr: np.ndarray, spots: List[Dict[str, Any]]) -> np.ndarray:
    out = image_bgr.copy()
    height, width = out.shape[:2]
    thickness = max(1, int(round(max(height, width) / 400.0)))
    scale = max(0.45, min(1.0, max(height, width) / 900.0))
    for s in spots:
        x0, y0, x1, y1 = s["x"], s["y"], s["x"] + s["w"], s["y"] + s["h"]
        cv2.rectangle(out, (x0, y0), (x1, y1), (0, 60, 255), thickness, cv2.LINE_AA)
        cv2.putText(out, s["spot_id"], (x0, max(14, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), thickness + 2, cv2.LINE_AA)
        cv2.putText(out, s["spot_id"], (x0, max(14, y0 - 4)), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 220, 255), thickness, cv2.LINE_AA)
    return out
