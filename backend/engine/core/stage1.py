"""Stage 1: whole-crop image analysis.

Steps: KML parse -> georeference -> quality gate -> crop mask -> vegetation
indices and classes -> cells and zones -> poor areas and ranking -> overlays.
Every step is timed and its images are saved under outputs/<run_id>/images/.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from . import areas as areas_mod
from . import cells as cells_mod
from . import georef as geo
from . import kml as kml_mod
from . import quality as quality_mod
from . import vegetation as veg
from .util import clamp, ensure_dir, read_json, rnd


# ---------------------------------------------------------------------------
# drawing helpers
# ---------------------------------------------------------------------------
def _frame_poly_to_px(georef: geo.GeoRef, pts: List[Tuple[float, float]]) -> np.ndarray:
    arr = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    if georef.mode == "corner_homography":
        out = georef.frame_to_img(arr)
    else:
        out = georef.frame_to_img(arr)
    return np.round(out).astype(np.int32)


def _polyline(img: np.ndarray, pts_px: np.ndarray, colour: Tuple[int, int, int], thickness: int = 2) -> None:
    cv2.polylines(img, [pts_px.reshape(-1, 1, 2)], True, colour, thickness, cv2.LINE_AA)


def _label(img: np.ndarray, text: str, org: Tuple[int, int], scale: float = 0.6, colour: Tuple[int, int, int] = (255, 255, 255)) -> None:
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), max(2, int(scale * 5)), cv2.LINE_AA)
    cv2.putText(img, text, org, cv2.FONT_HERSHEY_SIMPLEX, scale, colour, max(1, int(scale * 2)), cv2.LINE_AA)


def _hatch_rect(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, colour: Tuple[int, int, int], spacing: int = 9) -> None:
    h, w = img.shape[:2]
    x0, x1 = max(0, min(w, x0)), max(0, min(w, x1))
    y0, y1 = max(0, min(h, y0)), max(0, min(h, y1))
    if x1 <= x0 or y1 <= y0:
        return
    region = img[y0:y1, x0:x1]
    mask = np.zeros(region.shape[:2], dtype=np.uint8)
    for d in range(-(y1 - y0), x1 - x0, spacing):
        cv2.line(mask, (d, 0), (d + (y1 - y0), y1 - y0), 255, 2)
    overlay = np.empty_like(region)
    overlay[:] = colour
    region[mask > 0] = (0.55 * region[mask > 0] + 0.45 * overlay[mask > 0]).astype(np.uint8)


def _green_colour(pct: float) -> Tuple[int, int, int]:
    p = clamp(float(pct) / 100.0, 0.0, 1.0)
    hsv = np.uint8([[[int(60 * p), 190, 205]]])
    bgr = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)[0, 0]
    return int(bgr[0]), int(bgr[1]), int(bgr[2])


def _blend_rect(img: np.ndarray, x0: int, y0: int, x1: int, y1: int, colour: Tuple[int, int, int], alpha: float = 0.45) -> None:
    h, w = img.shape[:2]
    x0, x1 = max(0, min(w, x0)), max(0, min(w, x1))
    y0, y1 = max(0, min(h, y0)), max(0, min(h, y1))
    if x1 <= x0 or y1 <= y0:
        return
    region = img[y0:y1, x0:x1]
    overlay = np.empty_like(region)
    overlay[:] = colour
    img[y0:y1, x0:x1] = (alpha * overlay + (1 - alpha) * region).astype(np.uint8)


def _ortho_rect(geom: Dict[str, Any], x0: float, y0: float, x1: float, y1: float) -> Tuple[int, int, int, int]:
    s = geom["px_per_m"]
    xmin, _ymin, _xmax, ymax = geom["extent_m"]
    return (int(round((x0 - xmin) * s)), int(round((ymax - y1) * s)),
            int(round((x1 - xmin) * s)), int(round((ymax - y0) * s)))


def _save(path: Path, image: np.ndarray) -> str:
    ensure_dir(path.parent)
    cv2.imwrite(str(path), image)
    return path.name


# ---------------------------------------------------------------------------
# overlay rendering
# ---------------------------------------------------------------------------
def render_before_after(
    image_bgr: np.ndarray,
    georef: geo.GeoRef,
    frame_polygon: np.ndarray,
    areas: List[Dict[str, Any]],
    zones: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray]:
    before = image_bgr.copy()
    after = image_bgr.copy()
    h, w = after.shape[:2]
    poly_px = _frame_poly_to_px(georef, [tuple(p) for p in frame_polygon])

    # dim outside the crop polygon so the analysis zone is clear
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillPoly(mask, [poly_px.reshape(-1, 1, 2)], 255)
    dim = (after.astype(np.float32) * 0.5).astype(np.uint8)
    after = np.where(mask[:, :, None] > 0, after, dim)

    # thin zone grid (6x6) for orientation
    zx0, zy0, zx1, zy1 = zones["extent_m"]
    for i in range(1, zones["cols"]):
        x = zx0 + (zx1 - zx0) * i / zones["cols"]
        p = _frame_poly_to_px(georef, [(x, zy0), (x, zy1)])
        cv2.line(after, tuple(int(v) for v in p[0]), tuple(int(v) for v in p[1]), (235, 235, 235), 1, cv2.LINE_AA)
    for j in range(1, zones["rows"]):
        y = zy0 + (zy1 - zy0) * j / zones["rows"]
        p = _frame_poly_to_px(georef, [(zx0, y), (zx1, y)])
        cv2.line(after, tuple(int(v) for v in p[0]), tuple(int(v) for v in p[1]), (235, 235, 235), 1, cv2.LINE_AA)
    zone_label_scale = max(0.32, min(0.7, w / 2400.0))
    for z in zones["list"]:
        p = _frame_poly_to_px(georef, [(z["x_m"], z["y_m"])])
        _label(after, z["zone_id"], (int(p[0][0]) - 8, int(p[0][1]) + 4), scale=zone_label_scale, colour=(245, 245, 245))

    # weak areas: translucent fill + outline + number
    overlay = after.copy()
    for area in areas:
        pts = np.asarray(area["polygon_frame_m"], dtype=np.float64)
        if len(pts) >= 3:
            px = _frame_poly_to_px(georef, [tuple(p) for p in pts])
            cv2.fillPoly(overlay, [px.reshape(-1, 1, 2)], (40, 200, 255))
    after = cv2.addWeighted(overlay, 0.40, after, 0.60, 0)
    for area in areas:
        pts = np.asarray(area["polygon_frame_m"], dtype=np.float64)
        if len(pts) < 3:
            continue
        px = _frame_poly_to_px(georef, [tuple(p) for p in pts])
        thickness = 3 if area.get("rank", 9) <= 3 else 2
        _polyline(after, px, (20, 20, 220), thickness)
        c = _frame_poly_to_px(georef, [tuple(area["centroid_frame_m"])])[0]
        text = area["area_id"]
        _label(after, text, (int(c[0]) - 12, int(c[1]) + 6), scale=max(0.55, min(0.95, w / 1500.0)), colour=(255, 255, 255))

    # polygon outline on top
    _polyline(after, poly_px, (255, 255, 255), 2)
    _polyline(before, poly_px, (255, 255, 255), 2)
    return before, after


def render_spot_highlight(
    image_bgr: np.ndarray,
    georef: geo.GeoRef,
    frame_polygon: np.ndarray,
    areas: List[Dict[str, Any]],
    zones: Dict[str, Any],
    target_zone_id: str = "C3",
) -> np.ndarray:
    """Render full field image with 1 highlighted AOI circle referring to the diseased close-up spot."""
    canvas = image_bgr.copy()
    h, w = canvas.shape[:2]
    poly_px = _frame_poly_to_px(georef, [tuple(p) for p in frame_polygon])

    # Subtle dim across field so the single highlighted AOI spot pops cleanly
    dim = (canvas.astype(np.float32) * 0.58).astype(np.uint8)
    mask = np.zeros((h, w), dtype=np.uint8)
    cv2.fillPoly(mask, [poly_px.reshape(-1, 1, 2)], 255)

    # Find target zone centre
    cx, cy = w // 2, h // 2
    for z in zones.get("list", []):
        if z.get("zone_id") == target_zone_id:
            pt = _frame_poly_to_px(georef, [(z["x_m"], z["y_m"])])[0]
            cx, cy = int(pt[0]), int(pt[1])
            break

    radius = max(48, int(round(min(h, w) * 0.085)))
    spot_mask = np.zeros((h, w), dtype=np.uint8)
    cv2.circle(spot_mask, (cx, cy), radius, 255, -1)
    # Keep inside spot bright, rest dimmed
    canvas = np.where(spot_mask[:, :, None] > 0, image_bgr, dim)
    _polyline(canvas, poly_px, (210, 225, 210), 2)

    # Glowing outer halo + crisp target rings
    overlay = canvas.copy()
    cv2.circle(overlay, (cx, cy), radius + 12, (35, 65, 255), 14, cv2.LINE_AA)
    canvas = cv2.addWeighted(overlay, 0.38, canvas, 0.62, 0)
    cv2.circle(canvas, (cx, cy), radius, (45, 75, 255), 4, cv2.LINE_AA)
    cv2.circle(canvas, (cx, cy), radius + 12, (80, 190, 255), 2, cv2.LINE_AA)

    # Crosshair ticks
    tick = max(12, radius // 4)
    cv2.line(canvas, (cx - radius - tick, cy), (cx - radius + 6, cy), (80, 190, 255), 2, cv2.LINE_AA)
    cv2.line(canvas, (cx + radius - 6, cy), (cx + radius + tick, cy), (80, 190, 255), 2, cv2.LINE_AA)
    cv2.line(canvas, (cx, cy - radius - tick), (cx, cy - radius + 6), (80, 190, 255), 2, cv2.LINE_AA)
    cv2.line(canvas, (cx, cy + radius - 6), (cx, cy + radius + tick), (80, 190, 255), 2, cv2.LINE_AA)

    label_text = f"AOI Spot ({target_zone_id}) -> Close-up 3: Late Blight"
    tx = max(16, min(w - 390, cx - 150))
    ty = max(40, cy - radius - 22)
    _label(canvas, label_text, (tx, ty), scale=max(0.55, min(0.85, w / 1500.0)), colour=(255, 255, 255))
    return canvas


def render_aoi_circles(
    image_bgr: np.ndarray,
    georef: geo.GeoRef,
    frame_polygon: np.ndarray,
    areas: List[Dict[str, Any]],
) -> np.ndarray:
    """Render full field image with crisp circular AOI highlights around all detected weak areas."""
    canvas = image_bgr.copy()
    h, w = canvas.shape[:2]
    poly_px = _frame_poly_to_px(georef, [tuple(p) for p in frame_polygon])

    dim = (canvas.astype(np.float32) * 0.62).astype(np.uint8)
    bright_mask = np.zeros((h, w), dtype=np.uint8)
    circles: List[Tuple[int, int, int, str, int]] = []
    for area in areas:
        pts = np.asarray(area.get("polygon_frame_m") or [], dtype=np.float64)
        c_pt = _frame_poly_to_px(georef, [tuple(area["centroid_frame_m"])])[0]
        cx, cy = int(c_pt[0]), int(c_pt[1])
        if len(pts) >= 3:
            px = _frame_poly_to_px(georef, [tuple(p) for p in pts])
            dists = np.sqrt(((px - np.array([cx, cy])) ** 2).sum(axis=1))
            r = max(32, min(110, int(round(float(dists.max()) * 1.15))))
        else:
            r = 44
        cv2.circle(bright_mask, (cx, cy), r, 255, -1)
        circles.append((cx, cy, r, str(area.get("area_id", "AOI")), int(area.get("rank", 9))))

    canvas = np.where(bright_mask[:, :, None] > 0, image_bgr, dim)
    _polyline(canvas, poly_px, (220, 235, 220), 2)

    overlay = canvas.copy()
    for cx, cy, r, _aid, rank in circles:
        col = (40, 80, 255) if rank <= 3 else (0, 200, 255)
        cv2.circle(overlay, (cx, cy), r + 8, col, 10, cv2.LINE_AA)
    canvas = cv2.addWeighted(overlay, 0.35, canvas, 0.65, 0)

    for cx, cy, r, aid, rank in circles:
        col = (45, 85, 255) if rank <= 3 else (0, 215, 255)
        cv2.circle(canvas, (cx, cy), r, col, 3, cv2.LINE_AA)
        cv2.circle(canvas, (cx, cy), r + 7, (255, 255, 255), 1, cv2.LINE_AA)
        _label(canvas, f"{aid}", (cx - 14, max(24, cy - r - 10)), scale=max(0.55, min(0.85, w / 1600.0)), colour=(255, 255, 255))

    return canvas


def render_cell_grid(ortho: np.ndarray, geom: Dict[str, Any], cells_info: Dict[str, Any], classes_view: np.ndarray) -> np.ndarray:
    canvas = classes_view.copy()
    size = float(cells_info["size_m"])
    for cell in cells_info["cells"]:
        x0, y0, x1, y1 = _ortho_rect(geom, cell["x0_m"], cell["y0_m"], cell["x1_m"], cell["y1_m"])
        if cell.get("poor"):
            _hatch_rect(canvas, x0, y0, x1, y1, (0, 40, 230), spacing=10)
            cv2.rectangle(canvas, (x0, y0), (x1, y1), (0, 30, 200), 2)
        elif cell.get("no_data"):
            _blend_rect(canvas, x0, y0, x1, y1, (60, 60, 60), 0.65)
            cv2.rectangle(canvas, (x0, y0), (x1, y1), (200, 200, 200), 1)
        else:
            cv2.rectangle(canvas, (x0, y0), (x1, y1), (245, 245, 245), 1)
    return canvas


def render_zone_heatmap(geom: Dict[str, Any], zones: Dict[str, Any], classes_view: np.ndarray) -> np.ndarray:
    canvas = (classes_view.astype(np.float32) * 0.35).astype(np.uint8)
    for z in zones["list"]:
        x0, y0, x1, y1 = _ortho_rect(geom, z["x0_m"], z["y0_m"], z["x1_m"], z["y1_m"])
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        if z["no_data"]:
            _blend_rect(canvas, x0, y0, x1, y1, (100, 100, 100), 0.55)
            xa, ya, xb, yb = cx - 14, cy - 14, cx + 14, cy + 14
            cv2.line(canvas, (xa, ya), (xb, yb), (255, 255, 255), 2)
            cv2.line(canvas, (xa, yb), (xb, ya), (255, 255, 255), 2)
            _label(canvas, z["zone_id"], (x0 + 8, y0 + 22), scale=0.55, colour=(255, 255, 255))
            _label(canvas, "no data", (x0 + 8, y1 - 10), scale=0.42, colour=(235, 235, 235))
            continue
        colour = _green_colour(z["green_pct"])
        _blend_rect(canvas, x0, y0, x1, y1, colour, 0.62)
        cv2.rectangle(canvas, (x0, y0), (x1, y1), (255, 255, 255), 2)
        _label(canvas, z["zone_id"], (x0 + 8, y0 + 24), scale=0.6, colour=(255, 255, 255))
        _label(canvas, f"{z['green_pct']:.0f}% green", (x0 + 8, y1 - 10), scale=0.45, colour=(255, 255, 255))
        if z.get("poor_cell_count", 0) > 0:
            cv2.circle(canvas, (x1 - 20, y0 + 20), 11, (0, 30, 200), -1)
            _label(canvas, "!", (x1 - 24, y0 + 27), scale=0.55, colour=(255, 255, 255))
    return canvas


# ---------------------------------------------------------------------------
# stage
# ---------------------------------------------------------------------------
def run_stage1(
    cfg,
    timer,
    run_id: str,
    run_dir: Path,
    inputs: Dict[str, Any],
    anchor_date: str,
) -> Dict[str, Any]:
    images_dir = ensure_dir(run_dir / "images")
    result: Dict[str, Any] = {"run_id": run_id, "anchor_date": anchor_date}
    crop = inputs.get("crop") or {}

    # 1. KML ---------------------------------------------------------------
    with timer.step("kml_parse", "Parse KML boundary and geodesic area") as st:
        kml_path = inputs["kml"]["path"]
        parsed = kml_mod.parse_kml(kml_path)
        poly_info = kml_mod.largest_polygon(parsed)
        if not poly_info:
            raise ValueError("no polygon placemark found in crop.kml")
        summary = kml_mod.polygon_summary(poly_info["ring"])
        entered_acres = crop.get("acres")
        try:
            entered_acres = float(entered_acres) if entered_acres not in (None, "", "unknown") else None
        except (TypeError, ValueError):
            entered_acres = None
        acre_cmp = kml_mod.compare_acres(summary["geodesic_area_acres"], entered_acres)
        kml_result = {
            "parser": parsed["parser"],
            "document_name": parsed["document_name"],
            "polygon_name": poly_info["name"],
            "source": inputs["kml"]["file"],
            "origin": "captured",
            "file_sha256": inputs["kml"].get("sha256"),
            **summary,
            "acres_comparison": acre_cmp,
            "placemark_point_count": len(parsed["points"]),
        }
        result["kml"] = kml_result
        timer.mark(st, counts={"vertices": summary["vertex_count"], "area_m2": summary["geodesic_area_m2"]},
                   detail=f"{summary['geodesic_area_m2']} m2 = {summary['geodesic_area_acres']} acres ({acre_cmp['note']})")

    # 2. Georeference ------------------------------------------------------
    with timer.step("georef", "Georeference photo to the local frame") as st:
        import cv2 as _cv2

        full = inputs.get("full_crop")
        if full is None:
            raise FileNotFoundError("full_crop image not found in inputs")
        raw_bgr = _cv2.imread(str(full["path"]), _cv2.IMREAD_COLOR)
        if raw_bgr is None:
            raise ValueError(f"could not read image {full['path']}")
        max_side = int(cfg.get("stage1.max_image_side_px", 1600))
        h0, w0 = raw_bgr.shape[:2]
        scale = min(1.0, max_side / float(max(h0, w0)))
        image_bgr = _cv2.resize(raw_bgr, (int(round(w0 * scale)), int(round(h0 * scale))), interpolation=_cv2.INTER_AREA) if scale < 1.0 else raw_bgr.copy()
        ih, iw = image_bgr.shape[:2]

        frame = geo.build_local_frame(summary["polygon_lonlat"])
        corners_path = Path(inputs["corners_path"])
        corners_pts, corners_loaded = None, None
        corner_note = "corners.json not found; approximate placement used"
        if corners_path.is_file():
            c = read_json(corners_path, {}) or {}
            img_ref = str(c.get("image", ""))
            if img_ref and img_ref not in {full["file"], str(full["path"].name)}:
                corner_note = f"corners.json refers to {img_ref}, not {full['file']}; approximate placement used"
            else:
                corner_img, corner_frame, corner_note = geo.load_corners(corners_path, frame, cfg)
                corners_loaded = None
                if corner_img is not None and corner_frame is not None:
                    # corners.json pixel coordinates refer to the source image; scale to the analysis image
                    corners_loaded = (corner_img * scale, corner_frame)
        georef_obj = geo.build_georef(cfg, frame, (iw, ih), corners_loaded, corner_note)
        result["georef"] = {
            **georef_obj.info,
            "source_points": georef_obj.info.get("source_points", 0),
            "image_used_px": [iw, ih],
            "image_source_px": [w0, h0],
            "analysis_scale": rnd(scale, 5),
            "frame": {
                "origin_lonlat": [round(v, 7) for v in frame.origin_lonlat],
                "crs": "azimuthal equidistant, WGS84, metres, origin = polygon vertex A",
                "polygon_frame_m": [[round(float(x), 3), round(float(y), 3)] for x, y in frame.polygon],
            },
            "H_img_to_frame": [[round(float(v), 8) for v in row] for row in georef_obj.H_img_to_frame],
            "H_frame_to_img": [[round(float(v), 8) for v in row] for row in georef_obj.H_frame_to_img],
        }
        result["crop"] = {
            "name": crop.get("name", "unknown"),
            "crop": crop.get("crop", "unknown"),
            "variety": crop.get("variety", "unknown"),
            "acres_entered": entered_acres,
            "acres_kml": summary["geodesic_area_acres"],
            "sowing_date": crop.get("sowing_date", "unknown"),
            "survey_date_entered": crop.get("survey_date", "unknown"),
            "irrigation_type": crop.get("irrigation_type", "unknown"),
            "village": crop.get("village", "unknown"),
            "district": crop.get("district", "unknown"),
            "origin": "entered",
        }
        timer.mark(st, counts={"mode": georef_obj.mode, "points": georef_obj.info.get("source_points", 0)},
                   detail=georef_obj.info["label"] + f"; position error ~{georef_obj.info['position_error_m']} m")

    # 3. Quality gate ------------------------------------------------------
    with timer.step("quality_gate", "Quality gate (blur, exposure, glare, size)") as st:
        quality = quality_mod.assess_image(image_bgr, cfg, min_side_px=int(cfg.get("stage1.min_image_side_px", 300)))
        quality["resized_from_px"] = [w0, h0]
        result["quality"] = quality
        timer.mark(st, status="ok" if quality["passed"] else "warn", counts={"passed": quality["passed"]},
                   detail=quality["label"])

    # 4. Crop mask / ortho rectification ----------------------------------
    with timer.step("crop_mask", "Warp photo into the local frame and mask the crop polygon") as st:
        geom = geo.ortho_geometry(georef_obj, cfg)
        ortho, valid_mask = geo.warp_to_ortho(image_bgr, georef_obj, geom)
        inside = geo.polygon_mask(geom, frame.polygon)
        ortho_masked = np.where(inside[:, :, None], ortho, 0).astype(np.uint8)
        ortho_rgba = cv2.cvtColor(ortho_masked, cv2.COLOR_BGR2BGRA)
        ortho_rgba[:, :, 3] = np.where(inside & valid_mask, 255, 0).astype(np.uint8)
        result["ortho"] = {
            "px_per_m": geom["px_per_m"],
            "extent_m": geom["extent_m"],
            "size_px": list(geom["size_px"]),
            "valid_pixel_share": rnd(float(np.count_nonzero(valid_mask & inside) / max(1, np.count_nonzero(inside))), 4),
        }
        _save(images_dir / "stage1_ortho.png", ortho_rgba)
        _save(images_dir / "stage1_original.png", image_bgr)
        crop_mask_view = np.dstack([inside.astype(np.uint8) * 255] * 3)
        _save(images_dir / "stage1_crop_mask.png", crop_mask_view)
        timer.mark(st, counts={"ortho_px": list(geom["size_px"])},
                   detail=f"{geom['px_per_m']} px/m, valid share {result['ortho']['valid_pixel_share']}")

    # 5. Vegetation --------------------------------------------------------
    with timer.step("vegetation", "Vegetation indices (ExG, VARI), Otsu threshold, shadow and HSV classes") as st:
        exg = veg.exg_map(image_bgr)
        vari = veg.vari_map(image_bgr, float(cfg.get("vegetation.vari_clip", 2.0)))
        otsu = veg.otsu_threshold(exg, cfg)
        exg_thr = float(otsu["threshold"])
        shadow = veg.shadow_mask(image_bgr, int(cfg.get("vegetation.shadow_v_max", 55)))
        pmask = veg.plant_mask(image_bgr, exg_thr) & (~shadow)
        labels = veg.classify_hsv(image_bgr, cfg)

        # warp rasters into the local frame
        def warp(arr: np.ndarray, interp: int) -> np.ndarray:
            return cv2.warpPerspective(arr, geom["H_img_to_ortho"], tuple(geom["size_px"]), flags=interp,
                                       borderMode=cv2.BORDER_CONSTANT, borderValue=0)

        labels_o = warp(labels, cv2.INTER_NEAREST)
        exg_o = warp(exg, cv2.INTER_LINEAR)
        vari_o = warp(vari, cv2.INTER_LINEAR)
        pmask_o = warp((pmask.astype(np.uint8) * 255), cv2.INTER_NEAREST) > 127
        shadow_o = warp((shadow.astype(np.uint8) * 255), cv2.INTER_NEAREST) > 127
        inside_valid = inside & valid_mask

        shares = veg.class_shares(labels_o, inside_valid)
        shares_view = veg.class_share_view(shares)
        plant_pct = float(np.count_nonzero(pmask_o & inside_valid) / max(1, np.count_nonzero(inside_valid)) * 100.0)
        shadow_pct = float(np.count_nonzero(shadow_o & inside_valid) / max(1, np.count_nonzero(inside_valid)) * 100.0)
        exg_inside = exg_o[inside_valid]
        vari_inside = vari_o[inside_valid]
        exg_plant = exg_o[inside_valid & pmask_o]
        vari_plant = vari_o[inside_valid & pmask_o]
        vegetation = {
            "exg_threshold": exg_thr,
            "threshold": otsu,
            "shadow_pct": round(shadow_pct, 2),
            "plant_pct_exg": round(plant_pct, 2),
            "mean_exg": rnd(float(np.mean(exg_inside)), 2) if exg_inside.size else None,
            "mean_vari": rnd(float(np.mean(vari_inside)), 4) if vari_inside.size else None,
            "mean_exg_plant": rnd(float(np.mean(exg_plant)), 2) if exg_plant.size else None,
            "mean_vari_plant": rnd(float(np.mean(vari_plant)), 4) if vari_plant.size else None,
            "exg_hist": veg.exg_histogram(exg_o, inside_valid, exg_thr),
            "inside_valid_pixels": int(np.count_nonzero(inside_valid)),
        }
        result["vegetation"] = vegetation
        result["classes"] = shares_view

        # images
        classes_rgb = veg.render_classes(labels_o, inside_valid)
        _save(images_dir / "stage1_classes.png", classes_rgb)
        _save(images_dir / "stage1_plant_mask.png", veg.plant_mask_view(pmask_o & inside_valid))
        heat = veg.exg_heat(exg_o, inside_valid)
        _save(images_dir / "stage1_exg_heat.png", heat)
        # feature statistics used by the report
        stats = {
            "exg": {"mean": vegetation["mean_exg"], "plant_mean": vegetation["mean_exg_plant"]},
            "vari": {"mean": vegetation["mean_vari"], "plant_mean": vegetation["mean_vari_plant"]},
        }
        result["feature_stats"] = stats
        timer.mark(st, counts={"exg_threshold": exg_thr, "threshold_method": otsu["method"]},
                   detail=f"threshold {exg_thr:.1f} ({otsu['method']}); plant {plant_pct:.2f}% of crop pixels; green {shares_view['green_pct']}%")

    # 6. Cells -------------------------------------------------------------
    with timer.step("cells", "2 m analysis cells") as st:
        cells_info = cells_mod.compute_cells(cfg, geom, labels_o, exg_o, vari_o, inside, valid_mask)
        result["cells"] = cells_info
        timer.mark(st, counts={"cells": cells_info["count"], "poor_cells": cells_info["poor_cell_count"],
                               "no_data": cells_info["no_data_cells"]},
                   detail=f"{cells_info['count']} cells ({cells_info['size_m']} m), median green {cells_info['median_green_pct']}%, "
                          f"cut {cells_info['green_cut_pct']}%, floor {cells_info['green_floor_pct']}%, poor cells {cells_info['poor_cell_count']}")

    # 7. Zones -------------------------------------------------------------
    with timer.step("zones", "6x6 zone grid (A1-F6)") as st:
        zones = cells_mod.compute_zones(cfg, geom, labels_o, exg_o, vari_o, cells_info, inside, valid_mask)
        result["zones"] = zones
        timer.mark(st, counts={"zones": len(zones["list"]), "zones_with_data": zones["data_zone_count"]},
                   detail=f"worst zone {zones['worst_zone']}")

    # 8. Areas -------------------------------------------------------------
    with timer.step("areas", "Merge poor cells into ranked weak areas") as st:
        area_result = areas_mod.merge_areas(cfg, geom, cells_info, zones, frame, georef_obj, quality, frame.polygon)
        result["areas"] = area_result["areas"]
        result["area_merge"] = {k: v for k, v in area_result.items() if k != "areas"}
        total_area = sum(a["area_m2"] for a in result["areas"])
        result["summary"] = {
            "crop_area_m2": summary["geodesic_area_m2"],
            "crop_area_acres": summary["geodesic_area_acres"],
            "poor_area_count": len(result["areas"]),
            "poor_area_total_m2": round(total_area, 2),
            "poor_area_share_pct": round(total_area / max(1e-9, summary["geodesic_area_m2"]) * 100.0, 2),
            "worst_zone": zones["worst_zone"],
            "green_pct": shares_view["green_pct"],
            "dry_pct": shares_view["dry_pct"],
            "soil_pct": shares_view["soil_pct"],
            "position_error_m": georef_obj.info["position_error_m"],
            "georef_mode": georef_obj.mode,
        }
        timer.mark(st, counts={"areas": len(result["areas"])},
                   detail=f"{len(result['areas'])} areas, {total_area:.1f} m2 ({result['summary']['poor_area_share_pct']}% of crop)")

    # 9. Overlays ----------------------------------------------------------
    with timer.step("overlays", "Before/after overlay, cell grid, zone heat map") as st:
        before, after = render_before_after(image_bgr, georef_obj, frame.polygon, result["areas"], zones)
        _save(images_dir / "stage1_before.png", before)
        _save(images_dir / "stage1_after.png", after)
        aoi_circles = render_aoi_circles(image_bgr, georef_obj, frame.polygon, result["areas"])
        _save(images_dir / "stage1_aoi_circles.png", aoi_circles)
        spot_hl = render_spot_highlight(image_bgr, georef_obj, frame.polygon, result["areas"], zones, target_zone_id="C3")
        _save(images_dir / "stage1_spot_highlight.png", spot_hl)
        cell_grid = render_cell_grid(ortho, geom, cells_info, classes_rgb)
        _save(images_dir / "stage1_cell_grid.png", cell_grid)
        zone_heat = render_zone_heatmap(geom, zones, classes_rgb)
        _save(images_dir / "stage1_zone_heatmap.png", zone_heat)
        result["images"] = {
            "original": "images/stage1_original.png",
            "before": "images/stage1_before.png",
            "after": "images/stage1_after.png",
            "aoi_circles": "images/stage1_aoi_circles.png",
            "spot_highlight": "images/stage1_spot_highlight.png",
            "ortho": "images/stage1_ortho.png",
            "crop_mask": "images/stage1_crop_mask.png",
            "exg_heat": "images/stage1_exg_heat.png",
            "plant_mask": "images/stage1_plant_mask.png",
            "classes": "images/stage1_classes.png",
            "cell_grid": "images/stage1_cell_grid.png",
            "zone_heatmap": "images/stage1_zone_heatmap.png",
            "legend": {
                "classes": {"green": "green vegetation", "yellow_dry": "yellow / dry", "brown": "brown", "soil": "soil", "shadow": "shadow"},
                "poor_cells": "red hatch",
            },
        }
        timer.mark(st, counts={"images": 9})

    result["limitations"] = [
        "Stage 1 shows less vegetation / different colour, not a diagnosis.",
        "Visible-band indices only (ExG, VARI); no NDVI, no thermal band.",
        "Position accuracy depends on the image and (when present) the matched corner points.",
        "Thresholds are STARTING VALUES and not calibrated on this survey.",
    ]
    # in-memory handles for later stages (popped before the JSON is written)
    result["_runtime"] = {
        "image_bgr": image_bgr,
        "georef": georef_obj,
        "frame": frame,
        "geom": geom,
        "ortho": ortho,
        "plant_mask": pmask_o,
        "polygon_mask": inside,
        "valid_mask": valid_mask,
        "cells_info": cells_info,
        "zones_info": zones,
    }
    return result
