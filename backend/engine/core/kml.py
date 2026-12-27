"""KML parsing and geodesic measurements for the crop boundary.

Uses lxml when available (falls back to the standard library XML parser).
All areas are geodesic (pyproj.Geod, WGS84); planar areas in the local frame
are only used for grid work and are reported separately.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pyproj import Geod

try:  # lxml is listed in requirements-engine.txt
    from lxml import etree as _etree  # type: ignore
    _PARSER = "lxml"
except Exception:  # pragma: no cover - fallback path
    import xml.etree.ElementTree as _etree  # type: ignore
    _PARSER = "stdlib"

_GEOD = Geod(ellps="WGS84")


def _localname(tag: Any) -> str:
    if not isinstance(tag, str):
        return ""
    return tag.rsplit("}", 1)[-1]


def _find_all(root: Any, local: str) -> List[Any]:
    if _PARSER == "lxml":
        return list(root.iter("{*}%s" % local))
    return [el for el in root.iter() if _localname(el.tag) == local]


def _text(el: Any) -> str:
    return (el.text or "").strip() if el is not None else ""


def parse_coordinates(text: str) -> List[Tuple[float, float]]:
    """Parse a KML coordinate string (lon,lat[,alt] tuples separated by space)."""
    coords: List[Tuple[float, float]] = []
    for tuple_text in text.replace("\n", " ").replace("\t", " ").split():
        parts = tuple_text.split(",")
        if len(parts) < 2:
            continue
        try:
            lon, lat = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        coords.append((lon, lat))
    return coords


def _open_ring(ring: List[Tuple[float, float]]) -> List[Tuple[float, float]]:
    if len(ring) > 1 and ring[0] == ring[-1]:
        return ring[:-1]
    return ring


def parse_kml(path: Path | str) -> Dict[str, Any]:
    """Return document name, polygons (outer rings, lon/lat) and point placemarks."""
    path = Path(path)
    raw = path.read_bytes()
    if _PARSER == "lxml":
        root = _etree.fromstring(raw, parser=_etree.XMLParser(recover=True, huge_tree=True))
    else:
        root = _etree.fromstring(raw)

    doc_names = [_text(n) for n in _find_all(root, "name")]
    document_name = doc_names[0] if doc_names else path.stem

    placemarks: List[Dict[str, Any]] = []
    for pm in _find_all(root, "Placemark"):
        name_nodes = [c for c in pm if _localname(c.tag) == "name"]
        name = _text(name_nodes[0]) if name_nodes else ""
        rings: List[Tuple[str, List[Tuple[float, float]]]] = []
        for poly_el in [c for c in pm if _localname(c.tag) == "Polygon"]:
            outer = [c for c in poly_el if _localname(c.tag) == "outerBoundaryIs"]
            inner = [c for c in poly_el if _localname(c.tag) == "innerBoundaryIs"]
            for holder, kind in [(o, "outer") for o in outer] + [(i, "inner") for i in inner]:
                for coord_el in _find_all(holder, "coordinates"):
                    ring = parse_coordinates(_text(coord_el))
                    if ring:
                        rings.append((kind, ring))
        for point_el in [c for c in pm if _localname(c.tag) == "Point"]:
            for coord_el in _find_all(point_el, "coordinates"):
                pts = parse_coordinates(_text(coord_el))
                if pts:
                    placemarks.append({"name": name, "kind": "point", "lon": pts[0][0], "lat": pts[0][1]})
        if rings:
            outers = [r for k, r in rings if k == "outer"]
            if outers:
                placemarks.append({
                    "name": name,
                    "kind": "polygon",
                    "outer": outers[0],
                    "holes": [r for k, r in rings if k == "inner"],
                })

    polygons = [p for p in placemarks if p["kind"] == "polygon"]
    points = [p for p in placemarks if p["kind"] == "point"]
    return {
        "parser": _PARSER,
        "document_name": document_name,
        "placemarks": placemarks,
        "polygons": polygons,
        "points": points,
    }


def geodesic_area_perimeter(polygon_lonlat: List[Tuple[float, float]]) -> Tuple[float, float]:
    """Geodesic area (m^2, positive) and perimeter (m) of a closed ring."""
    ring = list(polygon_lonlat)
    if len(ring) < 3:
        return 0.0, 0.0
    if ring[0] != ring[-1]:
        ring.append(ring[0])
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    area, perimeter = _GEOD.polygon_area_perimeter(lons, lats)
    return abs(float(area)), abs(float(perimeter))


def largest_polygon(kml: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Pick the polygon placemark with the largest geodesic area."""
    best = None
    best_area = -1.0
    for pm in kml.get("polygons", []):
        ring = _open_ring(pm["outer"])
        if len(ring) < 3:
            continue
        area, _ = geodesic_area_perimeter(ring)
        if area > best_area:
            best_area = area
            best = {"name": pm.get("name") or "crop", "ring": ring, "area_m2": area}
    return best


def polygon_summary(polygon_lonlat: List[Tuple[float, float]]) -> Dict[str, Any]:
    """Geodesic area, perimeter, planar centroid and bounding box of a ring."""
    ring = _open_ring(list(polygon_lonlat))
    area, perimeter = geodesic_area_perimeter(ring)
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    centroid = _ring_centroid(ring)
    return {
        "polygon_lonlat": [[float(x), float(y)] for x, y in ring],
        "closed_ring_lonlat": [[float(x), float(y)] for x, y in ring + [ring[0]]],
        "vertex_count": len(ring),
        "geodesic_area_m2": round(area, 2),
        "geodesic_area_acres": round(area / 4046.8564224, 4),
        "geodesic_area_hectares": round(area / 10000.0, 5),
        "perimeter_m": round(perimeter, 2),
        "centroid_lonlat": [round(centroid[0], 7), round(centroid[1], 7)],
        "bbox_lonlat": [min(lons), min(lats), max(lons), max(lats)],
    }


def _ring_centroid(ring: List[Tuple[float, float]]) -> Tuple[float, float]:
    """Area-weighted centroid in lon/lat (adequate for a small crop polygon)."""
    n = len(ring)
    if n == 0:
        return (0.0, 0.0)
    if n < 3:
        return (sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n)
    # Shift to the first vertex so large lon/lat values do not cancel in the
    # shoelace sums (a naive formula misplaces the centroid by tens of metres).
    x_ref, y_ref = ring[0]
    twice_area = 0.0
    cx = 0.0
    cy = 0.0
    for i in range(n):
        x0, y0 = ring[i][0] - x_ref, ring[i][1] - y_ref
        x1, y1 = ring[(i + 1) % n][0] - x_ref, ring[(i + 1) % n][1] - y_ref
        cross = x0 * y1 - x1 * y0
        twice_area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    if abs(twice_area) < 1e-18:
        return (sum(p[0] for p in ring) / n, sum(p[1] for p in ring) / n)
    return (x_ref + cx / (3.0 * twice_area), y_ref + cy / (3.0 * twice_area))


def compare_acres(kml_acres: float, entered_acres: Optional[float]) -> Dict[str, Any]:
    """Compare the KML-derived acres with the acres entered in crop.json."""
    if entered_acres is None:
        return {
            "entered_acres": None,
            "kml_acres": round(kml_acres, 4),
            "difference_pct": None,
            "note": "acres not entered in crop.json; KML area used",
        }
    entered = float(entered_acres)
    diff_pct = None if entered <= 0 else abs(kml_acres - entered) / entered * 100.0
    note = "acres agree with the KML area"
    if diff_pct is not None and diff_pct > 5.0:
        note = "entered acres differ from the KML area by more than 5%; both values are shown"
    return {
        "entered_acres": round(entered, 4),
        "kml_acres": round(kml_acres, 4),
        "difference_pct": None if diff_pct is None else round(diff_pct, 2),
        "note": note,
    }
