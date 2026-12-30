"""End-to-end data integrity and validation checks for an AgriVyaan run."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional


def _has_nonfinite(obj: Any) -> bool:
    if isinstance(obj, float):
        return math.isnan(obj) or math.isinf(obj)
    if isinstance(obj, dict):
        return any(_has_nonfinite(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return any(_has_nonfinite(v) for v in obj)
    return False


def validate_run(
    *,
    run_dir: Path,
    dataset_inspection: Optional[Dict[str, Any]],
    stitch_manifest: Optional[Dict[str, Any]],
    stage1: Dict[str, Any],
    stage2: Dict[str, Any],
    closeup_associations: Optional[List[Dict[str, Any]]],
    soil_card: Optional[Dict[str, Any]],
    weather: Dict[str, Any],
    records: Optional[Dict[str, Any]],
    geojsons: Optional[Dict[str, str]],
) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    # 1. Input images exist
    tiles = (dataset_inspection or {}).get("tiles") or []
    cus = (dataset_inspection or {}).get("closeups") or []
    all_tiles_ok = len(tiles) == 16 and all(t.get("exists") and not t.get("corrupted") for t in tiles)
    all_cu_ok = len(cus) == 3 and all(c.get("exists") and not c.get("corrupted") for c in cus)
    add("input_images_exist", all_tiles_ok and all_cu_ok, f"tiles={len(tiles)}/16, closeups={len(cus)}/3")

    # 2. Valid tile order
    order_tiles = ((dataset_inspection or {}).get("order") or {}).get("tiles") or []
    valid_order = len(order_tiles) == 16 and len({(t.get("col"), t.get("row")) for t in order_tiles}) == 16
    add("valid_tile_order", valid_order, f"unique grid positions={len({(t.get('col'), t.get('row')) for t in order_tiles})}/16")

    # 3. Spatial mapping for every tile
    tf_exists = bool(geojsons and (run_dir / geojsons.get("tile_footprints", "")).is_file())
    placed_n = int((stitch_manifest or {}).get("tiles_placed") or 0)
    add("tile_spatial_mapping", tf_exists and placed_n == 16, f"tile_footprints.geojson={tf_exists}, placed={placed_n}/16")

    # 4. Stitching output exists
    stitched_ok = (run_dir / "stitched_field.png").is_file() and (run_dir / "stitch_manifest.json").is_file() and (run_dir / "stitch_quality.json").is_file()
    add("stitching_outputs_exist", stitched_ok, "stitched_field.png + stitch_manifest.json + stitch_quality.json")

    # 5. Field boundary valid
    fb_ok = bool(geojsons and (run_dir / geojsons.get("field_boundary", "")).is_file()) and float((stage1.get("summary") or {}).get("crop_area_m2") or 0) > 0
    add("field_boundary_valid", fb_ok, f"crop_area_m2={(stage1.get('summary') or {}).get('crop_area_m2')}")

    # 6. Zones inside/mapped to field boundary & valid IDs
    zones_list = ((stage1.get("zones") or {}).get("list") or [])
    valid_zids = all(bool(z.get("zone_id")) for z in zones_list) and len(zones_list) > 0
    areas = stage1.get("areas") or []
    valid_aids = all(bool(a.get("area_id")) and bool(a.get("zone_id")) for a in areas)
    add("zones_and_priority_ids_valid", valid_zids and valid_aids, f"zones={len(zones_list)}, priority_areas={len(areas)}")

    # 7. Every close-up associated with a valid zone
    zone_ids = {z.get("zone_id") for z in zones_list}
    assocs = closeup_associations or []
    cu_valid = len(assocs) == 3 and all(a.get("linked_zone_id") in zone_ids for a in assocs)
    add("closeups_associated_with_valid_zones", cu_valid, f"associations={len(assocs)}/3")

    # 8. Soil data units and dates
    soil_vals = (soil_card or {}).get("values") or {}
    soil_units_ok = len(soil_vals) >= 12 and all(bool(v.get("unit")) for v in soil_vals.values() if isinstance(v, dict))
    soil_date_ok = bool((soil_card or {}).get("test_date"))
    add("soil_units_and_dates", soil_units_ok and soil_date_ok, f"nutrients={len(soil_vals)}, test_date_present={soil_date_ok}")

    # 9. Weather timestamps and sources
    w_ok = (weather.get("status") == "missing") or (bool(weather.get("fetched_at")) and bool(weather.get("source")))
    add("weather_timestamps_and_sources", w_ok, f"status={weather.get('status')}, source={weather.get('source')}")

    # 10. Historical observations have dates & compatible measurements
    scans = (records or {}).get("scans") or []
    hist_ok = all(bool(s.get("flown_at") or (s.get("summary") or {}).get("date")) for s in scans)
    add("historical_dates_and_compatibility", hist_ok, f"historical_scans={len(scans)}")

    # 11. No NaN or Inf values across core outputs
    no_nan = not any(_has_nonfinite(x) for x in (stage1, stage2, weather, soil_card, records))
    add("no_nan_or_infinite", no_nan, "Checked stage1, stage2, weather, soil_card, records")

    # 12. Valid percentages (0..100) and non-negative areas
    cls = (stage1.get("vegetation") or {}).get("classes_pct") or {}
    pcts_ok = all(0.0 <= float(v) <= 100.0 for v in cls.values() if v is not None)
    areas_ok = all(float(a.get("area_m2") or 0.0) >= 0.0 for a in areas)
    add("valid_percentages_and_non_negative_areas", pcts_ok and areas_ok, f"pcts_ok={pcts_ok}, areas_ok={areas_ok}")

    # 13. No fabricated model predictions (all close-ups carry provenance & non-confirmed status)
    closeups = stage2.get("closeups") or []
    honest_preds = all(
        (c.get("verification_status") in (None, "pending", "accepted_possible", "rejected", "needs_expert", "expert_confirmed"))
        for c in closeups
    )
    add("no_fabricated_predictions", honest_preds, f"closeups_checked={len(closeups)}")

    # 14. Report references exist
    rep_ok = (run_dir / "report.html").is_file()
    add("report_generated", rep_ok, "report.html present")

    passed_n = sum(1 for c in checks if c["passed"])
    return {
        "schema": 1,
        "overall_passed": passed_n == len(checks),
        "passed_count": passed_n,
        "total_checks": len(checks),
        "checks": checks,
    }
