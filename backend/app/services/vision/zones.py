"""Zone grid and geo helpers (pure functions).

Zones use fixed IDs derived from grid position so they are stable across scans.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from shapely.geometry import Polygon, box, mapping, shape
from shapely.ops import transform as shapely_transform


@dataclass
class Zone:
    zone_id: str
    row: int
    col: int
    polygon_geojson: Dict[str, Any]  # WGS84
    centroid_lat: float
    centroid_lon: float


def compute_gsd_m(
    *,
    sensor_width_mm: float,
    altitude_m: float,
    focal_length_mm: float,
    image_width_px: int,
) -> float:
    """Ground Sampling Distance in meters/pixel.

    GSD = (sensor_width * altitude) / (focal_length * image_width)
    Units cancel when sensor_width and focal_length share the same unit.
    """
    if focal_length_mm <= 0 or image_width_px <= 0:
        raise ValueError("focal_length_mm and image_width_px must be > 0")
    return (sensor_width_mm * altitude_m) / (focal_length_mm * image_width_px)


def _utm_epsg_for_lon_lat(lon: float, lat: float) -> int:
    zone = int((lon + 180) / 6) + 1
    if lat >= 0:
        return 32600 + zone
    return 32700 + zone


def _projector(lon: float, lat: float):
    """Return (to_m, to_wgs84) transforms using pyproj."""
    from pyproj import Transformer

    epsg = _utm_epsg_for_lon_lat(lon, lat)
    to_m = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True).transform
    to_wgs84 = Transformer.from_crs(f"EPSG:{epsg}", "EPSG:4326", always_xy=True).transform
    return to_m, to_wgs84


def build_zone_grid(boundary_geojson: Dict[str, Any], zone_size_m: float = 7.5) -> List[Zone]:
    """Build a fixed grid of square zones over a field boundary.

    boundary_geojson: GeoJSON Polygon or MultiPolygon in WGS84.
    Returns zones whose polygons intersect the boundary.
    """
    geom = shape(boundary_geojson)
    if geom.is_empty:
        return []
    centroid = geom.centroid
    to_m, to_wgs84 = _projector(centroid.x, centroid.y)
    geom_m = shapely_transform(to_m, geom)
    minx, miny, maxx, maxy = geom_m.bounds

    zones: List[Zone] = []
    row = 0
    y = miny
    # limit to avoid runaway grids
    max_cells = 2000
    while y < maxy and len(zones) < max_cells:
        col = 0
        x = minx
        while x < maxx and len(zones) < max_cells:
            cell = box(x, y, x + zone_size_m, y + zone_size_m)
            inter = cell.intersection(geom_m)
            if not inter.is_empty and inter.area >= (zone_size_m * zone_size_m) * 0.1:
                cell_wgs = shapely_transform(to_wgs84, cell)
                c = cell_wgs.centroid
                zones.append(Zone(
                    zone_id=f"r{row}_c{col}",
                    row=row,
                    col=col,
                    polygon_geojson=mapping(cell_wgs),
                    centroid_lat=float(c.y),
                    centroid_lon=float(c.x),
                ))
            col += 1
            x += zone_size_m
        row += 1
        y += zone_size_m
    return zones


def assign_point_to_zone(lat: float, lon: float, zones: List[Zone]) -> Optional[str]:
    """Return zone_id containing the point, or nearest zone within a small tolerance."""
    from shapely.geometry import Point
    pt = Point(lon, lat)
    # exact containment
    for z in zones:
        poly = shape(z.polygon_geojson)
        if poly.contains(pt):
            return z.zone_id
    # nearest by centroid (fallback)
    if not zones:
        return None
    best = min(zones, key=lambda z: (z.centroid_lat - lat) ** 2 + (z.centroid_lon - lon) ** 2)
    return best.zone_id


def footprint_polygon(
    *,
    lat: float,
    lon: float,
    altitude_m: float,
    sensor_width_mm: float,
    sensor_height_mm: float,
    focal_length_mm: float,
    image_width_px: int,
    image_height_px: int,
) -> Dict[str, Any]:
    """Approximate image footprint on ground as a WGS84 GeoJSON polygon (axis-aligned, no yaw)."""
    gsd = compute_gsd_m(
        sensor_width_mm=sensor_width_mm,
        altitude_m=altitude_m,
        focal_length_mm=focal_length_mm,
        image_width_px=image_width_px,
    )
    width_m = gsd * image_width_px
    height_m = gsd * image_height_px
    to_m, to_wgs84 = _projector(lon, lat)
    # project center
    from pyproj import Transformer
    cx, cy = to_m(lon, lat)
    half_w, half_h = width_m / 2.0, height_m / 2.0
    poly_m = box(cx - half_w, cy - half_h, cx + half_w, cy + half_h)
    poly = shapely_transform(to_wgs84, poly_m)
    return mapping(poly)
