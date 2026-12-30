"""Tests for 4x4 tile stitching, GeoJSON export, and data integrity validation."""
from __future__ import annotations

import json
from pathlib import Path

from engine.config import load_config
from engine.core import georef as geo_mod
from engine.core import stitch as stitch_mod
from engine.core import validate_run as val_mod


def test_stitch_dataset_and_quality(tmp_path: Path) -> None:
    cfg = load_config()
    ds = cfg.inputs_dir / "dataset"
    res = stitch_mod.stitch_dataset(ds, tmp_path)
    assert (tmp_path / "stitched_field.png").is_file()
    assert (tmp_path / "stitched_field_preview.png").is_file()
    assert (tmp_path / "stitch_manifest.json").is_file()
    assert (tmp_path / "stitch_quality.json").is_file()
    assert res["manifest"]["tiles_placed"] == 16
    assert res["manifest"]["tiles_missing"] == 0
    assert res["quality"]["completeness_pct"] == 100.0
    assert res["quality"]["method"] == "documented_grid_fallback"


def test_latest_run_outputs_and_integrity() -> None:
    cfg = load_config()
    run_dir = cfg.outputs_dir / "run_20261230_065340_edde"
    for fname in (
        "stitched_field.png",
        "stitched_field_preview.png",
        "stitch_manifest.json",
        "stitch_quality.json",
        "field_boundary.geojson",
        "tile_footprints.geojson",
        "zone_locations.geojson",
        "field_map.geojson",
        "closeup_associations.json",
        "data_integrity.json",
        "report.html",
    ):
        assert (run_dir / fname).is_file(), f"Missing {fname}"
    integrity = json.loads((run_dir / "data_integrity.json").read_text(encoding="utf-8"))
    assert integrity["overall_passed"] is True
    assert integrity["passed_count"] == integrity["total_checks"]
