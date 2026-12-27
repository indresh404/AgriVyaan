"""Walk-through map data: ground image, targets, and guide.json.

Builds a plain ground view from the real survey photo (warped with the saved
homography, clipped to the crop polygon) and a list of walk targets derived
only from engine outputs. No findings are invented here.
"""
from __future__ import annotations

import base64
import io
import math
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import cv2
import numpy as np

from .util import ensure_dir, read_json, rnd, write_json

STARTING_VALUE_LABEL = "STARTING VALUE"


# ---------------------------------------------------------------------------
# geometry helpers (pure, tested)
# ---------------------------------------------------------------------------

def distance_m(ax: float, ay: float, bx: float, by: float) -> float:
    return float(math.hypot(float(bx) - float(ax), float(by) - float(ay)))


def bearing_deg(ax: float, ay: float, bx: float, by: float) -> float:
    """Bearing in degrees from a to b in local frame (0=north/+y, 90=east/+x)."""
    ang = math.degrees(math.atan2(float(bx) - float(ax), float(by) - float(ay)))
    return (ang + 360.0) % 360.0


def bearing_to_screen_deg(bearing: float) -> float:
    """Convert local-frame bearing (0=+y up/north, 90=+x east) to screen angle
    in degrees where 0 points to screen-right and 90 points screen-down."""
    return (90.0 - float(bearing)) % 360.0


def direction_text(bearing: float) -> str:
    dirs = [
        (0, "north"), (45, "north-east"), (90, "east"), (135, "south-east"),
        (180, "south"), (225, "south-west"), (270, "west"), (315, "north-west"), (360, "north"),
    ]
    b = float(bearing) % 360.0
    best = min(dirs, key=lambda d: min(abs(b - d[0]), 360.0 - abs(b - d[0])))
    return f"Go {best[1]}"


def point_in_polygon(x: float, y: float, polygon: Sequence[Sequence[float]]) -> bool:
    inside = False
    n = len(polygon)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = float(polygon[i][0]), float(polygon[i][1])
        xj, yj = float(polygon[j][0]), float(polygon[j][1])
        intersects = ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi)
        if intersects:
            inside = not inside
        j = i
    return inside


def nearest_target(x: float, y: float, targets: Sequence[Dict[str, Any]], *, exclude_done: Optional[set] = None) -> Optional[Dict[str, Any]]:
    exclude_done = exclude_done or set()
    best = None
    best_d = None
    for t in targets:
        if t.get("id") in exclude_done:
            continue
        d = distance_m(x, y, float(t["x"]), float(t["y"]))
        if best_d is None or d < best_d:
            best_d = d
            best = dict(t)
            best["distance_m"] = round(d, 2)
            best["bearing_deg"] = round(bearing_deg(x, y, float(t["x"]), float(t["y"])), 1)
    return best


def is_arrived(x: float, y: float, target: Dict[str, Any], arrival_radius_m: float) -> bool:
    radius = max(float(arrival_radius_m), float(target.get("radius_m") or 0.0))
    d = distance_m(x, y, float(target["x"]), float(target["y"]))
    if d <= radius:
        return True
    poly = target.get("polygon_frame_m")
    if isinstance(poly, list) and len(poly) >= 3:
        return point_in_polygon(x, y, poly)
    return False


def local_to_screen(x_m: float, y_m: float, meta: Dict[str, Any]) -> Tuple[float, float]:
    """Local frame metres to ground image pixel coords."""
    ox = float(meta["origin_x_m"])
    oy = float(meta["origin_y_m"])  # top of image in frame y (max y)
    ppm = float(meta["px_per_m"])
    sx = (float(x_m) - ox) * ppm
    sy = (oy - float(y_m)) * ppm
    return sx, sy


def screen_to_local(sx: float, sy: float, meta: Dict[str, Any]) -> Tuple[float, float]:
    ox = float(meta["origin_x_m"])
    oy = float(meta["origin_y_m"])
    ppm = float(meta["px_per_m"])
    x_m = ox + float(sx) / ppm
    y_m = oy - float(sy) / ppm
    return x_m, y_m


def screen_space_arrow_deg(cursor_sx: float, cursor_sy: float, target_sx: float, target_sy: float) -> float:
    """Arrow angle in screen CSS degrees (0=right, 90=down)."""
    return (math.degrees(math.atan2(target_sy - cursor_sy, target_sx - cursor_sx)) + 360.0) % 360.0

# ---------------------------------------------------------------------------
# ground image
# ---------------------------------------------------------------------------

def _poly_to_mask(shape: Tuple[int, int], polygon_xy: Sequence[Sequence[float]], meta: Dict[str, Any]) -> np.ndarray:
    h, w = shape
    pts = []
    for p in polygon_xy:
        sx, sy = local_to_screen(float(p[0]), float(p[1]), meta)
        pts.append([int(round(sx)), int(round(sy))])
    mask = np.zeros((h, w), dtype=np.uint8)
    if len(pts) >= 3:
        cv2.fillPoly(mask, [np.array(pts, dtype=np.int32)], 255)
    return mask


def build_ground_image(cfg, run_dir: Path, stage1: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Warp the real full-crop photo to local frame and clip to polygon.

    Returns ground metadata dict, or None when inputs are missing.
    """
    georef = stage1.get("georef") or {}
    frame = georef.get("frame") or {}
    poly = frame.get("polygon_frame_m") or []
    H_list = georef.get("H_img_to_frame")
    images = stage1.get("images") or {}
    # Use the already-warped ortho image when available (it is the real photo in local frame).
    ortho_rel = images.get("ortho") or images.get("crop_mask")
    if not poly or len(poly) < 3:
        return None
    ortho_path = run_dir / ortho_rel if ortho_rel else None
    img = None
    if ortho_path and ortho_path.is_file():
        img = cv2.imread(str(ortho_path), cv2.IMREAD_COLOR)
    if img is None:
        # fallback: try to warp source image using saved matrix and ortho metadata
        full_name = (stage1.get("crop") or {}).get("source") or "full_crop.jpeg"
        # we can't reliably find source here; give up gracefully
        return None

    # The ortho image is already in local frame coordinates for the ortho extent.
    # Build meta from ortho info.
    ortho = stage1.get("ortho") or {}
    extent = ortho.get("extent_m")
    px_per_m = float(ortho.get("px_per_m") or cfg.get("georef.ortho_px_per_m", 20.0))
    if extent and len(extent) == 4:
        xmin, ymin, xmax, ymax = [float(v) for v in extent]
    else:
        xs = [float(p[0]) for p in poly]
        ys = [float(p[1]) for p in poly]
        pad = float(cfg.get("guide.ground_padding_m", 6.0))
        xmin, xmax = min(xs) - pad, max(xs) + pad
        ymin, ymax = min(ys) - pad, max(ys) + pad
    h, w = img.shape[:2]
    # origin_x_m/origin_y_m describe the top-left pixel in local frame coords.
    origin_x_m = xmin
    origin_y_m = ymax
    meta = {
        "width_px": int(w),
        "height_px": int(h),
        "px_per_m": px_per_m,
        "origin_x_m": rnd(origin_x_m, 4),
        "origin_y_m": rnd(origin_y_m, 4),
        "extent_m": [rnd(xmin, 4), rnd(ymin, 4), rnd(xmax, 4), rnd(ymax, 4)],
        "polygon_frame_m": [[rnd(float(p[0]), 4), rnd(float(p[1]), 4)] for p in poly],
        "georef_mode": georef.get("mode", "unknown"),
        "position_error_m": georef.get("position_error_m"),
        "is_approximate": bool(georef.get("approximate") or georef.get("approx") or georef.get("mode") == "approximate_rectangle"),
        "image": "ground.png",
    }

    # Clip to polygon with transparency outside; keep a neutral ground outside crop.
    mask = _poly_to_mask((h, w), poly, meta)
    pad_m = float(cfg.get("guide.ground_padding_m", 6.0))
    # make a neutral background (flat earthy tone) then composite crop
    bg = np.full_like(img, (232, 236, 228), dtype=np.uint8)  # BGR neutral ground
    # soften edge
    alpha = mask.astype(np.float32) / 255.0
    alpha3 = alpha[:, :, None]
    comp = (img.astype(np.float32) * alpha3 + bg.astype(np.float32) * (1.0 - alpha3)).astype(np.uint8)
    # Add a thin boundary line on the crop edge for clarity (not a highlight/marker).
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(comp, contours, -1, (90, 110, 90), 2, lineType=cv2.LINE_AA)

    out_path = run_dir / "ground.png"
    cv2.imwrite(str(out_path), comp)
    meta_path = run_dir / "ground_meta.json"
    write_json(meta_path, meta)
    meta["image_path"] = "ground.png"
    meta["meta_path"] = "ground_meta.json"
    return meta


def ground_as_data_uri(run_dir: Path, meta: Dict[str, Any]) -> str:
    path = run_dir / str(meta.get("image", "ground.png"))
    if not path.is_file():
        return ""
    data = path.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:image/png;base64,{b64}"

def _frame_to_lonlat(frame_info: Dict[str, Any], x_m: float, y_m: float) -> Tuple[Optional[float], Optional[float]]:
    try:
        from pyproj import CRS, Transformer
        origin = frame_info.get("origin_lonlat") or []
        if len(origin) != 2:
            return None, None
        lon0, lat0 = float(origin[0]), float(origin[1])
        crs = CRS.from_proj4(f"+proj=aeqd +lat_0={lat0} +lon_0={lon0} +datum=WGS84 +units=m +no_defs")
        t = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
        lon, lat = t.transform(float(x_m), float(y_m))
        return rnd(lat, 7), rnd(lon, 7)
    except Exception:
        return None, None


def _area_target_base(area: Dict[str, Any], frame_info: Dict[str, Any], position_error_m: float) -> Dict[str, Any]:
    x = float(area.get("x_m") or area.get("centroid_frame_m", [0, 0])[0])
    y = float(area.get("y_m") or area.get("centroid_frame_m", [0, 0])[1])
    lat = area.get("centroid_lat")
    lon = area.get("centroid_lon")
    if (lat is None or lon is None) and area.get("centroid_lonlat"):
        ll = area.get("centroid_lonlat")
        if isinstance(ll, list) and len(ll) == 2:
            lon, lat = ll[0], ll[1]
    if lat is None or lon is None:
        lat, lon = _frame_to_lonlat(frame_info, x, y)
    poly = area.get("polygon_frame_m") or []
    # equivalent radius from area
    area_m2 = float(area.get("area_m2") or 0.0)
    eq_r = math.sqrt(area_m2 / math.pi) if area_m2 > 0 else 2.0
    return {
        "x": rnd(x, 3),
        "y": rnd(y, 3),
        "lat": lat,
        "lon": lon,
        "radius_m": rnd(max(1.5, eq_r), 2),
        "position_error_m": rnd(position_error_m, 2),
        "area_id": area.get("area_id"),
        "polygon_frame_m": poly,
        "area_m2": rnd(area_m2, 2),
    }


def _has_cause(causes: Dict[str, Any], *ids: str) -> bool:
    wanted = {s.lower() for s in ids}
    for c in causes.get("causes") or []:
        if str(c.get("id", "")).lower() in wanted:
            return True
    return False


def _recent_rain_lowers_priority(weather: Dict[str, Any], cfg) -> Tuple[bool, str]:
    wcfg = cfg.section("guide")
    recent_days = int(wcfg.get("water_recent_rain_days", 3))
    rain_mm = float(wcfg.get("water_recent_rain_mm", 5.0))
    # try indicators
    ind = weather.get("indicators") or {}
    rain_7d = ind.get("rain_7d_mm")
    rain_3d = ind.get("forecast_rain_3d_mm")  # forecast, not recent; be careful
    # use recent precip from charts if present
    recent = None
    charts = weather.get("charts") or {}
    precip = charts.get("precipitation_mm") or []
    if precip:
        # last N days worth of hourly values (24 per day)
        tail = precip[-recent_days * 24:]
        vals = [float(v) for v in tail if v is not None]
        if vals:
            recent = sum(vals)
    if recent is None and rain_7d is not None:
        # conservative: if 7d rain is high, mention it
        recent = float(rain_7d)
    if recent is not None and recent >= rain_mm:
        return True, f"Recent rain about {recent:.1f} mm; check soil before watering."
    return False, ""


def _pick_healthy_clusters(stage1: Dict[str, Any], cfg, frame_info: Dict[str, Any], position_error_m: float) -> List[Dict[str, Any]]:
    gcfg = cfg.section("guide")
    min_area = float(gcfg.get("min_healthy_cluster_m2", 8.0))
    buf = float(gcfg.get("healthy_boundary_buffer_m", 2.0))
    max_n = int(gcfg.get("max_targets_per_category", 2))
    cells_info = stage1.get("cells") or {}
    cells = cells_info.get("cells") or []
    poly = ((stage1.get("georef") or {}).get("frame") or {}).get("polygon_frame_m") or []
    if not cells or not poly:
        return []
    xs = [float(p[0]) for p in poly]
    ys = [float(p[1]) for p in poly]
    minx, maxx, miny, maxy = min(xs), max(xs), min(ys), max(ys)
    # candidate healthy cells: not poor, not no_data, high green
    good = []
    for c in cells:
        if c.get("no_data") or c.get("poor"):
            continue
        g = c.get("green_pct")
        if g is None or float(g) < 50.0:
            continue
        cx, cy = float(c["cx_m"]), float(c["cy_m"])
        # away from boundary bbox buffer and inside polygon
        if cx < minx + buf or cx > maxx - buf or cy < miny + buf or cy > maxy - buf:
            continue
        if not point_in_polygon(cx, cy, poly):
            continue
        good.append(c)
    if not good:
        return []
    # sort by green desc then low dry
    good.sort(key=lambda c: (-(float(c.get("green_pct") or 0)), float(c.get("dry_pct") or 0)))
    # pick up to max_n clusters around top cells, spaced apart
    picked = []
    used = []
    size_m = float(cells_info.get("size_m") or cfg.get("cells.size_m", 2.0))
    for c in good:
        cx, cy = float(c["cx_m"]), float(c["cy_m"])
        if any(distance_m(cx, cy, ux, uy) < size_m * 2.5 for ux, uy in used):
            continue
        # build a small cluster of adjacent good cells around this one
        cluster = [c2 for c2 in good if distance_m(cx, cy, float(c2["cx_m"]), float(c2["cy_m"])) <= size_m * 1.6]
        area_m2 = len(cluster) * size_m * size_m
        if area_m2 < min_area:
            continue
        mean_green = sum(float(x.get("green_pct") or 0) for x in cluster) / len(cluster)
        mean_dry = sum(float(x.get("dry_pct") or 0) for x in cluster) / len(cluster)
        lat, lon = _frame_to_lonlat(frame_info, cx, cy)
        picked.append({
            "id": f"healthy_{len(picked)+1}",
            "category": "healthy",
            "x": rnd(cx, 3), "y": rnd(cy, 3), "lat": lat, "lon": lon,
            "radius_m": rnd(max(float(cfg.get('guide.arrival_radius_m', 3.0)), size_m), 2),
            "position_error_m": rnd(position_error_m, 2),
            "priority": rnd(mean_green / 100.0, 3),
            "area_id": None,
            "why": [f"Green cover about {mean_green:.0f}% in this area.", f"Dry share about {mean_dry:.0f}%."],
            "plain_text": "This place looks healthy.",
            "photo": None,
            "origin": "engine",
            "area_m2": rnd(area_m2, 2),
        })
        used.append((cx, cy))
        if len(picked) >= max_n:
            break
    return picked

def _normalize_category(cat: str) -> str:
    c = str(cat or "").strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {
        "pest": "pest_damaged", "pest_damage": "pest_damaged", "damage": "pest_damaged",
        "water": "water_needed", "water_need": "water_needed", "watering": "water_needed",
        "ok": "healthy", "good": "healthy",
        "weak": "weak_growth", "low_growth": "weak_growth",
    }
    return aliases.get(c, c)


def _load_operator_targets(cfg, frame_info: Dict[str, Any], position_error_m: float) -> Tuple[Optional[List[Dict[str, Any]]], Optional[str]]:
    p = cfg.inputs_dir / str(cfg.get("inputs.guide_targets_json", "guide_targets.json"))
    if not p.is_file():
        return None, None
    data = read_json(p, None)
    if data is None:
        return None, f"guide_targets.json could not be read: {p.name}"
    items = data.get("targets") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return None, "guide_targets.json must contain a list of targets"
    poly = frame_info.get("polygon_frame_m") or []
    out = []
    errors = []
    for i, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            errors.append(f"target {i}: not an object")
            continue
        cat = _normalize_category(item.get("category"))
        if cat not in {"pest_damaged", "water_needed", "healthy", "weak_growth"}:
            errors.append(f"target {i}: unknown category {item.get('category')!r}")
            continue
        # position: x,y or lat,lon
        x = item.get("x_m", item.get("x"))
        y = item.get("y_m", item.get("y"))
        lat = item.get("lat")
        lon = item.get("lon")
        if x is None or y is None:
            # try lat/lon conversion
            if lat is not None and lon is not None:
                try:
                    from pyproj import CRS, Transformer
                    origin = frame_info.get("origin_lonlat") or []
                    lon0, lat0 = float(origin[0]), float(origin[1])
                    crs = CRS.from_proj4(f"+proj=aeqd +lat_0={lat0} +lon_0={lon0} +datum=WGS84 +units=m +no_defs")
                    t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
                    x, y = t.transform(float(lon), float(lat))
                except Exception:
                    errors.append(f"target {i}: could not convert lat/lon to local frame")
                    continue
            else:
                errors.append(f"target {i}: needs x_m/y_m or lat/lon")
                continue
        x, y = float(x), float(y)
        if poly and not point_in_polygon(x, y, poly):
            errors.append(f"target {i}: position ({x:.2f}, {y:.2f}) is outside the crop polygon")
            continue
        if lat is None or lon is None:
            lat, lon = _frame_to_lonlat(frame_info, x, y)
        radius = float(item.get("radius_m") or cfg.get("guide.arrival_radius_m", 3.0))
        note = str(item.get("note") or item.get("plain_text") or "Operator selected this place.")
        out.append({
            "id": str(item.get("id") or f"operator_{cat}_{i}"),
            "category": cat,
            "x": rnd(x, 3), "y": rnd(y, 3), "lat": lat, "lon": lon,
            "radius_m": rnd(max(radius, float(cfg.get('guide.arrival_radius_m', 3.0))), 2),
            "position_error_m": rnd(position_error_m, 2),
            "priority": float(item.get("priority") or 1.0),
            "area_id": item.get("area_id"),
            "why": [note],
            "plain_text": note,
            "photo": item.get("photo"),
            "origin": "entered",
            "polygon_frame_m": [],
        })
    if errors:
        return None, "guide_targets.json rejected: " + "; ".join(errors)
    return out, f"Loaded {len(out)} operator-selected walk-through place(s) from guide_targets.json."


def build_targets(cfg, run_dir: Path, stage1: Dict[str, Any], stage2: Dict[str, Any],
                  causes: Dict[str, Any], weather: Dict[str, Any],
                  dryness_fusion: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    gcfg = cfg.section("guide")
    max_n = int(gcfg.get("max_targets_per_category", 2))
    arrival = float(gcfg.get("arrival_radius_m", 3.0))
    frame_info = ((stage1.get("georef") or {}).get("frame") or {})
    position_error_m = float((stage1.get("summary") or {}).get("position_error_m") or (stage1.get("georef") or {}).get("position_error_m") or 0.0)
    if dryness_fusion is None:
        dryness_fusion = read_json(Path(run_dir) / "dryness_fusion.json", None)
    df_zones = {z["zone_id"]: z for z in ((dryness_fusion or {}).get("zones") or [])}

    # Optional operator file replaces automatic targets.
    operator_targets, operator_note = _load_operator_targets(cfg, frame_info, position_error_m)
    source_mode = "engine"
    notes = []
    if operator_note:
        notes.append(operator_note)
    if operator_targets is not None:
        targets = operator_targets
        source_mode = "entered"
    else:
        targets = []
        areas = stage1.get("areas") or []
        water_cause = _has_cause(causes, "water_stress")
        pest_cause = _has_cause(causes, "pest_or_disease_pressure", "blight_compatible_pattern")
        rain_lower, rain_note = _recent_rain_lowers_priority(weather, cfg)
        if rain_note:
            notes.append(rain_note)

        # pest_damaged from placed stage2 closeups
        for c in (stage2.get("closeups") or []):
            loc = c.get("location") or {}
            if loc.get("status") != "placed":
                continue
            x = ((loc.get("frame_m") or [None, None])[0])
            y = ((loc.get("frame_m") or [None, None])[1])
            if x is None or y is None:
                continue
            lat, lon = _frame_to_lonlat(frame_info, float(x), float(y))
            share = float(c.get("affected_share_pct") or 0.0)
            targets.append({
                "id": f"pest_{c.get('closeup_id','x')}",
                "category": "pest_damaged",
                "x": rnd(float(x), 3), "y": rnd(float(y), 3), "lat": lat, "lon": lon,
                "radius_m": rnd(max(arrival, 2.0), 2),
                "position_error_m": rnd(position_error_m, 2),
                "priority": rnd(0.7 + min(share, 20.0) / 100.0, 3),
                "area_id": c.get("proof_area_id"),
                "why": [str((c.get("evidence") or {}).get("what_we_saw") or "Possible spot pattern in a close-up photo.")],
                "plain_text": "Possible damage here. Look closely.",
                "photo": c.get("image"),
                "origin": "engine",
                "polygon_frame_m": [],
            })

        # area-based targets
        for a in areas:
            base = _area_target_base(a, frame_info, position_error_m)
            dry = float(a.get("mean_dry_pct") or 0.0)
            soil = float(a.get("mean_soil_pct") or 0.0)
            brown = float(a.get("mean_brown_pct") or 0.0)
            yellow = float(a.get("mean_yellow_pct") or 0.0)
            green = float(a.get("mean_green_pct") or 0.0)
            sev = float(a.get("severity") or 0.0)
            # pest / blight-compatible from area evidence
            is_pest = pest_cause and (brown >= 2.0 or yellow >= 5.0 or dry >= 10.0)
            dfz = df_zones.get(a.get("zone_id")) or {}
            if dfz:
                has_dry_evidence = (dfz.get("image_state") == "likely dry") or (float(dfz.get("dryness_stress") or 0.0) >= 0.5)
                weather_ok = dfz.get("weather_condition") not in ("heavy_recent_rain", "forecast_rain_1_2d", "recent_rain_1_2d")
                is_water = has_dry_evidence and weather_ok
            else:
                is_water = (water_cause and (dry >= 8.0 or soil >= 8.0 or green < 20.0)) or (dry >= 15.0 or soil >= 15.0)
            if is_pest:
                t = dict(base)
                t.update({
                    "id": f"pest_{a.get('area_id', 'area')}",
                    "category": "pest_damaged",
                    "priority": rnd(0.6 + sev, 3),
                    "why": [f"Brown/dry share about {dry:.1f}% in this area.", "Dark spots (not identified) are listed as possible, not confirmed."],
                    "plain_text": "Possible damage here. Look closely.",
                    "photo": None,
                    "origin": "engine",
                })
                targets.append(t)
            if is_water:
                priority = 0.55 + sev
                why = [f"Green cover about {green:.1f}% in this area.", f"Dry/soil share about {max(dry, soil):.1f}%."]
                if water_cause:
                    why.append("Water stress is listed as a possible cause.")
                if rain_lower:
                    priority -= 0.2
                    why.append(rain_note)
                t = dict(base)
                t.update({
                    "id": f"water_{a.get('area_id', 'area')}",
                    "category": "water_needed",
                    "priority": rnd(max(0.05, priority), 3),
                    "why": why,
                    "plain_text": "This place may need water.",
                    "photo": None,
                    "origin": "engine",
                })
                targets.append(t)
            if not is_pest and not is_water:
                t = dict(base)
                t.update({
                    "id": f"weak_{a.get('area_id', 'area')}",
                    "category": "weak_growth",
                    "priority": rnd(0.4 + sev, 3),
                    "why": [f"Green cover about {green:.1f}% in this area.", "This area looks weaker than nearby crop."],
                    "plain_text": "This place looks weak. Look closely.",
                    "photo": None,
                    "origin": "engine",
                })
                targets.append(t)

        # healthy
        targets.extend(_pick_healthy_clusters(stage1, cfg, frame_info, position_error_m))

    # rank and cap per category
    by_cat: Dict[str, List[Dict[str, Any]]] = {}
    for t in targets:
        by_cat.setdefault(t["category"], []).append(t)
    capped: List[Dict[str, Any]] = []
    for cat, items in by_cat.items():
        items.sort(key=lambda x: (-float(x.get("priority") or 0), float(x.get("x") or 0), float(x.get("y") or 0)))
        for i, it in enumerate(items[:max_n], start=1):
            it = dict(it)
            it["rank"] = i
            it["radius_m"] = rnd(max(float(it.get("radius_m") or 0), arrival), 2)
            capped.append(it)
        # drop extras

    # stable ids
    seen_ids = set()
    for t in capped:
        base_id = str(t.get("id") or f"{t['category']}_x")
        tid = base_id
        n = 2
        while tid in seen_ids:
            tid = f"{base_id}_{n}"; n += 1
        t["id"] = tid
        seen_ids.add(tid)

    counts = {k: 0 for k in ["pest_damaged", "water_needed", "healthy", "weak_growth"]}
    for t in capped:
        counts[t["category"]] = counts.get(t["category"], 0) + 1

    return {
        "status": "ok",
        "source_mode": source_mode,
        "notes": notes,
        "position_error_m": rnd(position_error_m, 2),
        "arrival_radius_m": arrival,
        "max_targets_per_category": max_n,
        "counts": counts,
        "targets": capped,
        "origin": "entered" if source_mode == "entered" else "engine",
    }

def _cells_for_3d(stage1: Dict[str, Any], max_cells: int = 2500) -> List[Dict[str, Any]]:
    info = stage1.get("cells") or {}
    cells = info.get("cells") or []
    out = []
    # reduce cell count if huge
    stride = 1
    if len(cells) > max_cells:
        stride = int(math.ceil(math.sqrt(len(cells) / max_cells)))
    for c in cells:
        if c.get("no_data"):
            continue
        if stride > 1 and ((int(c.get("row", 0)) % stride) or (int(c.get("col", 0)) % stride)):
            continue
        out.append({
            "x": rnd(float(c.get("cx_m") or 0), 3),
            "y": rnd(float(c.get("cy_m") or 0), 3),
            "g": rnd(float(c.get("green_pct") or 0), 2),
            "d": rnd(float(c.get("dry_pct") or 0), 2),
            "s": rnd(float(c.get("soil_pct") or 0), 2),
            "r": int(c.get("row") or 0),
            "c": int(c.get("col") or 0),
        })
    return out


def build_guide(cfg, run_dir: Path) -> Dict[str, Any]:
    """Build guide.json and ground image for a run dir. Never raises fatally."""
    run_dir = Path(run_dir)
    stage1 = read_json(run_dir / "stage1.json", {}) or {}
    stage2 = read_json(run_dir / "stage2.json", {}) or {}
    causes = read_json(run_dir / "causes.json", {}) or {}
    weather = read_json(run_dir / "weather.json", {}) or {}

    ground = None
    try:
        ground = build_ground_image(cfg, run_dir, stage1)
    except Exception as exc:
        ground = {"error": f"{type(exc).__name__}: {exc}"}

    targets_info = build_targets(cfg, run_dir, stage1, stage2, causes, weather)
    frame_info = ((stage1.get("georef") or {}).get("frame") or {})
    gcfg = cfg.section("guide")
    categories = gcfg.get("categories") or []
    guide = {
        "schema": "agrivyaan.walkthrough.v1",
        "status": "ok",
        "starting_values": True,
        "notes": [
            "Ground image is the real survey photo. Plants in the 3D view are drawn from measured green cover and are illustrative, not individual real plants. Elevation is not measured, the ground is flat.",
            "The watering click is an on-screen task tick with an animation. It does not control any equipment.",
        ],
        "ground": ground,
        "frame": {
            "origin_lonlat": frame_info.get("origin_lonlat"),
            "crs": frame_info.get("crs"),
            "polygon_frame_m": frame_info.get("polygon_frame_m") or [],
        },
        "categories": categories,
        "config": {
            "arrival_radius_m": float(gcfg.get("arrival_radius_m", 3.0)),
            "max_targets_per_category": int(gcfg.get("max_targets_per_category", 2)),
            "max_3d_instances": int(gcfg.get("max_3d_instances", 20000)),
            "plant_row_spacing_m": float(gcfg.get("plant_row_spacing_m", 0.75)),
            "plant_spacing_along_row_m": float(gcfg.get("plant_spacing_along_row_m", 0.30)),
            "plant_base_height_m": float(gcfg.get("plant_base_height_m", 0.45)),
            "plant_min_scale": float(gcfg.get("plant_min_scale", 0.35)),
            "plant_max_scale": float(gcfg.get("plant_max_scale", 1.0)),
            "camera_tilt_deg": float(gcfg.get("camera_tilt_deg", 45)),
            "camera_distance_factor": float(gcfg.get("camera_distance_factor", 1.6)),
            "arrow_ease": float(gcfg.get("arrow_ease", 0.18)),
            "phone_offset_px": int(gcfg.get("phone_offset_px", 28)),
            "ground_padding_m": float(gcfg.get("ground_padding_m", 6.0)),
        },
        "targets": targets_info.get("targets") or [],
        "target_counts": targets_info.get("counts") or {},
        "target_source_mode": targets_info.get("source_mode"),
        "target_notes": targets_info.get("notes") or [],
        "position_error_m": targets_info.get("position_error_m"),
        "cells_3d": _cells_for_3d(stage1),
    }
    out = run_dir / "guide.json"
    write_json(out, guide)
    return guide
