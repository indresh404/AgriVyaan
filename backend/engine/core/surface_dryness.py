"""Surface dryness estimation from bare-soil lightness (OpenCV LAB L) and cracks.

Honest naming: this estimates *surface dryness* of the top few millimetres of
bare soil using relative lightness (dL vs the image's own median soil). It is
NOT root-zone soil moisture and NOT a calibrated moisture percentage. Until
calibrated with ground readings, every output is labelled "uncalibrated estimate".
All thresholds live in config.yaml under `surface_dryness:` as STARTING VALUES.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .georef import frame_region_px
from .util import clamp, ensure_dir, rnd

STATES = (
    "likely dry",
    "ok",
    "likely wet",
    "possible standing water or shadow",
    "soil not visible",
)

# BGR colours for overlay (paired with hatch/symbol patterns; never colour alone)
STATE_COLOURS_BGR = {
    "likely dry": (55, 130, 225),                        # warm amber-orange
    "ok": (85, 165, 95),                                 # muted green
    "likely wet": (205, 145, 50),                        # blue
    "possible standing water or shadow": (175, 80, 145), # purple
    "soil not visible": (120, 120, 120),
}


def exg_plant_mask(bgr: np.ndarray, floor: float = 0.08) -> np.ndarray:
    """Plant = chromatic ExG above Otsu AND above a fixed floor.

    The floor stops Otsu from splitting plain soil into false 'plants'.
    """
    b, g, r = [c.astype(np.float32) / 255.0 for c in cv2.split(bgr)]
    s = r + g + b + 1e-6
    exg = (2.0 * g - r - b) / s
    lo, hi = float(exg.min()), float(exg.max())
    if hi - lo < 0.05 or lo >= float(floor) or hi <= float(floor):
        return exg > float(floor)
    e8 = ((exg - lo) / (hi - lo) * 255.0).astype(np.uint8)
    t8, _ = cv2.threshold(e8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    t = lo + (hi - lo) * float(t8) / 255.0
    return exg > max(t, float(floor))


def detect_cracks(L: np.ndarray, soil_mask: np.ndarray, *, crack_k: float = 6.0, crack_min_len: int = 14) -> np.ndarray:
    """Denoise lightness, apply blackhat, and keep only thin elongated pieces."""
    if int(np.count_nonzero(soil_mask)) < 20:
        return np.zeros(L.shape, dtype=bool)
    L8 = np.clip(L, 0, 255).astype(np.uint8)
    L8 = cv2.GaussianBlur(L8, (5, 5), 1.5)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
    bh = cv2.morphologyEx(L8, cv2.MORPH_BLACKHAT, kernel).astype(np.float32)
    bh_soil = bh[soil_mask]
    bmed = float(np.median(bh_soil))
    bmad = 1.4826 * float(np.median(np.abs(bh_soil - bmed))) + 1e-6
    raw = ((bh > (bmed + float(crack_k) * bmad)) & soil_mask).astype(np.uint8)
    n, lab_cc, st, _ = cv2.connectedComponentsWithStats(raw, connectivity=8)
    crack = np.zeros(L.shape, dtype=bool)
    min_len = int(crack_min_len)
    for k in range(1, n):
        w = int(st[k, cv2.CC_STAT_WIDTH])
        h = int(st[k, cv2.CC_STAT_HEIGHT])
        area = int(st[k, cv2.CC_STAT_AREA])
        if max(w, h) >= min_len and area >= min_len:
            crack |= (lab_cc == k)
    return crack


def _confidence_label(score: float, calibrated: bool) -> Tuple[float, str]:
    capped = float(score) if calibrated else min(float(score), 0.65)
    capped = round(clamp(capped, 0.0, 1.0), 3)
    if not calibrated:
        return capped, ("some" if capped >= 0.40 else "weak")
    if capped >= 0.75:
        return capped, "clear difference"
    if capped >= 0.40:
        return capped, "some"
    return capped, "weak"


def _draw_pattern_cell(img: np.ndarray, r0: int, c0: int, r1: int, c1: int, state: str, mask_win: Optional[np.ndarray] = None) -> None:
    """Draw colour + distinct hatch/symbol pattern so state never relies on colour alone."""
    if state == "soil not visible":
        return
    h, w = img.shape[:2]
    c0, c1 = max(0, min(w, c0)), max(0, min(w, c1))
    r0, r1 = max(0, min(h, r0)), max(0, min(h, r1))
    if c1 <= c0 or r1 <= r0:
        return
    colour = STATE_COLOURS_BGR.get(state, (160, 160, 160))
    region = img[r0:r1, c0:c1]
    overlay = region.copy()
    overlay[:] = colour
    blended = (0.42 * overlay + 0.58 * region).astype(np.uint8)
    if mask_win is not None and mask_win.shape == region.shape[:2]:
        region[mask_win] = blended[mask_win]
    else:
        img[r0:r1, c0:c1] = blended

    # Pattern overlay
    pat = np.zeros(region.shape[:2], dtype=np.uint8)
    rh, rw = pat.shape
    if state == "likely dry":
        # Diagonal hatch
        for d in range(-rh, rw, 10):
            cv2.line(pat, (d, 0), (d + rh, rh), 255, 1, cv2.LINE_AA)
    elif state == "likely wet":
        # Horizontal waves / lines
        for y in range(4, rh, 8):
            cv2.line(pat, (0, y), (rw, y), 255, 1, cv2.LINE_AA)
    elif state == "possible standing water or shadow":
        # Crosshatch
        for d in range(-rh, rw, 9):
            cv2.line(pat, (d, 0), (d + rh, rh), 255, 1, cv2.LINE_AA)
            cv2.line(pat, (d + rh, 0), (d, rh), 255, 1, cv2.LINE_AA)
    elif state == "ok":
        # Subtle border tick
        cv2.rectangle(pat, (1, 1), (max(1, rw - 2), max(1, rh - 2)), 255, 1)

    if mask_win is not None and mask_win.shape == pat.shape:
        pat[~mask_win] = 0
    region[pat > 0] = (245, 245, 245) if state != "ok" else (210, 235, 210)
    cv2.rectangle(img, (c0, r0), (c1 - 1, r1 - 1), colour, 1)


def _zone_id_for_cell(cell: Dict[str, Any], zones_info: Optional[Dict[str, Any]], row_idx: int, col_idx: int, rows: int, cols: int) -> str:
    if zones_info and "extent_m" in zones_info and "cx_m" in cell and "cy_m" in cell:
        zx0, zy0, zx1, zy1 = zones_info["extent_m"]
        zrows = int(zones_info.get("rows", 6))
        zcols = int(zones_info.get("cols", 6))
        zc = min(zcols - 1, max(0, int((cell["cx_m"] - zx0) / max(1e-6, zx1 - zx0) * zcols)))
        zr = min(zrows - 1, max(0, int((cell["cy_m"] - zy0) / max(1e-6, zy1 - zy0) * zrows)))
        return f"Z{zr + 1}{chr(65 + zc)}"
    zr = min(5, max(0, int(row_idx * 6 / max(1, rows))))
    zc = min(5, max(0, int(col_idx * 6 / max(1, cols))))
    return f"Z{zr + 1}{chr(65 + zc)}"


def _dl_histogram(dl_values: np.ndarray, dry_dl: float, wet_dl: float, bins: int = 24) -> Dict[str, Any]:
    if dl_values.size == 0:
        return {"counts": [], "edges": [], "dry_dl": dry_dl, "wet_dl": wet_dl}
    lo = float(min(-60.0, np.percentile(dl_values, 1)))
    hi = float(max(40.0, np.percentile(dl_values, 99)))
    counts, edges = np.histogram(dl_values, bins=bins, range=(lo, hi))
    return {
        "counts": [int(c) for c in counts],
        "edges": [round(float(e), 2) for e in edges],
        "dry_dl": float(dry_dl),
        "wet_dl": float(wet_dl),
    }


def analyze_surface_dryness(
    cfg,
    bgr: np.ndarray,
    *,
    plant_mask: Optional[np.ndarray] = None,
    hsv_labels: Optional[np.ndarray] = None,
    polygon_mask: Optional[np.ndarray] = None,
    valid_mask: Optional[np.ndarray] = None,
    cells_info: Optional[Dict[str, Any]] = None,
    zones_info: Optional[Dict[str, Any]] = None,
    geom: Optional[Dict[str, Any]] = None,
    quality: Optional[Dict[str, Any]] = None,
    calibrated: bool = False,
    run_dir: Optional[Path] = None,
    prefix: str = "surface_dryness",
) -> Dict[str, Any]:
    """Compute surface dryness per cell, per zone, and for the whole crop."""
    from .vegetation import SOIL, classify_hsv

    scfg = cfg.section("surface_dryness")
    exg_floor = float(scfg.get("exg_floor", 0.08))
    shadow_v = int(scfg.get("shadow_v", 18))
    min_soil_frac = float(scfg.get("min_soil_frac", 0.15))
    min_crop_soil_share = float(scfg.get("min_crop_soil_share", 0.10))
    dry_dl = float(scfg.get("dry_dl", 12.0))
    wet_dl = float(scfg.get("wet_dl", -12.0))
    water_dl = float(scfg.get("water_dl", -45.0))
    water_tex = float(scfg.get("water_tex", 4.0))
    crack_k = float(scfg.get("crack_k", 6.0))
    crack_min_len = int(scfg.get("crack_min_len", 14))
    crack_cell = float(scfg.get("crack_cell", 0.04))
    crack_support_dl = float(scfg.get("crack_support_dl", 6.0))
    edge_buffer_m = float(scfg.get("edge_buffer_m", 1.5))

    H, W = bgr.shape[:2]
    poly = np.ones((H, W), dtype=bool) if polygon_mask is None else polygon_mask.astype(bool)
    valid = np.ones((H, W), dtype=bool) if valid_mask is None else valid_mask.astype(bool)
    crop_valid = poly & valid
    crop_px = int(np.count_nonzero(crop_valid))

    plant = exg_plant_mask(bgr, floor=exg_floor) if plant_mask is None else plant_mask.astype(bool)
    labels = classify_hsv(bgr, cfg) if hsv_labels is None else hsv_labels
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    L = lab[..., 0].astype(np.float32)
    V = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[..., 2]

    # Soil must come from the HSV soil class (with the shadow mask), not from "not plant".
    soil = crop_valid & (labels == SOIL) & (~plant) & (V >= shadow_v)
    soil_px = int(np.count_nonzero(soil))
    soil_visible_share = round(float(soil_px / max(1, crop_px)), 4)

    cal_label = "calibrated" if calibrated else "uncalibrated estimate"

    if soil_px < 100 or soil_visible_share < min_crop_soil_share:
        reason = (
            "Too little bare soil is visible in this photo."
            if soil_visible_share < min_crop_soil_share
            else "Too few bare soil pixels were found."
        )
        return {
            "usable": False,
            "calibrated": bool(calibrated),
            "calibration_label": cal_label,
            "thresholds_label": "STARTING VALUES (uncalibrated)",
            "soil_visible_share": soil_visible_share,
            "soil_visible_pct": round(soil_visible_share * 100.0, 2),
            "ref_L": None,
            "base_crack": 0.0,
            "cells": [],
            "zones": [],
            "counts": {s: 0 for s in STATES},
            "shares_pct": {s: 0.0 for s in STATES},
            "dominant_state": "soil not visible",
            "confidence": "weak",
            "summary_en": f"{reason} Surface dryness is skipped.",
            "reason": reason,
            "histogram": _dl_histogram(np.array([], dtype=np.float32), dry_dl, wet_dl),
            "images": {},
        }

    ref_L = float(np.median(L[soil]))
    crack = detect_cracks(L, soil, crack_k=crack_k, crack_min_len=crack_min_len)

    # Distance from crop boundary for edge confidence penalty
    dist_px = cv2.distanceTransform(crop_valid.astype(np.uint8), cv2.DIST_L2, 3)
    px_per_m = float((geom or {}).get("px_per_m", 20.0))
    edge_px_req = max(1.0, edge_buffer_m * px_per_m)
    q_passed = bool((quality or {}).get("passed", True))

    # Build windows either from Stage 1 2m cells or fallback 6x6 grid
    windows: List[Dict[str, Any]] = []
    if cells_info and geom and cells_info.get("cells"):
        rows = int(cells_info.get("rows", 6))
        cols = int(cells_info.get("cols", 6))
        for c in cells_info["cells"]:
            if c.get("no_data"):
                continue
            c0, r0, c1, r1 = frame_region_px(geom, c["x0_m"], c["y0_m"], c["x1_m"], c["y1_m"])
            if c1 <= c0 or r1 <= r0:
                continue
            windows.append({
                "cell_id": c["cell_id"],
                "row": int(c["row"]),
                "col": int(c["col"]),
                "x_m": c["cx_m"],
                "y_m": c["cy_m"],
                "zone_id": _zone_id_for_cell(c, zones_info, int(c["row"]), int(c["col"]), rows, cols),
                "r0": r0, "c0": c0, "r1": r1, "c1": c1,
            })
    else:
        rows = int(scfg.get("grid_fallback_rows", 6))
        cols = int(scfg.get("grid_fallback_cols", 6))
        for r in range(rows):
            for col in range(cols):
                r0, r1 = r * H // rows, (r + 1) * H // rows
                c0, c1 = col * W // cols, (col + 1) * W // cols
                windows.append({
                    "cell_id": f"c{col:02d}_r{r:02d}",
                    "row": r,
                    "col": col,
                    "x_m": round((col + 0.5), 2),
                    "y_m": round((r + 0.5), 2),
                    "zone_id": _zone_id_for_cell({}, zones_info, r, col, rows, cols),
                    "r0": r0, "c0": c0, "r1": r1, "c1": c1,
                })

    out_cells: List[Dict[str, Any]] = []
    crack_densities: List[float] = []
    for w in windows:
        r0, c0, r1, c1 = w["r0"], w["c0"], w["r1"], w["c1"]
        win_valid = crop_valid[r0:r1, c0:c1]
        win_valid_n = int(np.count_nonzero(win_valid))
        if win_valid_n == 0:
            continue
        sm = soil[r0:r1, c0:c1]
        sm_n = int(np.count_nonzero(sm))
        frac = float(sm_n / max(1, win_valid_n))
        if frac < min_soil_frac or sm_n < 10:
            out_cells.append({
                "cell_id": w["cell_id"],
                "zone_id": w["zone_id"],
                "row": w["row"],
                "col": w["col"],
                "x_m": w["x_m"],
                "y_m": w["y_m"],
                "soil_frac": round(frac, 3),
                "dL": None,
                "texture": None,
                "crack": None,
                "state": "soil not visible",
                "confidence_score": 0.0,
                "confidence": "weak",
                "bounds_px": [c0, r0, c1, r1],
            })
            continue

        L_soil = L[r0:r1, c0:c1][sm]
        dL = float(np.median(L_soil) - ref_L)
        tex = float(np.std(L_soil))
        cd = float(np.count_nonzero(crack[r0:r1, c0:c1]) / max(1, sm_n))
        crack_densities.append(cd)

        if dL <= water_dl and tex < water_tex:
            state = "possible standing water or shadow"
        elif dL >= dry_dl:
            state = "likely dry"
        elif dL <= wet_dl:
            state = "likely wet"
        else:
            state = "ok"

        edge_d = float(np.mean(dist_px[r0:r1, c0:c1][sm]))
        edge_factor = clamp(edge_d / edge_px_req, 0.25, 1.0)
        soil_factor = clamp(frac / 0.50, 0.25, 1.0)
        q_factor = 1.0 if q_passed else 0.55
        raw_conf = 0.50 * soil_factor + 0.30 * q_factor + 0.20 * edge_factor
        conf_score, conf_lbl = _confidence_label(raw_conf, calibrated)

        out_cells.append({
            "cell_id": w["cell_id"],
            "zone_id": w["zone_id"],
            "row": w["row"],
            "col": w["col"],
            "x_m": w["x_m"],
            "y_m": w["y_m"],
            "soil_frac": round(frac, 3),
            "dL": round(dL, 2),
            "texture": round(tex, 2),
            "crack": round(cd, 4),
            "state": state,
            "confidence_score": conf_score,
            "confidence": conf_lbl,
            "bounds_px": [c0, r0, c1, r1],
        })

    base_crack = float(np.median(crack_densities)) if crack_densities else 0.0
    crack_upgrades = 0
    for c in out_cells:
        if c["crack"] is not None and c["state"] == "ok" and c["dL"] >= crack_support_dl:
            if (c["crack"] - base_crack) > crack_cell:
                c["state"] = "likely dry"
                c["upgraded_by_cracks"] = True
                crack_upgrades += 1

    # Counts & shares
    counts = {s: 0 for s in STATES}
    for c in out_cells:
        counts[c["state"]] = counts.get(c["state"], 0) + 1
    total_cells = max(1, len(out_cells))
    visible_cells = [c for c in out_cells if c["state"] != "soil not visible"]
    vis_n = max(1, len(visible_cells))
    shares_pct = {s: round(counts[s] / total_cells * 100.0, 1) for s in STATES}
    visible_shares_pct = {
        s: round(counts[s] / vis_n * 100.0, 1)
        for s in STATES if s != "soil not visible"
    }

    # Dominant visible state
    vis_states = [s for s in STATES if s != "soil not visible"]
    dominant = max(vis_states, key=lambda s: counts[s]) if visible_cells else "soil not visible"

    # Per-zone aggregation
    by_zone: Dict[str, List[Dict[str, Any]]] = {}
    for c in out_cells:
        by_zone.setdefault(c["zone_id"], []).append(c)
    zones_out: List[Dict[str, Any]] = []
    for zid in sorted(by_zone):
        zcells = by_zone[zid]
        zvis = [c for c in zcells if c["state"] != "soil not visible"]
        zcounts = {s: sum(1 for c in zcells if c["state"] == s) for s in STATES}
        zdom = max(vis_states, key=lambda s: zcounts[s]) if zvis else "soil not visible"
        mean_dl = round(float(np.mean([c["dL"] for c in zvis])), 2) if zvis else None
        mean_conf = float(np.mean([c["confidence_score"] for c in zvis])) if zvis else 0.0
        _, zconf_lbl = _confidence_label(mean_conf, calibrated)
        zones_out.append({
            "zone_id": zid,
            "cell_count": len(zcells),
            "visible_cells": len(zvis),
            "dominant_state": zdom,
            "mean_dL": mean_dl,
            "confidence": zconf_lbl,
            "counts": zcounts,
        })

    # Whole-crop confidence
    crop_conf_score = float(np.mean([c["confidence_score"] for c in visible_cells])) if visible_cells else 0.0
    crop_conf_score, crop_conf_lbl = _confidence_label(crop_conf_score, calibrated)

    # Plain summary (<= 8 words per sentence)
    if not visible_cells:
        summary_en = "Soil is hidden by leaves. Surface dryness is unknown."
    else:
        summary_en = (
            f"Soil is visible in {len(visible_cells)} of {len(out_cells)} cells. "
            f"Most visible soil looks {dominant}. "
            f"This is an {cal_label}."
        )

    dl_soil_vals = (L[soil] - ref_L)
    hist = _dl_histogram(dl_soil_vals, dry_dl, wet_dl)

    # Optional visual outputs
    images: Dict[str, str] = {}
    if run_dir is not None:
        img_dir = ensure_dir(Path(run_dir) / "images")
        # 1. State overlay (with hatch patterns)
        overlay_img = bgr.copy()
        for c in out_cells:
            c0, r0, c1, r1 = c["bounds_px"]
            win_soil = soil[r0:r1, c0:c1]
            _draw_pattern_cell(overlay_img, r0, c0, r1, c1, c["state"], mask_win=win_soil)
        ov_name = f"{prefix}_overlay.png"
        cv2.imwrite(str(img_dir / ov_name), overlay_img)
        images["overlay"] = f"images/{ov_name}"

        # 2. Lightness (dL) map
        dl_norm = np.clip((L - ref_L + 50.0) / 100.0 * 255.0, 0, 255).astype(np.uint8)
        l_color = cv2.applyColorMap(dl_norm, cv2.COLORMAP_BONE)
        l_color[~soil] = (40, 40, 40)
        l_name = f"{prefix}_lightness.png"
        cv2.imwrite(str(img_dir / l_name), l_color)
        images["lightness"] = f"images/{l_name}"

        # 3. Crack mask overlay
        crack_vis = bgr.copy()
        crack_vis[~soil] = (crack_vis[~soil] * 0.45).astype(np.uint8)
        crack_vis[crack] = (40, 60, 240)
        c_name = f"{prefix}_cracks.png"
        cv2.imwrite(str(img_dir / c_name), crack_vis)
        images["cracks"] = f"images/{c_name}"

    return {
        "usable": True,
        "calibrated": bool(calibrated),
        "calibration_label": cal_label,
        "thresholds_label": "STARTING VALUES (uncalibrated)" if not calibrated else "CALIBRATED",
        "soil_visible_share": soil_visible_share,
        "soil_visible_pct": round(soil_visible_share * 100.0, 2),
        "ref_L": rnd(ref_L, 2),
        "base_crack": round(base_crack, 4),
        "crack_upgrades": crack_upgrades,
        "cell_count": len(out_cells),
        "visible_cell_count": len(visible_cells),
        "not_visible_cell_count": counts["soil not visible"],
        "cells": out_cells,
        "zones": zones_out,
        "counts": counts,
        "shares_pct": shares_pct,
        "visible_shares_pct": visible_shares_pct,
        "dominant_state": dominant,
        "confidence": crop_conf_lbl,
        "confidence_score": crop_conf_score,
        "summary_en": summary_en,
        "histogram": hist,
        "images": images,
        "limits_note": "Surface only. Shadows, soil type and canopy affect this. Not a moisture measurement.",
    }


def analyze_closeup_dryness(
    cfg,
    closeup_bgr: np.ndarray,
    *,
    plant_mask: Optional[np.ndarray] = None,
    quality: Optional[Dict[str, Any]] = None,
    run_dir: Optional[Path] = None,
    closeup_id: str = "closeup",
) -> Dict[str, Any]:
    """Run surface dryness on a close-up ONLY if enough bare soil is visible."""
    scfg = cfg.section("surface_dryness")
    exg_floor = float(scfg.get("exg_floor", 0.08))
    shadow_v = int(scfg.get("shadow_v", 18))
    min_share = float(scfg.get("min_crop_soil_share", 0.10))

    plant = exg_plant_mask(closeup_bgr, floor=exg_floor) if plant_mask is None else plant_mask.astype(bool)
    V = cv2.cvtColor(closeup_bgr, cv2.COLOR_BGR2HSV)[..., 2]
    soil = (~plant) & (V >= shadow_v)
    soil_share = float(np.count_nonzero(soil) / max(1, closeup_bgr.shape[0] * closeup_bgr.shape[1]))
    if soil_share < min_share:
        return {
            "skipped": True,
            "soil_visible_share": round(soil_share, 4),
            "reason": "soil not visible (dense canopy in close-up)",
        }
    res = analyze_surface_dryness(
        cfg,
        closeup_bgr,
        plant_mask=plant,
        quality=quality,
        run_dir=run_dir,
        prefix=f"surface_dryness_{closeup_id}",
    )
    res["skipped"] = False
    return res
