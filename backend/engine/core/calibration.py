"""Calibration of surface dryness against optional ground readings.

Reads `inputs/ground_readings.json` (or a file passed via `--readings`).
- Fewer than 4 matched readings -> "uncalibrated: add 4 to 10 ground readings".
- finger_feel -> confusion table and share of matches ("matched X of Y readings").
- probe / oven_dry -> linear fit from dL to reading with leave-one-out error.
Fits are tied to the survey image and altitude and are never extrapolated
across different cameras, heights, soils, or lighting.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from .util import read_json, rnd

MIN_CALIBRATION_READINGS = 4

_STATE_TO_FEEL = {
    "likely dry": "dry",
    "ok": "moist",
    "likely wet": "wet",
}

CALIBRATION_STEPS = [
    "Pick 4 to 10 bare-soil cells across dry, medium, and wet spots.",
    "At each spot, press soil 2 cm deep by hand or probe.",
    "Record x_m, y_m (or lat, lon) and value (dry/moist/wet or probe number).",
    "Save to engine/inputs/ground_readings.json and re-run.",
]


def _nearest_visible_cell(cells: List[Dict[str, Any]], x_m: Optional[float], y_m: Optional[float]) -> Optional[Dict[str, Any]]:
    if x_m is None or y_m is None:
        return None
    vis = [c for c in cells if c.get("state") != "soil not visible" and c.get("dL") is not None]
    if not vis:
        return None
    best = min(vis, key=lambda c: math.hypot(float(c["x_m"]) - float(x_m), float(c["y_m"]) - float(y_m)))
    return best


def _resolve_reading_xy(r: Dict[str, Any], frame: Any = None) -> Tuple[Optional[float], Optional[float]]:
    if r.get("x_m") is not None and r.get("y_m") is not None:
        return float(r["x_m"]), float(r["y_m"])
    if frame is not None and r.get("lat") is not None and r.get("lon") is not None:
        try:
            x, y = frame.from_lonlat(float(r["lon"]), float(r["lat"]))
            return float(x), float(y)
        except Exception:
            return None, None
    return None, None


def _fit_linear(dls: np.ndarray, vals: np.ndarray) -> Tuple[float, float]:
    if np.std(dls) < 1e-6:
        return 0.0, float(np.mean(vals))
    slope, intercept = np.polyfit(dls, vals, 1)
    return float(slope), float(intercept)


def _loo_linear_error(dls: np.ndarray, vals: np.ndarray) -> Dict[str, float]:
    errs: List[float] = []
    n = len(dls)
    for i in range(n):
        mask = np.ones(n, dtype=bool)
        mask[i] = False
        slope, intercept = _fit_linear(dls[mask], vals[mask])
        pred = slope * dls[i] + intercept
        errs.append(float(pred - vals[i]))
    arr = np.asarray(errs, dtype=np.float64)
    return {
        "mae": rnd(float(np.mean(np.abs(arr))), 3),
        "rmse": rnd(float(np.sqrt(np.mean(arr ** 2))), 3),
    }


def calibrate_surface_dryness(
    dryness: Dict[str, Any],
    readings_path: Optional[Path],
    *,
    frame: Any = None,
    image_id: str = "full_crop",
    altitude_m: Optional[float] = None,
) -> Dict[str, Any]:
    """Match ground readings to visible soil cells and compute agreement or LOO fit."""
    if readings_path is None or not Path(readings_path).is_file():
        return {
            "calibrated": False,
            "status": "uncalibrated",
            "label": "uncalibrated: add 4 to 10 ground readings",
            "matched_count": 0,
            "method": None,
            "steps": CALIBRATION_STEPS,
            "matches": [],
        }

    doc = read_json(Path(readings_path), None)
    if not isinstance(doc, dict) or not isinstance(doc.get("readings"), list):
        return {
            "calibrated": False,
            "status": "uncalibrated",
            "label": "uncalibrated: add 4 to 10 ground readings",
            "matched_count": 0,
            "method": None,
            "error": "ground_readings.json could not be parsed",
            "steps": CALIBRATION_STEPS,
            "matches": [],
        }

    # Guard against applying readings from a different image or altitude
    rec_img = doc.get("image_id")
    rec_alt = doc.get("altitude_m")
    if rec_img and str(rec_img) != str(image_id):
        return {
            "calibrated": False,
            "status": "uncalibrated",
            "label": "uncalibrated: readings belong to a different image",
            "matched_count": 0,
            "method": doc.get("method"),
            "steps": CALIBRATION_STEPS,
            "matches": [],
        }
    if rec_alt is not None and altitude_m is not None and abs(float(rec_alt) - float(altitude_m)) > 2.0:
        return {
            "calibrated": False,
            "status": "uncalibrated",
            "label": "uncalibrated: readings belong to a different altitude",
            "matched_count": 0,
            "method": doc.get("method"),
            "steps": CALIBRATION_STEPS,
            "matches": [],
        }

    method = str(doc.get("method") or "finger_feel").lower()
    cells = dryness.get("cells") or []
    matches: List[Dict[str, Any]] = []
    for idx, r in enumerate(doc.get("readings") or []):
        if not isinstance(r, dict):
            continue
        xm, ym = _resolve_reading_xy(r, frame=frame)
        cell = _nearest_visible_cell(cells, xm, ym)
        if cell is None:
            continue
        matches.append({
            "index": idx + 1,
            "cell_id": cell["cell_id"],
            "zone_id": cell.get("zone_id"),
            "x_m": round(float(xm), 2),
            "y_m": round(float(ym), 2),
            "dL": float(cell["dL"]),
            "image_state": cell["state"],
            "reading_value": r.get("value"),
            "unit": r.get("unit", ""),
            "note": r.get("note", ""),
        })

    if len(matches) < MIN_CALIBRATION_READINGS:
        return {
            "calibrated": False,
            "status": "uncalibrated",
            "label": "uncalibrated: add 4 to 10 ground readings",
            "matched_count": len(matches),
            "method": method,
            "survey_date": doc.get("survey_date"),
            "steps": CALIBRATION_STEPS,
            "matches": matches,
        }

    if method == "finger_feel":
        labels = ("dry", "moist", "wet")
        confusion = {img_l: {gt_l: 0 for gt_l in labels} for img_l in labels}
        agreed = 0
        for m in matches:
            pred = _STATE_TO_FEEL.get(m["image_state"], "moist")
            gt = str(m["reading_value"] or "").strip().lower()
            if gt not in labels:
                continue
            confusion[pred][gt] += 1
            if pred == gt:
                agreed += 1
            m["predicted_feel"] = pred
            m["matched"] = (pred == gt)
        total_eval = sum(sum(row.values()) for row in confusion.values())
        share = round(agreed / max(1, total_eval), 3)
        return {
            "calibrated": True,
            "status": "calibrated",
            "label": f"matched {agreed} of {total_eval} readings",
            "matched_count": total_eval,
            "agreed_count": agreed,
            "agreement_share": share,
            "method": method,
            "survey_date": doc.get("survey_date"),
            "image_id": image_id,
            "altitude_m": altitude_m,
            "confusion": confusion,
            "matches": matches,
        }

    # Numeric calibration (probe / oven_dry)
    num_matches = []
    for m in matches:
        try:
            val = float(m["reading_value"])
            num_matches.append((m, val))
        except (TypeError, ValueError):
            continue
    if len(num_matches) < MIN_CALIBRATION_READINGS:
        return {
            "calibrated": False,
            "status": "uncalibrated",
            "label": "uncalibrated: add 4 to 10 ground readings",
            "matched_count": len(num_matches),
            "method": method,
            "steps": CALIBRATION_STEPS,
            "matches": matches,
        }

    dls = np.array([m["dL"] for m, _ in num_matches], dtype=np.float64)
    vals = np.array([v for _, v in num_matches], dtype=np.float64)
    slope, intercept = _fit_linear(dls, vals)
    loo = _loo_linear_error(dls, vals)
    unit = str(num_matches[0][0].get("unit") or "")
    return {
        "calibrated": True,
        "status": "calibrated",
        "label": f"calibrated ({len(num_matches)} readings, LOO MAE {loo['mae']} {unit})".strip(),
        "matched_count": len(num_matches),
        "method": method,
        "unit": unit,
        "survey_date": doc.get("survey_date"),
        "image_id": image_id,
        "altitude_m": altitude_m,
        "fit": {"type": "linear", "slope": rnd(slope, 4), "intercept": rnd(intercept, 4)},
        "loo_error": loo,
        "matches": matches,
        "note": "Valid for this image and altitude only. Never extrapolate to other soils or lighting.",
    }
