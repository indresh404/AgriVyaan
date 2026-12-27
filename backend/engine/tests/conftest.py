"""Shared fixtures for the standalone engine tests.

All images and KML boundaries are generated here from known geometry, so the
expected areas and positions come from the construction, not from the code
under test. Weather fixtures are stored responses under tests/fixtures/.
"""
from __future__ import annotations

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Tuple

import cv2
import numpy as np
import pytest
from pyproj import CRS, Transformer

BACKEND = Path(__file__).resolve().parents[2]
ENGINE = BACKEND / "engine"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from engine.config import load_config  # noqa: E402

FIXED_NOW = datetime(2026, 12, 24, 9, 0, tzinfo=timezone.utc)
FIXED_FETCH_NOW = datetime(2026, 12, 24, 8, 30, tzinfo=timezone.utc)

# Local frame parameters used by the generated boundary.
ORIGIN_LON, ORIGIN_LAT = 82.18, 25.95
CROP_W_M, CROP_H_M = 30.0, 20.0
IMG_W, IMG_H = 600, 400          # 20 px per metre
YELLOW_BOX_PX = (440, 240, 560, 360)  # x0, y0, x1, y1 -> frame x 22..28, y 2..8


def local_frame_transformers() -> Tuple[Transformer, Transformer]:
    crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={ORIGIN_LAT} +lon_0={ORIGIN_LON} +datum=WGS84 +units=m +no_defs"
    )
    to_wgs = Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    to_local = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    return to_wgs, to_local


def write_rect_kml(path: Path, width_m: float = CROP_W_M, height_m: float = CROP_H_M) -> Dict[str, Any]:
    """Write a crop.kml for a local-frame rectangle with vertex A at the origin."""
    to_wgs, _to_local = local_frame_transformers()
    frame_pts = [(0.0, 0.0), (width_m, 0.0), (width_m, height_m), (0.0, height_m), (0.0, 0.0)]
    lonlat = [to_wgs.transform(x, y) for x, y in frame_pts]
    coords = " ".join(f"{lon:.8f},{lat:.8f},0" for lon, lat in lonlat)
    kml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document><name>Generated crop</name>'
        "<Placemark><name>Crop A</name><Polygon><outerBoundaryIs><LinearRing><coordinates>"
        + coords
        + "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark></Document></kml>"
    )
    path.write_text(kml, encoding="utf-8")
    return {"frame_pts": frame_pts, "lonlat": lonlat, "width_m": width_m, "height_m": height_m}


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def make_textured_bgr(width: int, height: int, seed: int) -> np.ndarray:
    """Green background with light sensor-like noise so the blur gate passes."""
    rng = np.random.default_rng(seed)
    base = np.zeros((height, width, 3), dtype=np.int16)
    base[:] = (40, 180, 60)  # BGR: RGB (60, 180, 40)
    noisy = np.clip(base + rng.integers(-18, 19, (height, width, 3)), 0, 255).astype(np.uint8)
    return noisy


def build_cfg(tmp_path: Path, overrides: Dict[str, Any] | None = None, *, soil: bool = True):
    """Config whose writable folders live under tmp_path; shared data stays real."""
    paths = {
        "inputs": str(tmp_path / "inputs"),
        "outputs": str(tmp_path / "outputs"),
        "store": str(tmp_path / "store"),
        "records": str(tmp_path / "records"),
    }
    for value in paths.values():
        Path(value).mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {"paths": paths}
    if overrides:
        for key, val in overrides.items():
            if isinstance(val, dict) and isinstance(data.get(key), dict):
                data[key] = {**data[key], **val}
            else:
                data[key] = val
    cfg = load_config(overrides=data)
    if soil:
        source = ENGINE / "records" / "soil_card.json"
        target = Path(paths["records"]) / "soil_card.json"
        if source.is_file() and not target.exists():
            shutil.copy2(source, target)
    return cfg


def write_synthetic_inputs(inputs_dir: Path) -> Dict[str, Any]:
    """30 m x 20 m crop image with one yellow patch at a known place."""
    inputs_dir.mkdir(parents=True, exist_ok=True)
    kml_info = write_rect_kml(inputs_dir / "crop.kml")
    write_json(
        inputs_dir / "crop.json",
        {"name": "Crop A", "crop": "potato", "acres": round(600.0 / 4046.8564224, 4), "survey_date": "unknown"},
    )
    image = make_textured_bgr(IMG_W, IMG_H, seed=3)
    x0, y0, x1, y1 = YELLOW_BOX_PX
    image[y0:y1, x0:x1] = (60, 215, 235)  # BGR: RGB (235, 215, 60), yellow class
    cv2.imwrite(str(inputs_dir / "full_crop.jpeg"), image)

    closeup = np.zeros((300, 300, 3), dtype=np.uint8)
    closeup[:] = (40, 180, 60)
    closeup[140:170, 140:170] = (20, 100, 150)  # RGB (150, 100, 20): brown spot inside the plant mask
    cv2.imwrite(str(inputs_dir / "closeup_1.png"), closeup)

    px_per_m = IMG_W / CROP_W_M
    truth_patch = {
        "x0_m": x0 / px_per_m,
        "x1_m": x1 / px_per_m,
        "y0_m": CROP_H_M - y1 / px_per_m,
        "y1_m": CROP_H_M - y0 / px_per_m,
    }
    truth_patch["area_m2"] = (truth_patch["x1_m"] - truth_patch["x0_m"]) * (truth_patch["y1_m"] - truth_patch["y0_m"])
    truth_patch["centroid_m"] = (
        (truth_patch["x0_m"] + truth_patch["x1_m"]) / 2.0,
        (truth_patch["y0_m"] + truth_patch["y1_m"]) / 2.0,
    )
    return {
        "kml": inputs_dir / "crop.kml",
        "crop": inputs_dir / "crop.json",
        "full": inputs_dir / "full_crop.jpeg",
        "closeup": inputs_dir / "closeup_1.png",
        "truth_patch": truth_patch,
        "kmL_info": kml_info,
        "px_per_m": px_per_m,
    }


def load_weather_fixture(fixtures_dir: Path, name: str) -> Dict[str, Any]:
    data = json.loads((fixtures_dir / name).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "hourly" not in data:
        payload = data.get("payload")
        if isinstance(payload, dict) and "hourly" in payload:
            data = payload
    return data


@pytest.fixture(scope="session")
def backend_dir() -> Path:
    return BACKEND


@pytest.fixture(scope="session")
def engine_dir() -> Path:
    return ENGINE


@pytest.fixture(scope="session")
def fixtures_dir() -> Path:
    return ENGINE / "tests" / "fixtures"


@pytest.fixture
def cfg_factory(tmp_path):
    def _make(overrides: Dict[str, Any] | None = None, *, soil: bool = True):
        return build_cfg(tmp_path, overrides, soil=soil)

    return _make


@pytest.fixture
def synthetic_inputs(tmp_path) -> Dict[str, Any]:
    return write_synthetic_inputs(tmp_path / "inputs")


@pytest.fixture
def synthetic_cfg(tmp_path, synthetic_inputs, cfg_factory):
    return cfg_factory()
