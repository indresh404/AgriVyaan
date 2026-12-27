"""Unit tests for surface dryness calibration (finger_feel and numeric LOO)."""
from __future__ import annotations

import json
from pathlib import Path

from engine.core.calibration import calibrate_surface_dryness


def _dryness_fixture():
    return {
        "cells": [
            {"cell_id": "c0", "zone_id": "Z1A", "x_m": 1.0, "y_m": 1.0, "dL": 15.0, "state": "likely dry"},
            {"cell_id": "c1", "zone_id": "Z1B", "x_m": 5.0, "y_m": 1.0, "dL": 2.0, "state": "ok"},
            {"cell_id": "c2", "zone_id": "Z2A", "x_m": 1.0, "y_m": 5.0, "dL": -15.0, "state": "likely wet"},
            {"cell_id": "c3", "zone_id": "Z2B", "x_m": 5.0, "y_m": 5.0, "dL": 18.0, "state": "likely dry"},
            {"cell_id": "c4", "zone_id": "Z3A", "x_m": 9.0, "y_m": 5.0, "dL": -2.0, "state": "ok"},
        ]
    }


def test_fewer_than_4_readings_stays_uncalibrated(tmp_path: Path):
    p = tmp_path / "ground_readings.json"
    p.write_text(json.dumps({
        "survey_date": "2026-12-24",
        "method": "finger_feel",
        "readings": [
            {"x_m": 1.0, "y_m": 1.0, "value": "dry"},
            {"x_m": 5.0, "y_m": 1.0, "value": "moist"},
            {"x_m": 1.0, "y_m": 5.0, "value": "wet"},
        ],
    }), encoding="utf-8")
    res = calibrate_surface_dryness(_dryness_fixture(), p)
    assert res["calibrated"] is False
    assert "add 4 to 10" in res["label"]
    assert res["matched_count"] == 3


def test_finger_feel_confusion_and_agreement(tmp_path: Path):
    p = tmp_path / "ground_readings.json"
    p.write_text(json.dumps({
        "survey_date": "2026-12-24",
        "method": "finger_feel",
        "image_id": "full_crop",
        "altitude_m": 25.0,
        "readings": [
            {"x_m": 1.0, "y_m": 1.0, "value": "dry"},
            {"x_m": 5.0, "y_m": 1.0, "value": "moist"},
            {"x_m": 1.0, "y_m": 5.0, "value": "wet"},
            {"x_m": 5.0, "y_m": 5.0, "value": "dry"},
            {"x_m": 9.0, "y_m": 5.0, "value": "dry"},
        ],
    }), encoding="utf-8")
    res = calibrate_surface_dryness(_dryness_fixture(), p, image_id="full_crop", altitude_m=25.0)
    assert res["calibrated"] is True
    assert res["agreed_count"] == 4
    assert res["label"] == "matched 4 of 5 readings"
    assert res["confusion"]["dry"]["dry"] == 2


def test_numeric_probe_loo_and_cross_image_guard(tmp_path: Path):
    p = tmp_path / "ground_readings.json"
    p.write_text(json.dumps({
        "survey_date": "2026-12-24",
        "method": "probe",
        "image_id": "full_crop",
        "altitude_m": 25.0,
        "readings": [
            {"x_m": 1.0, "y_m": 1.0, "value": 12.0, "unit": "cbar"},
            {"x_m": 5.0, "y_m": 1.0, "value": 24.0, "unit": "cbar"},
            {"x_m": 1.0, "y_m": 5.0, "value": 40.0, "unit": "cbar"},
            {"x_m": 5.0, "y_m": 5.0, "value": 9.0, "unit": "cbar"},
        ],
    }), encoding="utf-8")
    res = calibrate_surface_dryness(_dryness_fixture(), p, image_id="full_crop", altitude_m=25.0)
    assert res["calibrated"] is True
    assert "mae" in res["loo_error"]
    assert "rmse" in res["loo_error"]

    # Refused for different image or altitude
    diff_img = calibrate_surface_dryness(_dryness_fixture(), p, image_id="other_flight", altitude_m=25.0)
    assert diff_img["calibrated"] is False
    diff_alt = calibrate_surface_dryness(_dryness_fixture(), p, image_id="full_crop", altitude_m=45.0)
    assert diff_alt["calibrated"] is False
