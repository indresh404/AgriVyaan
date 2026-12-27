"""Merge poor cells into ranked weak areas.

A poor cell has green cover below median - k*MAD and below the absolute floor.
Poor cells are merged with 8-connectivity, clipped to the crop polygon, small
components are dropped, and each remaining area gets geometry, statistics,
confidence and a position error estimate from the georeference.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from shapely.geometry import Polygon, box, mapping
from shapely.ops import unary_union

from .cells import zone_for_point
from .georef import GeoRef
from .util import clamp, rnd


def _geojson_polygon(poly: Polygon, frame) -> Dict[str, Any]:
    outer = list(poly.exterior.coords)
    lonlat = frame.points_to_lonlat(outer)
    # ensure the ring is closed after rounding
    if lonlat[0] != lonlat[-1]:
        lonlat.append(lonlat[0])
    return {"type": "Polygon", "coordinates": [lonlat]}


def merge_areas(
    cfg,
    geom: Dict[str, Any],
    cells_info: Dict[str, Any],
    zones: Dict[str, Any],
    frame,
    georef: GeoRef,
    quality: Dict[str, Any],
    polygon_frame: np.ndarray,
) -> Dict[str, Any]:
    acfg = cfg.section("areas")
    min_area = float(acfg.get("min_area_m2", 4.0))
    connectivity = int(acfg.get("connectivity", 8))
    area_w = float(acfg.get("priority_area_weight", 0.5))
    sev_w = float(acfg.get("priority_severity_weight", 0.5))

    rows, cols = int(cells_info["rows"]), int(cells_info["cols"])
    size = float(cells_info["size_m"])
    ox, oy = cells_info["origin_m"]
    grid = np.zeros((rows, cols), dtype=np.uint8)
    by_rc: Dict[tuple, Dict[str, Any]] = {}
    for cell in cells_info["cells"]:
        by_rc[(cell["row"], cell["col"])] = cell
        if cell.get("poor"):
            grid[cell["row"], cell["col"]] = 1

    if grid.sum() == 0:
        return {"areas": [], "dropped_small_components": 0, "method_note": "no poor cells"}

    num, cc, _stats, _cent = cv2.connectedComponentsWithStats(grid, connectivity=connectivity)
    crop_poly = Polygon(polygon_frame)
    px_total_per_cell = (size * float(geom["px_per_m"])) ** 2
    median_green = cells_info.get("median_green_pct")
    position_error_m = float(georef.info.get("position_error_m", 0.0))

    comps: List[Dict[str, Any]] = []
    dropped = 0
    dropped_below_error = 0
    effective_min_area = max(min_area, round(position_error_m ** 2, 2)) if position_error_m > 0 else min_area
    for k in range(1, num):
        members = [cell for (r, c), cell in by_rc.items() if cc[r, c] == k]
        if not members:
            continue
        rects = [box(cell["x0_m"], cell["y0_m"], cell["x1_m"], cell["y1_m"]) for cell in members]
        union = unary_union(rects).intersection(crop_poly)
        if union.is_empty:
            dropped += 1
            continue
        if union.geom_type == "MultiPolygon":
            union = max(union.geoms, key=lambda g: g.area)
        if union.geom_type != "Polygon":
            dropped += 1
            continue
        area_m2 = float(union.area)
        if area_m2 < effective_min_area:
            dropped += 1
            if area_m2 >= min_area:
                dropped_below_error += 1
            continue

        weights = np.array([max(1, int(c["valid_px"])) for c in members], dtype=np.float64)
        weights = weights / weights.sum()

        def wmean(key: str) -> float:
            vals = np.array([float(c.get(key) or 0.0) for c in members], dtype=np.float64)
            return float(np.sum(vals * weights))

        green = wmean("green_pct")
        valid_frac = float(np.mean([
            float(c["valid_px"]) / max(1.0, px_total_per_cell * max(0.05, float(c.get("coverage", 1.0))))
            for c in members
        ]))
        if quality.get("passed") and valid_frac >= 0.6:
            confidence = "good"
        elif valid_frac >= 0.35:
            confidence = "some"
        else:
            confidence = "low"
        centroid = union.centroid
        cx, cy = float(centroid.x), float(centroid.y)
        severity = 0.0
        if median_green and median_green > 0:
            severity = clamp((float(median_green) - green) / float(median_green))
        lonlat_ring = frame.points_to_lonlat(list(union.exterior.coords))
        if lonlat_ring[0] != lonlat_ring[-1]:
            lonlat_ring.append(lonlat_ring[0])
        comps.append({
            "zone_id": zone_for_point(zones, cx, cy),
            "polygon_frame_m": [[round(float(x), 3), round(float(y), 3)] for x, y in union.exterior.coords],
            "polygon_lonlat": lonlat_ring,
            "geojson": {"type": "Polygon", "coordinates": [lonlat_ring]},
            "centroid_frame_m": [round(cx, 3), round(cy, 3)],
            "centroid_lonlat": [round(v, 7) for v in frame.to_lonlat(cx, cy)],
            "x_m": round(cx, 3),
            "y_m": round(cy, 3),
            "area_m2": rnd(area_m2, 2),
            "cell_count": len(members),
            "mean_green_pct": rnd(green, 2),
            "mean_dry_pct": rnd(wmean("dry_pct"), 2),
            "mean_soil_pct": rnd(wmean("soil_pct"), 2),
            "mean_shadow_pct": rnd(wmean("shadow_pct"), 2),
            "mean_yellow_pct": rnd(wmean("yellow_pct"), 2),
            "mean_brown_pct": rnd(wmean("brown_pct"), 2),
            "mean_exg": rnd(wmean("exg_mean"), 2),
            "mean_vari": rnd(wmean("vari_mean"), 4),
            "valid_px": int(sum(int(c["valid_px"]) for c in members)),
            "valid_fraction": rnd(valid_frac, 3),
            "confidence": confidence,
            "confidence_rule": "good: quality gate passed and valid pixel fraction >= 0.60; some: >= 0.35; low: below",
            "severity": rnd(severity, 4),
            "position_error_m": rnd(position_error_m, 2),
        })

    if not comps:
        return {"areas": [], "dropped_small_components": dropped, "method_note": "all poor components were dropped (too small)"}

    max_area = max(c["area_m2"] for c in comps) or 1.0
    for c in comps:
        c["priority_score"] = rnd(area_w * (c["area_m2"] / max_area) + sev_w * c["severity"], 4)
    comps.sort(key=lambda c: (c["priority_score"], c["area_m2"]), reverse=True)
    for idx, c in enumerate(comps, start=1):
        c["rank"] = idx
        c["area_id"] = f"P{idx}"
        c["label"] = "possible weak area"
    return {
        "areas": comps,
        "dropped_small_components": dropped,
        "method_note": "poor cells merged with 8-connectivity, clipped to the crop polygon, clipped parts smaller than min_area_m2 dropped",
        "priority_rule": "priority = area_weight * (area / largest area) + severity_weight * (median green - area green) / median green",
    }
