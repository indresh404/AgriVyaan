"""Inspection spot selection, false-alarm exclusions, walk order, and clean map overlay.

Highlights ONLY the top inspection spots (capped at `inspect.max_spots`, default 5),
leaving the rest of the crop plain. Excludes likely false alarms (boundary buffer,
shadow zones, straight tractor lines, very small areas) and records what was excluded.
Computes a nearest-neighbour walk route from corner A (0, 0).
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from shapely.geometry import Point, Polygon

from . import georef as geo
from .util import clamp, rnd


def _aspect_ratio(poly_coords: List[List[float]]) -> float:
    if len(poly_coords) < 3:
        return 1.0
    pts = np.asarray(poly_coords, dtype=np.float32)
    rect = cv2.minAreaRect(pts)
    w, h = rect[1]
    if min(w, h) <= 1e-6:
        return 1.0
    return float(max(w, h) / min(w, h))


def _what_looks_different(area: Dict[str, Any]) -> str:
    parts: List[str] = []
    if float(area.get("mean_green_pct") or 0.0) < 25.0:
        parts.append("less green")
    if float(area.get("mean_soil_pct") or 0.0) >= 25.0:
        parts.append("more bare soil")
    if float(area.get("mean_dry_pct") or 0.0) >= 15.0:
        parts.append("more dry or yellow")
    return ", ".join(parts) if parts else "slightly less green than nearby crop"


def _sure_label(area: Dict[str, Any]) -> Tuple[str, str]:
    conf = str(area.get("confidence") or "low")
    sev = float(area.get("severity") or 0.0)
    if conf == "good" and sev >= 0.45:
        return "clear difference", "clear difference: quality gate passed, valid pixels >= 60%, severity >= 0.45"
    if conf in ("good", "some"):
        return "some", "some: valid pixels >= 35% of cell"
    return "weak", "weak: low valid pixel fraction or quality warning"


def filter_and_rank_spots(
    cfg,
    areas: List[Dict[str, Any]],
    *,
    polygon_frame: np.ndarray,
    fusion: Optional[Dict[str, Any]] = None,
    dryness_fusion: Optional[Dict[str, Any]] = None,
    soil_card: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Exclude false alarms, rank by combined priority, and cap at `inspect.max_spots`."""
    icfg = cfg.section("inspect")
    max_spots = int(icfg.get("max_spots", 5))
    edge_buf = float(icfg.get("edge_buffer_m", 1.0))
    min_area = float(icfg.get("min_area_m2", 4.0))
    max_shadow = float(icfg.get("max_shadow_pct", 65.0))
    max_aspect = float(icfg.get("linearity_aspect_max", 8.0))

    crop_poly = Polygon(polygon_frame)
    fusion_by_zone = {z["zone_id"]: z for z in ((fusion or {}).get("zones") or [])}
    water_by_zone = {z["zone_id"]: z for z in ((dryness_fusion or {}).get("zones") or [])}
    dry_stress_by_zone = (dryness_fusion or {}).get("dryness_stress_by_zone") or {}

    low_n = False
    if isinstance(soil_card, dict) and isinstance(soil_card.get("values"), dict):
        n_entry = soil_card["values"].get("N")
        if isinstance(n_entry, dict) and str(n_entry.get("rating", "")).lower() == "low":
            low_n = True

    kept: List[Dict[str, Any]] = []
    excluded: List[Dict[str, Any]] = []

    for a in areas or []:
        aid = a.get("area_id", "?")
        reasons: List[str] = []
        if float(a.get("area_m2") or 0.0) < min_area:
            reasons.append(f"smaller than {min_area} m2")
        if float(a.get("mean_shadow_pct") or 0.0) > max_shadow:
            reasons.append(f"shadow over {max_shadow}%")
        if crop_poly.is_valid and not crop_poly.is_empty:
            pt = Point(float(a.get("x_m") or 0.0), float(a.get("y_m") or 0.0))
            if crop_poly.boundary.distance(pt) < edge_buf:
                reasons.append(f"within {edge_buf} m boundary buffer")
        if _aspect_ratio(a.get("polygon_frame_m") or []) > max_aspect:
            reasons.append("straight tractor-line shape")

        if reasons:
            excluded.append({"area_id": aid, "zone_id": a.get("zone_id"), "reasons": reasons})
            continue

        zid = a.get("zone_id")
        fz = fusion_by_zone.get(zid) or {}
        wz = water_by_zone.get(zid) or {}
        dry_s = float(dry_stress_by_zone.get(zid, 0.0))
        base_prio = float(fz.get("priority") or a.get("priority_score") or 0.0)
        soil_prior = 0.08 if (low_n and float(a.get("mean_dry_pct") or 0.0) >= 12.0) else 0.0
        edge_pen = 0.08 if str(a.get("confidence")) == "low" else 0.0
        combined = clamp(base_prio + 0.15 * dry_s + soil_prior - edge_pen, 0.0, 1.0)

        sure_lbl, sure_rule = _sure_label(a)
        causes = []
        if dry_s >= 0.5:
            causes.append("Possible dry surface soil (uncalibrated).")
        if float(a.get("mean_dry_pct") or 0.0) >= 15.0:
            causes.append("Possible stress or dry leaves (not a diagnosis).")
        if low_n:
            causes.append("Entered soil card shows low nitrogen baseline.")
        if not causes:
            causes.append("Less green cover here; cause unknown until checked.")

        if wz.get("action") == "Check on site" and wz.get("image_state") == "possible standing water or shadow":
            action = "Look closely at drainage and dark soil here."
        elif low_n and float(a.get("mean_dry_pct") or 0.0) >= 12.0:
            action = "Look closely; ask KVK or operator about a leaf or soil test."
        else:
            action = "Look closely at leaves and soil here."

        kept.append({
            "area_id": aid,
            "zone_id": zid,
            "x_m": a.get("x_m"),
            "y_m": a.get("y_m"),
            "centroid_frame_m": a.get("centroid_frame_m"),
            "centroid_lonlat": a.get("centroid_lonlat"),
            "position_error_m": a.get("position_error_m"),
            "area_m2": a.get("area_m2"),
            "polygon_frame_m": a.get("polygon_frame_m"),
            "priority": rnd(combined, 4),
            "what_looks_different": _what_looks_different(a),
            "sure": sure_lbl,
            "sure_rule": sure_rule,
            "what_to_look_at": "Check the leaves and soil here.",
            "possible_causes": causes,
            "suggested_action": action,
            "water_card": {
                "action": wz.get("action") or (dryness_fusion or {}).get("action", "Not enough information"),
                "card_label": wz.get("card_label") or (dryness_fusion or {}).get("card_label", "Not enough information"),
                "reason": wz.get("reason") or (dryness_fusion or {}).get("reason", ""),
            },
        })

    kept.sort(key=lambda s: (s["priority"], float(s.get("area_m2") or 0.0)), reverse=True)
    capped = kept[:max(0, max_spots)]
    for idx, s in enumerate(capped, start=1):
        s["spot_number"] = idx

    start_xy = (float(polygon_frame[0][0]), float(polygon_frame[0][1])) if len(polygon_frame) else (0.0, 0.0)
    walk = compute_walk_order(capped, start_xy=start_xy)
    return {
        "max_spots": max_spots,
        "spots": capped,
        "excluded": excluded,
        "excluded_count": len(excluded),
        "walk_order": walk,
        "limits_note": "One photo shows one moment. Positions are approximate.",
    }


def compute_walk_order(spots: List[Dict[str, Any]], *, start_xy: Tuple[float, float] = (0.0, 0.0)) -> Dict[str, Any]:
    """Nearest-neighbour walk order from corner A (`start_xy`)."""
    remaining = list(spots)
    cur = (float(start_xy[0]), float(start_xy[1]))
    route: List[Dict[str, Any]] = []
    total_m = 0.0
    while remaining:
        nxt = min(remaining, key=lambda s: math.hypot(float(s["x_m"]) - cur[0], float(s["y_m"]) - cur[1]))
        dist = math.hypot(float(nxt["x_m"]) - cur[0], float(nxt["y_m"]) - cur[1])
        total_m += dist
        route.append({
            "spot_number": nxt["spot_number"],
            "area_id": nxt["area_id"],
            "zone_id": nxt["zone_id"],
            "x_m": nxt["x_m"],
            "y_m": nxt["y_m"],
            "step_m": rnd(dist, 1),
        })
        cur = (float(nxt["x_m"]), float(nxt["y_m"]))
        remaining.remove(nxt)
    return {
        "start_xy_m": [rnd(start_xy[0], 2), rnd(start_xy[1], 2)],
        "steps": route,
        "total_distance_m": rnd(total_m, 1),
    }


def _draw_dashed_line(img: np.ndarray, p0: Tuple[int, int], p1: Tuple[int, int], colour: Tuple[int, int, int], thickness: int = 2, dash: int = 12) -> None:
    dist = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
    if dist < 1:
        return
    steps = max(1, int(dist / dash))
    for i in range(0, steps, 2):
        t0 = i / steps
        t1 = min(1.0, (i + 1) / steps)
        a = (int(round(p0[0] + (p1[0] - p0[0]) * t0)), int(round(p0[1] + (p1[1] - p0[1]) * t0)))
        b = (int(round(p0[0] + (p1[0] - p0[0]) * t1)), int(round(p0[1] + (p1[1] - p0[1]) * t1)))
        cv2.line(img, a, b, colour, thickness, cv2.LINE_AA)


def render_inspection_map(
    image_bgr: np.ndarray,
    georef: geo.GeoRef,
    frame_polygon: np.ndarray,
    inspection: Dict[str, Any],
) -> np.ndarray:
    """Render clean crop image highlighting ONLY the inspection spots and dashed walk route."""
    out = image_bgr.copy()
    poly_px = np.round(georef.frame_to_img(np.asarray(frame_polygon, dtype=np.float64))).astype(np.int32)
    cv2.polylines(out, [poly_px.reshape(-1, 1, 2)], True, (240, 240, 240), 2, cv2.LINE_AA)

    spots = inspection.get("spots") or []
    walk = inspection.get("walk_order") or {}
    start_xy = walk.get("start_xy_m") or [0.0, 0.0]

    # Dashed walk route
    prev_px = np.round(georef.frame_to_img(np.asarray([start_xy], dtype=np.float64))).astype(np.int32)[0]
    cv2.circle(out, (int(prev_px[0]), int(prev_px[1])), 6, (255, 220, 80), -1, cv2.LINE_AA)
    for st in walk.get("steps") or []:
        cur_px = np.round(georef.frame_to_img(np.asarray([[st["x_m"], st["y_m"]]], dtype=np.float64))).astype(np.int32)[0]
        _draw_dashed_line(out, (int(prev_px[0]), int(prev_px[1])), (int(cur_px[0]), int(cur_px[1])), (255, 220, 80), 2, 12)
        prev_px = cur_px

    # Numbered inspection spots only
    for s in spots:
        pts = np.asarray(s.get("polygon_frame_m") or [], dtype=np.float64)
        if len(pts) >= 3:
            px = np.round(georef.frame_to_img(pts)).astype(np.int32)
            cv2.polylines(out, [px.reshape(-1, 1, 2)], True, (30, 50, 235), 3, cv2.LINE_AA)
        c_px = np.round(georef.frame_to_img(np.asarray([[s["x_m"], s["y_m"]]], dtype=np.float64))).astype(np.int32)[0]
        cx, cy = int(c_px[0]), int(c_px[1])
        cv2.circle(out, (cx, cy), 14, (30, 50, 235), -1, cv2.LINE_AA)
        cv2.circle(out, (cx, cy), 14, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(out, str(s["spot_number"]), (cx - 5, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
    return out


def render_full_detection_map(
    ortho_bgr: np.ndarray,
    geom: Dict[str, Any],
    *,
    plant_mask: Optional[np.ndarray] = None,
    polygon_mask: Optional[np.ndarray] = None,
    dryness: Optional[Dict[str, Any]] = None,
    areas: Optional[List[Dict[str, Any]]] = None,
    inspection: Optional[Dict[str, Any]] = None,
    stage2: Optional[Dict[str, Any]] = None,
) -> np.ndarray:
    """Render unified ortho map marking healthy, less growth, possible disease, dry/wet soil, water/shadow, and walk route."""
    out = ortho_bgr.copy()
    h, w = out.shape[:2]

    # 1. Dim outside crop polygon
    if polygon_mask is not None and polygon_mask.shape[:2] == (h, w):
        dim = (out.astype(np.float32) * 0.45).astype(np.uint8)
        out = np.where(polygon_mask[:, :, None], out, dim)

    # 2. Healthy vegetation subtle green highlight
    if plant_mask is not None and plant_mask.shape[:2] == (h, w):
        pm = plant_mask & (polygon_mask if polygon_mask is not None else True)
        green_tint = out.copy()
        green_tint[pm] = (0.72 * out[pm] + 0.28 * np.array([50, 185, 65], dtype=np.float32)).astype(np.uint8)
        out = green_tint

    # 3. Surface dryness states (dry soil, wet soil, standing water/shadow) masked strictly to bare soil
    soil_px_mask = (polygon_mask if polygon_mask is not None else np.ones((h, w), dtype=bool))
    if plant_mask is not None and plant_mask.shape[:2] == (h, w):
        soil_px_mask = soil_px_mask & (~plant_mask)
    for c in (dryness or {}).get("cells") or []:
        st = c.get("state")
        if st not in ("likely dry", "likely wet", "possible standing water or shadow"):
            continue
        c0, r0, c1, r1 = c.get("bounds_px") or [0, 0, 0, 0]
        c0, c1 = max(0, min(w, int(c0))), max(0, min(w, int(c1)))
        r0, r1 = max(0, min(h, int(r0))), max(0, min(h, int(r1)))
        if c1 <= c0 or r1 <= r0:
            continue
        sm = soil_px_mask[r0:r1, c0:c1]
        if not np.any(sm):
            continue
        col = (40, 145, 240) if st == "likely dry" else ((220, 140, 40) if st == "likely wet" else (185, 70, 165))
        reg = out[r0:r1, c0:c1]
        ov = reg.copy()
        ov[:] = col
        blended = (0.42 * ov + 0.58 * reg).astype(np.uint8)
        reg[sm] = blended[sm]
        pat = np.zeros(reg.shape[:2], dtype=np.uint8)
        rh, rw = pat.shape
        if st == "likely dry":
            for d in range(-rh, rw, 10):
                cv2.line(pat, (d, 0), (d + rh, rh), 255, 1, cv2.LINE_AA)
        elif st == "likely wet":
            for y in range(4, rh, 8):
                cv2.line(pat, (0, y), (rw, y), 255, 1, cv2.LINE_AA)
        else:
            cv2.rectangle(pat, (1, 1), (max(1, rw - 2), max(1, rh - 2)), 255, 2)
        pat[~sm] = 0
        reg[pat > 0] = col

    def _m_to_px(xm: float, ym: float) -> Tuple[int, int]:
        s = float(geom["px_per_m"])
        xmin, _ymin, _xmax, ymax = geom["extent_m"]
        return int(round((xm - xmin) * s)), int(round((ymax - ym) * s))

    # 4. Weak areas (less growth = amber, high dry/brown = red possible pattern)
    for a in areas or []:
        pts = a.get("polygon_frame_m") or []
        if len(pts) < 3:
            continue
        px = np.array([_m_to_px(p[0], p[1]) for p in pts], dtype=np.int32)
        is_pattern = float(a.get("mean_brown_pct") or 0.0) >= 2.0 or float(a.get("mean_dry_pct") or 0.0) >= 15.0
        col = (35, 40, 235) if is_pattern else (30, 190, 245)
        cv2.polylines(out, [px.reshape(-1, 1, 2)], True, col, 2, cv2.LINE_AA)

    # 5. Walk route & numbered inspection spots
    walk = (inspection or {}).get("walk_order") or {}
    start_xy = walk.get("start_xy_m") or [0.0, 0.0]
    prev_px = _m_to_px(float(start_xy[0]), float(start_xy[1]))
    cv2.circle(out, prev_px, 6, (80, 240, 255), -1, cv2.LINE_AA)
    for st in walk.get("steps") or []:
        cur_px = _m_to_px(float(st["x_m"]), float(st["y_m"]))
        _draw_dashed_line(out, prev_px, cur_px, (80, 240, 255), 2, 12)
        prev_px = cur_px
    for s in (inspection or {}).get("spots") or []:
        cx, cy = _m_to_px(float(s["x_m"]), float(s["y_m"]))
        cv2.circle(out, (cx, cy), 12, (25, 45, 230), -1, cv2.LINE_AA)
        cv2.circle(out, (cx, cy), 12, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(out, str(s["spot_number"]), (cx - 4, cy + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.48, (255, 255, 255), 2, cv2.LINE_AA)

    # 6. Legend bar at bottom
    bar_h = 34
    canvas = np.zeros((h + bar_h, w, 3), dtype=np.uint8)
    canvas[:h, :] = out
    canvas[h:, :] = (28, 34, 30)
    items = [
        ((50, 185, 65), "Healthy"),
        ((30, 190, 245), "Less growth"),
        ((35, 40, 235), "Possible pattern"),
        ((40, 145, 240), "Dry soil"),
        ((220, 140, 40), "Wet soil"),
        ((185, 70, 165), "Water/shadow"),
        ((80, 240, 255), "Walk route"),
    ]
    x_cur = 10
    for col, label in items:
        if x_cur + 115 > w:
            break
        cv2.rectangle(canvas, (x_cur, h + 9), (x_cur + 14, h + 23), col, -1)
        cv2.putText(canvas, label, (x_cur + 19, h + 21), cv2.FONT_HERSHEY_SIMPLEX, 0.40, (240, 240, 240), 1, cv2.LINE_AA)
        x_cur += 19 + len(label) * 8 + 12
    return canvas
