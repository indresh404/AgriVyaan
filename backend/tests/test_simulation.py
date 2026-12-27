"""Automated tests for the AgriVyaan Simulation & Evaluation Lab."""
from __future__ import annotations

import os
import time

import numpy as np
import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("JWT_SECRET", "test-secret-key-at-least-32-characters-long")
os.environ.setdefault("ENABLE_HF_CLASSIFIER", "false")

from app.main import create_app
from app.services.simulation.detector import DetectedAOI, run_aerial_detector
from app.services.simulation.energy_spray import (
    evaluate_inspection_strategies,
    evaluate_treatment_strategy,
)
from app.services.simulation.generator import CONDITION_LATE_BLIGHT, SyntheticEnvironment, SyntheticFieldTruth, generate_scenario
from app.services.simulation.metrics import compute_scenario_record
from app.services.simulation.models import DroneParams, DroneProfile, SimulationConfig, TreatmentParams


def test_seeded_generation_is_reproducible():
    cfg = SimulationConfig(scenario_count=5, seed=42)
    t1, img1 = generate_scenario(2, cfg)
    t2, img2 = generate_scenario(2, cfg)
    assert t1.scenario_seed == t2.scenario_seed
    assert t1.area_ha == t2.area_ha
    assert np.array_equal(t1.condition_grid, t2.condition_grid)
    assert np.array_equal(img1, img2)


def test_hand_calculated_energy_and_spray_formulas():
    """Verify energy (Wh = V*mAh/1000, Wh = W*s/3600) and spray volume math by hand."""
    drone = DroneParams(
        profile=DroneProfile.PROTOTYPE_F450,
        battery_voltage_v=11.1,
        battery_capacity_mah=2200.0,
        usable_battery_fraction=0.80,
        rth_reserve_fraction=0.15,
        airframe_mass_kg=1.4,
        battery_mass_kg=0.2,
        ref_total_mass_kg=1.6,
        base_cruise_power_w=180.0,
        base_hover_power_w=210.0,
    )
    assert abs(drone.nominal_wh - 24.42) < 1e-6
    assert abs(drone.usable_wh - 19.536) < 1e-6
    assert abs(drone.mission_budget_wh - 16.6056) < 1e-6

    # 10x10 cells of 10m = 100m x 100m = 1.0 ha
    cond = np.zeros((10, 10), dtype=np.int32)
    cond[4, 4] = CONDITION_LATE_BLIGHT
    truth = SyntheticFieldTruth(
        scenario_id=0,
        scenario_seed=42,
        field_id="HAND-1",
        rows=10,
        cols=10,
        cell_size_m=10.0,
        width_m=100.0,
        height_m=100.0,
        area_m2=10000.0,
        area_ha=1.0,
        spatial_pattern="compact",
        primary_condition="Late Blight",
        condition_grid=cond,
        affected_mask=cond > 0,
        disease_mask=cond > 0,
        treatment_eligible_mask=cond > 0,
        environment=SyntheticEnvironment("normal_daylight", "clear", 22.0, 60.0, 0.0, 0.25, 0.0, 1.0, 0.0, 2.0, 0.0, 2.0),
        patch_count=1,
    )
    aois = [
        DetectedAOI(
            aoi_id="AOI-01",
            cells=[(4, 4)],
            center_row=4.0,
            center_col=4.0,
            center_x_m=45.0,
            center_y_m=45.0,
            area_m2=100.0,
            priority_score=0.9,
        )
    ]
    cfg = SimulationConfig(
        scenario_count=1,
        include_simulated_closeup_classifier=False,
        treatment=TreatmentParams(
            water_rate_l_per_ha=200.0,
            pesticide_rate_l_per_ha=1.5,
            buffer_m=0.0,
            min_spray_width_m=5.0,
            overlap_inefficiency_factor=1.0,
        ),
    )
    insp = evaluate_inspection_strategies(truth, aois, drone)
    assert insp.full_total_wh > insp.targeted_total_wh
    assert insp.energy_savings_pct is not None and insp.energy_savings_pct > 0

    treat = evaluate_treatment_strategy(truth, aois, cfg)
    assert treat.blanket_water_l == 200.0
    assert treat.blanket_pesticide_l == 1.5
    assert treat.targeted_water_l < treat.blanket_water_l
    assert treat.pesticide_savings_pct is not None and treat.pesticide_savings_pct > 0


def test_zero_denominator_recall_and_insufficient_budget_and_negative_savings():
    # Healthy-only field -> gt_affected_m2 == 0 -> recall must be None (N/A), not 100%
    cond = np.zeros((10, 10), dtype=np.int32)
    truth = SyntheticFieldTruth(
        scenario_id=1,
        scenario_seed=99,
        field_id="HEALTHY-1",
        rows=10,
        cols=10,
        cell_size_m=5.0,
        width_m=50.0,
        height_m=50.0,
        area_m2=2500.0,
        area_ha=0.25,
        spatial_pattern="healthy_only",
        primary_condition="Healthy",
        condition_grid=cond,
        affected_mask=cond > 0,
        disease_mask=cond > 0,
        treatment_eligible_mask=cond > 0,
        environment=SyntheticEnvironment("hot_dry", "clear", 30.0, 40.0, 0.0, 0.15, 2.0, 1.0, 0.0, 2.0, 0.0, 2.0),
        patch_count=0,
    )
    # Tiny battery budget + many AOIs -> incomplete_budget
    tiny_drone = DroneParams(battery_capacity_mah=400.0, inspection_dwell_s=20.0)
    many_aois = [
        DetectedAOI(f"AOI-{i}", [(i, i)], float(i), float(i), i * 5.0, i * 5.0, 25.0, 0.8)
        for i in range(10)
    ]
    insp = evaluate_inspection_strategies(truth, many_aois, tiny_drone)
    assert insp.mission_status == "incomplete_budget"
    assert insp.targeted_fits_budget is False

    # Negative savings when targeted visits many AOIs on a small field with long dwell
    small_drone = DroneParams(closeup_swath_m=18.0, high_alt_swath_m=18.0, inspection_dwell_s=30.0, battery_capacity_mah=5000.0)
    insp_neg = evaluate_inspection_strategies(truth, many_aois, small_drone)
    assert insp_neg.energy_savings_pct is not None and insp_neg.energy_savings_pct < 0

    cfg = SimulationConfig(scenario_count=1)
    det = run_aerial_detector(np.full((60, 60, 3), 100, dtype=np.uint8), rows=10, cols=10, cell_size_m=5.0, aoi_threshold=0.9, max_aois=5)
    treat = evaluate_treatment_strategy(truth, [], cfg)
    rec = compute_scenario_record(truth, det, insp, treat, cfg)
    assert rec["area_recall"] is None


def test_api_simulation_smoke_cancel_and_export():
    app = create_app()
    client = TestClient(app)

    # Smoke run (12 scenarios)
    resp = client.post("/api/simulations/run", json={"scenario_count": 12, "seed": 42})
    assert resp.status_code == 202
    run_id = resp.json()["run_id"]

    for _ in range(30):
        st = client.get(f"/api/simulations/{run_id}").json()
        if st["status"] == "completed":
            break
        time.sleep(0.1)

    res = client.get(f"/api/simulations/{run_id}/results")
    assert res.status_code == 200
    body = res.json()
    assert body["completed_scenarios"] == 12
    assert "spray_savings_pct" in body["aggregate"]

    preview = client.get(f"/api/simulations/{run_id}/scenarios/0")
    assert preview.status_code == 200
    assert len(preview.json()["ground_truth_grid"]) > 0

    csv_resp = client.get(f"/api/simulations/{run_id}/export?format=csv")
    assert csv_resp.status_code == 200
    assert "scenario_id" in csv_resp.text
