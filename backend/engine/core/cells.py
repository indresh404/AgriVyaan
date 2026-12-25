"""Analysis cells (2 m) and the 6x6 zone grid in the local metre frame.

Cell statistics use only pixels inside the crop polygon and inside the warped
photo. A cell or zone with too few valid pixels is marked ``no_data`` instead
of being guessed.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from . import vegetation as veg
from .georef import frame_region_px
from .util import rnd


def _window_stats(window_labels: np.ndarray, window_exg: np.ndarray, window_vari: np.ndarray, valid: np.ndarray) -> Dict[str, Any]:
    inside = window_labels[valid]
    total = int(inside.size)
    out: Dict[str, Any] = {}
    for code, name in ((veg.GREEN, "green"), (veg.YELLOW_DRY, "yellow_dry"), (veg.BROWN, "brown"), (veg.SOIL, "soil"), (veg.SHADOW, "shadow")):
        out[name + "_pct"] = round(float(np.count_nonzero(inside == code) / total * 100.0), 3) if total else 0.0
    out["dry_pct"] = round(out["yellow_dry_pct"] + out["brown_pct"], 3)
    exg_vals = window_exg[valid]
    vari_vals = window_vari[valid]
    out["exg_mean"] = round(float(np.mean(exg_vals)), 2) if exg_vals.size else None
    out["vari_mean"] = round(float(np.mean(vari_vals)), 4) if vari_vals.size else None
    return out


def compute_cells(
    cfg,
    geom: Dict[str, Any],
    labels: np.ndarray,
    exg: np.ndarray,
    vari: np.ndarray,
    polygon_mask: np.ndarray,
    valid_mask: np.ndarray,
) -> Dict[str, Any]:
    ccfg = cfg.section("cells")
    size = float(ccfg.get("size_m", 2.0))
    min_valid = int(ccfg.get("min_valid_pixels", 40))
    min_cov = float(ccfg.get("min_polygon_coverage", 0.35))
    xmin, ymin, xmax, ymax = geom["extent_m"]
    ncols = max(1, int(math.ceil((xmax - xmin) / size - 1e-9)))
    nrows = max(1, int(math.ceil((ymax - ymin) / size - 1e-9)))

    cells: List[Dict[str, Any]] = []
    for row in range(nrows):
        for col in range(ncols):
            x0 = xmin + col * size
            y0 = ymin + row * size
            x1, y1 = x0 + size, y0 + size
            c0, r0, c1, r1 = frame_region_px(geom, x0, y0, x1, y1)
            total_px = max(0, (c1 - c0)) * max(0, (r1 - r0))
            if total_px == 0:
                continue
            inside = polygon_mask[r0:r1, c0:c1]
            inside_px = int(np.count_nonzero(inside))
            coverage = inside_px / float(total_px)
            if coverage < min_cov:
                continue
            valid = inside & valid_mask[r0:r1, c0:c1]
            valid_px = int(np.count_nonzero(valid))
            cell: Dict[str, Any] = {
                "cell_id": f"c{col:02d}_r{row:02d}",
                "col": col,
                "row": row,
                "x0_m": round(x0, 3),
                "y0_m": round(y0, 3),
                "x1_m": round(x1, 3),
                "y1_m": round(y1, 3),
                "cx_m": round((x0 + x1) / 2.0, 3),
                "cy_m": round((y0 + y1) / 2.0, 3),
                "coverage": round(coverage, 3),
                "valid_px": valid_px,
                "no_data": False,
                "poor": False,
                "green_pct": None,
                "dry_pct": None,
                "soil_pct": None,
                "shadow_pct": None,
                "yellow_pct": None,
                "brown_pct": None,
                "exg_mean": None,
                "vari_mean": None,
            }
            if valid_px < min_valid:
                cell["no_data"] = True
                cells.append(cell)
                continue
            stats = _window_stats(labels[r0:r1, c0:c1], exg[r0:r1, c0:c1], vari[r0:r1, c0:c1], valid)
            cell["green_pct"] = stats["green_pct"]
            cell["dry_pct"] = stats["dry_pct"]
            cell["soil_pct"] = stats["soil_pct"]
            cell["shadow_pct"] = stats["shadow_pct"]
            cell["yellow_pct"] = stats["yellow_dry_pct"]
            cell["brown_pct"] = stats["brown_pct"]
            cell["exg_mean"] = stats["exg_mean"]
            cell["vari_mean"] = stats["vari_mean"]
            cells.append(cell)

    acfg = cfg.section("areas")
    mad_k = float(acfg.get("mad_k", 1.5))
    floor = float(acfg.get("green_floor_pct", 12.0))
    data_cells = [c for c in cells if not c["no_data"]]
    if data_cells:
        greens = np.array([c["green_pct"] for c in data_cells], dtype=np.float64)
        median = float(np.median(greens))
        mad = float(np.median(np.abs(greens - median)))
        cut = median - mad_k * mad
        poor_count = 0
        for c in data_cells:
            if c["green_pct"] < cut and c["green_pct"] < floor:
                c["poor"] = True
                poor_count += 1
    else:
        median = mad = cut = None
        poor_count = 0

    return {
        "size_m": size,
        "origin_m": [round(xmin, 3), round(ymin, 3)],
        "cols": ncols,
        "rows": nrows,
        "count": len(cells),
        "data_cells": len(data_cells),
        "no_data_cells": len(cells) - len(data_cells),
        "median_green_pct": None if median is None else round(median, 3),
        "mad_green_pct": None if mad is None else round(mad, 3),
        "green_cut_pct": None if cut is None else round(cut, 3),
        "green_floor_pct": floor,
        "mad_k": mad_k,
        "poor_cell_count": poor_count,
        "cells": cells,
    }


def compute_zones(
    cfg,
    geom: Dict[str, Any],
    labels: np.ndarray,
    exg: np.ndarray,
    vari: np.ndarray,
    cells: Dict[str, Any],
    polygon_mask: np.ndarray,
    valid_mask: np.ndarray,
) -> Dict[str, Any]:
    zcfg = cfg.section("zones")
    rows = int(zcfg.get("rows", 6))
    cols = int(zcfg.get("cols", 6))
    min_valid = int(cfg.get("cells.min_valid_pixels", 40))
    xmin, ymin, xmax, ymax = geom["extent_m"]
    zw = (xmax - xmin) / cols
    zh = (ymax - ymin) / rows
    zone_list: List[Dict[str, Any]] = []
    for row in range(rows):  # row 0 = top (north-most), so A1 is top-left
        for col in range(cols):
            x0 = xmin + col * zw
            x1 = x0 + zw
            y1 = ymax - row * zh
            y0 = y1 - zh
            zone_id = f"{chr(ord('A') + col)}{row + 1}"
            c0, r0, c1, r1 = frame_region_px(geom, x0, y0, x1, y1)
            inside = polygon_mask[r0:r1, c0:c1]
            valid = inside & valid_mask[r0:r1, c0:c1]
            valid_px = int(np.count_nonzero(valid))
            zone: Dict[str, Any] = {
                "zone_id": zone_id,
                "row": row,
                "col": col,
                "x0_m": round(x0, 3),
                "y0_m": round(y0, 3),
                "x1_m": round(x1, 3),
                "y1_m": round(y1, 3),
                "x_m": round((x0 + x1) / 2.0, 3),
                "y_m": round((y0 + y1) / 2.0, 3),
                "valid_px": valid_px,
                "no_data": valid_px < min_valid,
                "green_pct": None,
                "dry_pct": None,
                "soil_pct": None,
                "shadow_pct": None,
                "yellow_pct": None,
                "brown_pct": None,
                "exg_mean": None,
                "vari_mean": None,
                "cell_count": 0,
                "poor_cell_count": 0,
            }
            if valid_px >= min_valid:
                stats = _window_stats(labels[r0:r1, c0:c1], exg[r0:r1, c0:c1], vari[r0:r1, c0:c1], valid)
                zone.update({
                    "green_pct": stats["green_pct"],
                    "dry_pct": stats["dry_pct"],
                    "soil_pct": stats["soil_pct"],
                    "shadow_pct": stats["shadow_pct"],
                    "yellow_pct": stats["yellow_dry_pct"],
                    "brown_pct": stats["brown_pct"],
                    "exg_mean": stats["exg_mean"],
                    "vari_mean": stats["vari_mean"],
                })
            zone_list.append(zone)

    # attach cell counts by cell centre (grid is aligned to the crop extent)
    for cell in cells["cells"]:
        cx, cy = cell["cx_m"], cell["cy_m"]
        col = min(cols - 1, max(0, int((cx - xmin) / zw)))
        row = min(rows - 1, max(0, int((ymax - cy) / zh)))
        z = zone_list[row * cols + col]
        z["cell_count"] += 1
        if cell.get("poor"):
            z["poor_cell_count"] += 1

    data_zones = [z for z in zone_list if not z["no_data"]]
    worst = None
    if data_zones:
        worst = min(data_zones, key=lambda z: z["green_pct"])["zone_id"]
    return {
        "rows": rows,
        "cols": cols,
        "extent_m": [round(xmin, 3), round(ymin, 3), round(xmax, 3), round(ymax, 3)],
        "label_rule": "columns A-F left to right (west to east), rows 1-6 top to bottom (north to south) in the local frame",
        "data_zone_count": len(data_zones),
        "worst_zone": worst,
        "list": zone_list,
    }


def zone_for_point(zones: Dict[str, Any], x: float, y: float) -> Optional[str]:
    zs = zones["list"]
    if not zs:
        return None
    xmin, ymin, xmax, ymax = zones["extent_m"]
    cols, rows = zones["cols"], zones["rows"]
    col = min(cols - 1, max(0, int((x - xmin) / ((xmax - xmin) / cols))))
    row = min(rows - 1, max(0, int((ymax - y) / ((ymax - ymin) / rows))))
    return zs[row * cols + col]["zone_id"]


def zone_by_id(zones: Dict[str, Any], zone_id: str) -> Optional[Dict[str, Any]]:
    for z in zones["list"]:
        if z["zone_id"] == zone_id:
            return z
    return None
