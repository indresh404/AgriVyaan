"""Georeferencing between the crop photo, a local metre frame and WGS84.

Local frame: origin at polygon vertex A (first KML ring vertex), x along the
first edge to B, y to the left of it (metres, azimuthal equidistant projection
centred on A). The crop polygon therefore starts at (0, 0).

Two modes:
  * corner_homography - four or more image points matched to polygon vertices
    (corners.json from tools/pick_corners.html). Reprojection error is reported.
  * approximate_rectangle - no usable corners. The image is assumed to frame
    the rotated bounding rectangle of the polygon. Always labelled
    "approximate placement" and given a position error estimate.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import cv2
import numpy as np
from pyproj import CRS, Transformer
from shapely.geometry import Polygon

from .util import rnd


def _apply_h(H: np.ndarray, pts: np.ndarray) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float64).reshape(-1, 2)
    if len(pts) == 0:
        return pts.reshape(0, 2)
    homogeneous = np.hstack([pts, np.ones((len(pts), 1))])
    out = homogeneous @ np.asarray(H, dtype=np.float64).T
    w = out[:, 2:3]
    w = np.where(np.abs(w) < 1e-12, 1e-12, w)
    return out[:, :2] / w


@dataclass
class LocalFrame:
    origin_lonlat: Tuple[float, float]
    crs: Any
    polygon: np.ndarray  # (N, 2) metres, polygon[0] == (0, 0)
    polygon_lonlat: np.ndarray  # (N, 2)
    _to_frame_t: Any = field(repr=False, default=None)
    _to_wgs_t: Any = field(repr=False, default=None)
    _cos_a: float = 1.0
    _sin_a: float = 0.0

    def to_frame(self, lon: float, lat: float) -> Tuple[float, float]:
        x, y = self._to_frame_t.transform(lon, lat)
        xr = float(x) * self._cos_a + float(y) * self._sin_a
        yr = -float(x) * self._sin_a + float(y) * self._cos_a
        return xr, yr

    def to_lonlat(self, x: float, y: float) -> Tuple[float, float]:
        xu = float(x) * self._cos_a - float(y) * self._sin_a
        yu = float(x) * self._sin_a + float(y) * self._cos_a
        lon, lat = self._to_wgs_t.transform(xu, yu)
        return float(lon), float(lat)

    def points_to_lonlat(self, pts: Sequence[Sequence[float]]) -> List[List[float]]:
        out = []
        for x, y in pts:
            lon, lat = self.to_lonlat(float(x), float(y))
            out.append([round(lon, 7), round(lat, 7)])
        return out

    def centroid(self) -> Tuple[float, float]:
        c = Polygon(self.polygon).centroid
        return float(c.x), float(c.y)

    def centroid_lonlat(self) -> Tuple[float, float]:
        cx, cy = self.centroid()
        return self.to_lonlat(cx, cy)


def build_local_frame(polygon_lonlat: Sequence[Sequence[float]]) -> LocalFrame:
    ring = [(float(p[0]), float(p[1])) for p in polygon_lonlat]
    if len(ring) > 1 and ring[0] == ring[-1]:
        ring = ring[:-1]
    if len(ring) < 3:
        raise ValueError("crop polygon needs at least 3 vertices")
    lon0, lat0 = ring[0]
    crs = CRS.from_proj4(f"+proj=aeqd +lat_0={lat0} +lon_0={lon0} +datum=WGS84 +units=m +no_defs")
    to_frame_t = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    to_wgs_t = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    poly_raw = np.array([list(to_frame_t.transform(lon, lat)) for lon, lat in ring], dtype=np.float64)
    poly_raw[0] = (0.0, 0.0)
    # Align primary edge A -> B horizontally (+x) so the orthophoto is straight and axis-aligned
    angle = math.atan2(float(poly_raw[1, 1]), float(poly_raw[1, 0]))
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    poly = np.empty_like(poly_raw)
    poly[:, 0] = poly_raw[:, 0] * cos_a + poly_raw[:, 1] * sin_a
    poly[:, 1] = -poly_raw[:, 0] * sin_a + poly_raw[:, 1] * cos_a
    poly[0] = (0.0, 0.0)
    return LocalFrame(
        origin_lonlat=(lon0, lat0),
        crs=crs,
        polygon=poly,
        polygon_lonlat=np.array(ring, dtype=np.float64),
        _to_frame_t=to_frame_t,
        _to_wgs_t=to_wgs_t,
        _cos_a=cos_a,
        _sin_a=sin_a,
    )


def load_corners(path: Path, frame: LocalFrame, cfg) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], str]:
    """Load corners.json -> (image points px, frame points m, note)."""
    import json

    if not path.is_file():
        return None, None, "corners.json not found"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return None, None, f"corners.json could not be read ({type(exc).__name__})"
    entries = data.get("points") if isinstance(data, dict) else None
    if not isinstance(entries, list) or len(entries) < int(cfg.get("georef.min_corner_points", 4)):
        return None, None, f"corners.json has fewer than {cfg.get('georef.min_corner_points', 4)} points"
    n = len(frame.polygon)
    img_pts: List[List[float]] = []
    frame_pts: List[List[float]] = []
    for entry in entries:
        try:
            px = entry["px"]
            vertex = int(entry.get("vertex", len(img_pts)))
            if not (0 <= vertex < n):
                continue
            img_pts.append([float(px[0]), float(px[1])])
            frame_pts.append([float(frame.polygon[vertex][0]), float(frame.polygon[vertex][1])])
        except (KeyError, TypeError, ValueError, IndexError):
            continue
    if len(img_pts) < int(cfg.get("georef.min_corner_points", 4)):
        return None, None, "corners.json has fewer valid image-to-vertex pairs"
    return np.array(img_pts, dtype=np.float64), np.array(frame_pts, dtype=np.float64), "corners.json loaded"


def _order_rect_corners(box: np.ndarray) -> np.ndarray:
    """Order 4 rect corners as TL, TR, BR, BL in the metric frame (y up)."""
    pts = np.asarray(box, dtype=np.float64).reshape(4, 2)
    order = np.argsort(-pts[:, 1])  # larger y first
    top = pts[order[:2]]
    bottom = pts[order[2:]]
    top = top[np.argsort(top[:, 0])]
    bottom = bottom[np.argsort(bottom[:, 0])]
    return np.array([top[0], top[1], bottom[1], bottom[0]], dtype=np.float64)


def _approximate_homography(image_size: Tuple[int, int], frame: LocalFrame, cfg) -> Tuple[np.ndarray, Dict[str, Any]]:
    w_img, h_img = int(image_size[0]), int(image_size[1])
    poly = frame.polygon.astype(np.float32)
    rect = cv2.minAreaRect(poly)
    box = _order_rect_corners(cv2.boxPoints(rect))
    img_corners = np.array([[0, 0], [w_img, 0], [w_img, h_img], [0, h_img]], dtype=np.float64)
    H = cv2.getPerspectiveTransform(img_corners.astype(np.float32), box.astype(np.float32))

    (cx, cy), (rw, rh), angle = rect
    long_side, short_side = max(rw, rh), min(rw, rh)
    aspect_rect = short_side / max(long_side, 1e-9)
    aspect_img = min(w_img, h_img) / max(w_img, h_img)
    poly_area = float(Polygon(frame.polygon).area)
    rect_area = max(rw * rh, 1e-9)
    fill_ratio = min(1.0, poly_area / rect_area)
    base = float(cfg.get("georef.approximate_base_error_m", 3.0))
    weight = float(cfg.get("georef.aspect_mismatch_weight_m", 0.5))
    aspect_penalty = weight * short_side * abs(aspect_rect - aspect_img)
    shape_penalty = weight * short_side * (1.0 - fill_ratio)
    position_error_m = base + aspect_penalty + shape_penalty
    info = {
        "mode": "approximate_rectangle",
        "label": "Approximate placement: photo assumed to frame the crop's axis-aligned bounding box (same orientation)",
        "approx": True,
        "approximate": True,
        "position_error_m": round(position_error_m, 2),
        "position_error_formula": "base + aspect_mismatch_weight * short_side * (|aspect_rect - aspect_img| + (1 - polygon/rect area))",
        "error_terms_m": {
            "base": round(base, 2),
            "aspect_mismatch": round(aspect_penalty, 2),
            "shape_mismatch": round(shape_penalty, 2),
        },
        "rect_short_side_m": round(float(short_side), 2),
        "rect_long_side_m": round(float(long_side), 2),
        "rect_angle_deg": round(float(angle), 2),
        "rect_fill_ratio": round(float(fill_ratio), 4),
        "image_aspect": round(float(aspect_img), 4),
        "rect_aspect": round(float(aspect_rect), 4),
        "position_error_note": (
            "Area positions come from an assumed rectangle fit, not from matched corners. "
            "Place error circles are estimates; pick corners for a measured error."
        ),
    }
    return H, info


@dataclass
class GeoRef:
    mode: str
    frame: LocalFrame
    image_size: Tuple[int, int]
    H_img_to_frame: np.ndarray
    H_frame_to_img: np.ndarray
    info: Dict[str, Any]

    def img_to_frame(self, pts) -> np.ndarray:
        return _apply_h(self.H_img_to_frame, pts)

    def frame_to_img(self, pts) -> np.ndarray:
        return _apply_h(self.H_frame_to_img, pts)

    def frame_to_lonlat(self, pts) -> List[List[float]]:
        return self.frame.points_to_lonlat(pts)

    def corner_to_image_px(self, x: float, y: float) -> Tuple[float, float]:
        p = self.frame_to_img([[x, y]])[0]
        return float(p[0]), float(p[1])


def build_georef(
    cfg,
    frame: LocalFrame,
    image_size: Tuple[int, int],
    corners: Optional[Tuple[np.ndarray, np.ndarray]] = None,
    corners_note: str = "",
) -> GeoRef:
    """Build the image <-> frame mapping, preferring matched corners."""
    w_img, h_img = int(image_size[0]), int(image_size[1])
    min_pts = int(cfg.get("georef.min_corner_points", 4))
    max_reproj = float(cfg.get("georef.max_reprojection_error_px", 12.0))
    ransac_px = float(cfg.get("georef.ransac_threshold_px", 3.0))

    if corners is not None and len(corners[0]) >= min_pts:
        img_pts, frame_pts = corners
        if len(img_pts) == 4:
            H, _mask = cv2.findHomography(img_pts.astype(np.float64), frame_pts.astype(np.float64), 0)
        else:
            H, _mask = cv2.findHomography(
                img_pts.astype(np.float64), frame_pts.astype(np.float64), cv2.RANSAC, ransac_px
            )
        if H is not None and np.all(np.isfinite(H)) and abs(np.linalg.det(H)) > 1e-15:
            H_inv = np.linalg.inv(H)
            fwd = _apply_h(H, img_pts) - frame_pts
            back = _apply_h(H_inv, frame_pts) - img_pts
            rms_m = float(np.sqrt(np.mean(np.sum(fwd ** 2, axis=1))))
            rms_px = float(np.sqrt(np.mean(np.sum(back ** 2, axis=1))))
            max_px = float(np.max(np.sqrt(np.sum(back ** 2, axis=1))))
            scale_m_per_px = float(math.sqrt(abs(np.linalg.det(H[:2, :2]))))
            if np.isfinite(rms_px) and rms_px <= max_reproj:
                position_error_m = rms_m + scale_m_per_px  # one source pixel rounding
                info = {
                    "mode": "corner_homography",
                    "label": f"Corner-matched homography ({len(img_pts)} points)",
                    "approx": False,
                    "approximate": False,
                    "source_points": int(len(img_pts)),
                    "corner_notes": corners_note,
                    "reprojection_rms_px": round(rms_px, 3),
                    "reprojection_max_px": round(max_px, 3),
                    "reprojection_rms_m": round(rms_m, 3),
                    "max_reprojection_error_px": max_reproj,
                    "ground_scale_m_per_px": round(scale_m_per_px, 5),
                    "position_error_m": round(position_error_m, 3),
                    "position_error_formula": "reprojection RMS (m) + one source pixel",
                    "position_error_note": "Measured from the matched corner points; covers the camera/planar assumption only.",
                }
                return GeoRef("corner_homography", frame, (w_img, h_img), H, H_inv, info)
            reject_reason = f"corner reprojection error {rms_px:.2f} px exceeds {max_reproj} px"
        else:
            reject_reason = "corner homography could not be solved"
        note = f"{reject_reason}; approximate placement used"
    else:
        note = corners_note or "no corners.json; approximate placement used"

    H_approx, info = _approximate_homography((w_img, h_img), frame, cfg)
    H_approx_inv = np.linalg.inv(H_approx)
    info["corner_notes"] = note
    info["source_points"] = 0
    info["reprojection_rms_px"] = None
    info["reprojection_max_px"] = None
    info["reprojection_rms_m"] = None
    return GeoRef("approximate_rectangle", frame, (w_img, h_img), H_approx, H_approx_inv, info)


# ---------------------------------------------------------------------------
# ortho rectification into the local frame
# ---------------------------------------------------------------------------
def _extent(frame: LocalFrame) -> List[float]:
    xs, ys = frame.polygon[:, 0], frame.polygon[:, 1]
    return [float(xs.min()), float(ys.min()), float(xs.max()), float(ys.max())]


def ortho_geometry(georef: GeoRef, cfg) -> Dict[str, Any]:
    xmin, ymin, xmax, ymax = _extent(georef.frame)
    s = float(cfg.get("georef.ortho_px_per_m", 20.0))
    width = max(8, int(round((xmax - xmin) * s)))
    height = max(8, int(round((ymax - ymin) * s)))
    H_o2f = np.array([[1.0 / s, 0.0, xmin], [0.0, -1.0 / s, ymax], [0.0, 0.0, 1.0]], dtype=np.float64)
    H_f2o = np.linalg.inv(H_o2f)
    H_i2o = H_f2o @ georef.H_img_to_frame
    return {
        "px_per_m": s,
        "extent_m": [round(xmin, 3), round(ymin, 3), round(xmax, 3), round(ymax, 3)],
        "size_px": [width, height],
        "H_ortho_to_frame": H_f2o,
        "H_frame_to_ortho": H_o2f,
        "H_img_to_ortho": H_i2o,
        "H_ortho_to_img": np.linalg.inv(H_i2o),
    }


def warp_to_ortho(image_bgr: np.ndarray, georef: GeoRef, geom: Dict[str, Any]) -> Tuple[np.ndarray, np.ndarray]:
    width, height = geom["size_px"]
    ortho = cv2.warpPerspective(
        image_bgr, geom["H_img_to_ortho"], (width, height),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0),
    )
    ones = np.full(image_bgr.shape[:2], 255, dtype=np.uint8)
    valid = cv2.warpPerspective(
        ones, geom["H_img_to_ortho"], (width, height),
        flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0,
    )
    return ortho, (valid > 0)


def polygon_mask(geom: Dict[str, Any], polygon_frame: np.ndarray) -> np.ndarray:
    """Boolean mask of the crop polygon on the ortho raster."""
    width, height = geom["size_px"]
    s = geom["px_per_m"]
    xmin, _ymin, _xmax, ymax = geom["extent_m"]
    pts = np.array([[round((float(x) - xmin) * s), round((ymax - float(y)) * s)] for x, y in polygon_frame], dtype=np.int32)
    mask = np.zeros((height, width), dtype=np.uint8)
    cv2.fillPoly(mask, [pts], 255)
    return mask > 0


def frame_to_ortho_px(geom: Dict[str, Any], x: float, y: float) -> Tuple[float, float]:
    s = geom["px_per_m"]
    xmin, _ymin, _xmax, ymax = geom["extent_m"]
    return (float(x) - xmin) * s, (ymax - float(y)) * s


def ortho_px_to_frame(geom: Dict[str, Any], px: float, py: float) -> Tuple[float, float]:
    s = geom["px_per_m"]
    xmin, _ymin, _xmax, ymax = geom["extent_m"]
    return xmin + float(px) / s, ymax - float(py) / s


def frame_region_px(geom: Dict[str, Any], x0: float, y0: float, x1: float, y1: float) -> Tuple[int, int, int, int]:
    """Pixel window (c0, r0, c1, r1) for a frame rectangle, clipped to the raster."""
    width, height = geom["size_px"]
    c0 = int(math.floor((x0 - geom["extent_m"][0]) * geom["px_per_m"] + 1e-9))
    c1 = int(math.ceil((x1 - geom["extent_m"][0]) * geom["px_per_m"] - 1e-9))
    r0 = int(math.floor((geom["extent_m"][3] - y1) * geom["px_per_m"] + 1e-9))
    r1 = int(math.ceil((geom["extent_m"][3] - y0) * geom["px_per_m"] - 1e-9))
    return max(0, c0), max(0, r0), min(width, c1), min(height, r1)


def _rect_intersects(a: Sequence[float], b: Sequence[float]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


def attach_tile_provenance(
    georef_obj: GeoRef,
    stage1: Dict[str, Any],
    stitch_manifest: Optional[Dict[str, Any]],
) -> None:
    """Attach source_tiles and pixel_bbox to Stage 1 zones and weak areas."""
    if not stitch_manifest or not stitch_manifest.get("tiles"):
        return
    tiles = [t for t in stitch_manifest["tiles"] if t.get("status") == "placed" and t.get("bbox_px")]
    # Stage 1 may resize image_bgr, so match using normalized [0..1] coords against georef_obj.image_size
    w_img, h_img = georef_obj.image_size
    if w_img <= 0 or h_img <= 0:
        return

    def _tiles_for_frame_rect(x0: float, y0: float, x1: float, y1: float) -> Tuple[List[str], List[int]]:
        corners_f = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        pts_px = georef_obj.frame_to_img(corners_f)
        px0 = max(0, int(round(float(np.min(pts_px[:, 0])))))
        py0 = max(0, int(round(float(np.min(pts_px[:, 1])))))
        px1 = min(w_img, int(round(float(np.max(pts_px[:, 0])))))
        py1 = min(h_img, int(round(float(np.max(pts_px[:, 1])))))
        nb = [px0 / w_img, py0 / h_img, px1 / w_img, py1 / h_img]
        hits = [t["tile_id"] for t in tiles if t.get("norm_bbox") and _rect_intersects(nb, t["norm_bbox"])]
        return hits, [px0, py0, px1, py1]

    for z in ((stage1.get("zones") or {}).get("list") or []):
        rect = z.get("rect_m")
        if rect and len(rect) == 4:
            hits, pb = _tiles_for_frame_rect(rect[0], rect[1], rect[2], rect[3])
            z["source_tiles"] = hits
            z["pixel_bbox"] = pb

    for a in (stage1.get("areas") or []):
        bb = a.get("bbox_m")
        if bb and len(bb) == 4:
            hits, pb = _tiles_for_frame_rect(bb[0], bb[1], bb[2], bb[3])
            a["source_tiles"] = hits
            a["pixel_bbox"] = pb


def export_geojsons(
    georef_obj: GeoRef,
    stage1: Dict[str, Any],
    stitch_manifest: Optional[Dict[str, Any]],
    out_dir: Path,
) -> Dict[str, str]:
    """Write field_boundary.geojson, tile_footprints.geojson, zone_locations.geojson, field_map.geojson."""
    from .util import write_json

    prov = {
        "georef_mode": georef_obj.mode,
        "approximate": bool(georef_obj.info.get("approximate", True)),
        "position_error_m": georef_obj.info.get("position_error_m"),
        "coordinate_note": "Derived from crop.kml polygon + local azimuthal-equidistant frame; approximate unless corners.json matched.",
    }

    # 1. Field boundary
    b_ll = georef_obj.frame_to_lonlat(georef_obj.frame.polygon)
    if b_ll and b_ll[0] != b_ll[-1]:
        b_ll.append(b_ll[0])
    boundary_feature = {
        "type": "Feature",
        "properties": {
            "feature_type": "field_boundary",
            "area_m2": (stage1.get("summary") or {}).get("crop_area_m2"),
            "acres": (stage1.get("summary") or {}).get("crop_area_acres"),
            **prov,
        },
        "geometry": {"type": "Polygon", "coordinates": [b_ll]},
    }
    boundary_fc = {"type": "FeatureCollection", "features": [boundary_feature]}
    write_json(out_dir / "field_boundary.geojson", boundary_fc)

    # 2. Tile footprints
    tile_features: List[Dict[str, Any]] = []
    w_img, h_img = georef_obj.image_size
    for t in ((stitch_manifest or {}).get("tiles") or []):
        nb = t.get("norm_bbox")
        if not nb or len(nb) != 4:
            continue
        px_corners = [
            [nb[0] * w_img, nb[1] * h_img],
            [nb[2] * w_img, nb[1] * h_img],
            [nb[2] * w_img, nb[3] * h_img],
            [nb[0] * w_img, nb[3] * h_img],
        ]
        fr_corners = georef_obj.img_to_frame(px_corners)
        ll_corners = georef_obj.frame_to_lonlat(fr_corners)
        if ll_corners and ll_corners[0] != ll_corners[-1]:
            ll_corners.append(ll_corners[0])
        c_ll = georef_obj.frame_to_lonlat([np.mean(fr_corners, axis=0)])[0]
        tile_features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "tile_footprint",
                "tile_id": t.get("tile_id"),
                "file": t.get("file"),
                "col": t.get("col"),
                "row": t.get("row"),
                "status": t.get("status"),
                "pixel_bbox": t.get("bbox_px"),
                "center_lonlat": c_ll,
                **prov,
            },
            "geometry": {"type": "Polygon", "coordinates": [ll_corners]},
        })
    tiles_fc = {"type": "FeatureCollection", "features": tile_features}
    write_json(out_dir / "tile_footprints.geojson", tiles_fc)

    # 3. Zone locations (6x6 zones + ranked priority areas)
    area_by_zone: Dict[str, Dict[str, Any]] = {}
    for a in (stage1.get("areas") or []):
        zid = str(a.get("zone_id") or "")
        if zid and zid not in area_by_zone:
            area_by_zone[zid] = a

    zone_features: List[Dict[str, Any]] = []
    for z in ((stage1.get("zones") or {}).get("list") or []):
        rect = z.get("rect_m")
        if not rect or len(rect) != 4:
            continue
        x0, y0, x1, y1 = rect
        fr_poly = [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]
        ll_poly = georef_obj.frame_to_lonlat(fr_poly)
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        c_ll = georef_obj.frame_to_lonlat([[cx, cy]])[0]
        ranked = area_by_zone.get(str(z.get("zone_id") or ""))
        zone_features.append({
            "type": "Feature",
            "properties": {
                "feature_type": "zone",
                "zone_id": z.get("zone_id"),
                "center_lonlat": c_ll,
                "center_local_m": [round(cx, 3), round(cy, 3)],
                "area_m2": round(abs((x1 - x0) * (y1 - y0)), 2),
                "green_pct": z.get("green_pct"),
                "yellow_pct": z.get("yellow_pct"),
                "brown_pct": z.get("brown_pct"),
                "poor_cell_count": z.get("poor_cell_count", 0),
                "priority_rank": ranked.get("rank") if ranked else None,
                "priority_score": ranked.get("priority_score") if ranked else None,
                "confidence": ranked.get("confidence") if ranked else "baseline",
                "source_tiles": z.get("source_tiles", []),
                "pixel_bbox": z.get("pixel_bbox", []),
                **prov,
            },
            "geometry": {"type": "Polygon", "coordinates": [ll_poly]},
        })
    zones_fc = {"type": "FeatureCollection", "features": zone_features}
    write_json(out_dir / "zone_locations.geojson", zones_fc)

    # 4. Combined field map
    field_map_fc = {
        "type": "FeatureCollection",
        "features": [boundary_feature] + tile_features + zone_features,
    }
    write_json(out_dir / "field_map.geojson", field_map_fc)
    return {
        "field_boundary": "field_boundary.geojson",
        "tile_footprints": "tile_footprints.geojson",
        "zone_locations": "zone_locations.geojson",
        "field_map": "field_map.geojson",
    }
