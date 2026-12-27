"""Drone energy model (commercial vs F450) and conventional blanket vs precision spray model."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from app.services.simulation.detector import DetectedAOI
from app.services.simulation.generator import SyntheticFieldTruth
from app.services.simulation.models import DroneParams, SimulationConfig, TreatmentParams


@dataclass
class InspectionOutcome:
    full_distance_m: float
    full_duration_s: float
    full_scan_wh: float
    full_hover_wh: float
    full_return_wh: float
    full_total_wh: float
    full_fits_budget: bool
    full_sorties_required: int

    targeted_distance_m: float
    targeted_duration_s: float
    targeted_scan_wh: float
    targeted_travel_wh: float
    targeted_inspection_wh: float
    targeted_return_wh: float
    targeted_total_wh: float
    targeted_remaining_usable_wh: float
    targeted_fits_budget: bool
    targeted_sorties_required: int
    mission_status: str

    energy_savings_pct: Optional[float]
    visited_aoi_ids: List[str]
    unvisited_aoi_ids: List[str]
    visited_mask: np.ndarray
    route_points_m: List[Tuple[float, float]]


@dataclass
class TreatmentOutcome:
    recommendation: str  # targeted_spraying | broader_or_blanket_spraying | no_treatment_needed
    blanket_pesticide_l: float
    targeted_pesticide_l: float
    pesticide_saved_l: float
    pesticide_savings_pct: Optional[float]
    blanket_water_l: float
    targeted_water_l: float
    water_saved_l: float
    water_savings_pct: Optional[float]
    blanket_cost_inr: float
    targeted_cost_inr: float
    cost_saved_inr: float
    cost_savings_pct: Optional[float]
    treatment_eligible_ha: float
    effective_treatment_ha: float
    unnecessary_spraying_avoided_ha: float
    treatment_eligible_missed_ha: float
    false_positive_treatment_ha: float
    treatment_coverage_pct: Optional[float]
    treatment_mask: np.ndarray


def _lawnmower_distance_m(width_m: float, height_m: float, swath_m: float, overlap: float) -> Tuple[float, int]:
    effective_swath = max(0.5, swath_m * (1.0 - overlap))
    num_passes = max(1, int(math.ceil(height_m / effective_swath)))
    pass_len = num_passes * width_m
    turn_len = max(0, num_passes - 1) * effective_swath
    return pass_len + turn_len, num_passes


def evaluate_inspection_strategies(
    truth: SyntheticFieldTruth,
    aois: List[DetectedAOI],
    drone: DroneParams,
) -> InspectionOutcome:
    """Compare Strategy A (full-field close-up) vs Strategy B (AgriVyaan targeted)."""
    wind_factor = 1.0 + 0.03 * float(truth.environment.wind_speed_mps)
    budget_wh = drone.mission_budget_wh

    # Strategy A: Full-field close-up inspection
    full_scan_dist, full_passes = _lawnmower_distance_m(
        truth.width_m, truth.height_m, drone.closeup_swath_m, drone.required_overlap
    )
    end_x = truth.width_m if (full_passes % 2 == 1) else 0.0
    end_y = truth.height_m
    full_return_dist = math.hypot(end_x, end_y)
    full_total_dist = full_scan_dist + full_return_dist

    full_scan_s = full_scan_dist / drone.scan_speed_mps
    grid_stops = max(4, int(math.ceil(truth.area_m2 / (drone.closeup_swath_m ** 2))))
    full_hover_s = grid_stops * (drone.inspection_dwell_s * 0.45)
    full_return_s = full_return_dist / drone.cruise_speed_mps
    full_duration_s = full_scan_s + full_hover_s + full_return_s

    full_scan_wh = (drone.cruise_power_w * wind_factor * full_scan_s) / 3600.0
    full_hover_wh = (drone.hover_power_w * wind_factor * full_hover_s) / 3600.0
    full_return_wh = (drone.cruise_power_w * wind_factor * full_return_s) / 3600.0
    full_total_wh = drone.takeoff_landing_wh + full_scan_wh + full_hover_wh + full_return_wh
    full_fits = full_total_wh <= budget_wh
    full_sorties = max(1, int(math.ceil(full_total_wh / max(0.1, budget_wh))))

    # Strategy B: AgriVyaan targeted inspection
    init_scan_dist, scan_passes = _lawnmower_distance_m(
        truth.width_m, truth.height_m, drone.high_alt_swath_m, drone.required_overlap
    )
    cur_x = truth.width_m if (scan_passes % 2 == 1) else 0.0
    cur_y = truth.height_m
    init_scan_s = init_scan_dist / drone.scan_speed_mps
    targeted_scan_wh = (drone.cruise_power_w * wind_factor * init_scan_s) / 3600.0
    route_points: List[Tuple[float, float]] = [(0.0, 0.0), (cur_x, cur_y)]

    visited_aois: List[DetectedAOI] = []
    unvisited_aois: List[DetectedAOI] = []
    travel_dist_m = 0.0
    travel_s_acc = 0.0
    dwell_s_acc = 0.0
    running_wh = drone.takeoff_landing_wh + targeted_scan_wh

    for aoi in aois:
        leg_dist = math.hypot(aoi.center_x_m - cur_x, aoi.center_y_m - cur_y)
        leg_s = leg_dist / drone.cruise_speed_mps
        leg_wh = (drone.cruise_power_w * wind_factor * leg_s) / 3600.0
        dwell_wh = (drone.hover_power_w * wind_factor * drone.inspection_dwell_s) / 3600.0
        rth_after_wh = (drone.cruise_power_w * wind_factor * (math.hypot(aoi.center_x_m, aoi.center_y_m) / drone.cruise_speed_mps)) / 3600.0

        if running_wh + leg_wh + dwell_wh + rth_after_wh <= budget_wh:
            visited_aois.append(aoi)
            running_wh += leg_wh + dwell_wh
            travel_dist_m += leg_dist
            travel_s_acc += leg_s
            dwell_s_acc += drone.inspection_dwell_s
            cur_x, cur_y = aoi.center_x_m, aoi.center_y_m
            route_points.append((cur_x, cur_y))
        else:
            unvisited_aois.append(aoi)

    return_dist_m = math.hypot(cur_x, cur_y)
    return_s = return_dist_m / drone.cruise_speed_mps
    route_points.append((0.0, 0.0))

    targeted_travel_wh = (drone.cruise_power_w * wind_factor * travel_s_acc) / 3600.0
    targeted_inspection_wh = (drone.hover_power_w * wind_factor * dwell_s_acc) / 3600.0
    targeted_return_wh = (drone.cruise_power_w * wind_factor * return_s) / 3600.0
    targeted_total_wh = (
        drone.takeoff_landing_wh + targeted_scan_wh + targeted_travel_wh + targeted_inspection_wh + targeted_return_wh
    )
    targeted_dist_m = init_scan_dist + travel_dist_m + return_dist_m
    targeted_duration_s = init_scan_s + travel_s_acc + dwell_s_acc + return_s
    remaining_usable_wh = max(0.0, drone.usable_wh - targeted_total_wh)

    if not aois:
        mission_status = "no_aois_flagged"
        targeted_fits = targeted_total_wh <= budget_wh
        targeted_sorties = 1
    elif unvisited_aois:
        mission_status = "incomplete_budget"
        targeted_fits = False
        extra_wh = len(unvisited_aois) * ((drone.hover_power_w * wind_factor * drone.inspection_dwell_s) / 3600.0)
        targeted_sorties = max(2, int(math.ceil((targeted_total_wh + extra_wh) / max(0.1, budget_wh))))
    else:
        mission_status = "complete"
        targeted_fits = targeted_total_wh <= budget_wh
        targeted_sorties = 1

    visited_mask = np.zeros((truth.rows, truth.cols), dtype=bool)
    for aoi in visited_aois:
        for r, c in aoi.cells:
            visited_mask[r, c] = True

    energy_savings_pct = (
        round(100.0 * (full_total_wh - targeted_total_wh) / full_total_wh, 3)
        if full_total_wh > 0
        else None
    )

    return InspectionOutcome(
        full_distance_m=round(full_total_dist, 2),
        full_duration_s=round(full_duration_s, 2),
        full_scan_wh=round(full_scan_wh, 3),
        full_hover_wh=round(full_hover_wh, 3),
        full_return_wh=round(full_return_wh, 3),
        full_total_wh=round(full_total_wh, 3),
        full_fits_budget=full_fits,
        full_sorties_required=full_sorties,
        targeted_distance_m=round(targeted_dist_m, 2),
        targeted_duration_s=round(targeted_duration_s, 2),
        targeted_scan_wh=round(targeted_scan_wh, 3),
        targeted_travel_wh=round(targeted_travel_wh, 3),
        targeted_inspection_wh=round(targeted_inspection_wh, 3),
        targeted_return_wh=round(targeted_return_wh, 3),
        targeted_total_wh=round(targeted_total_wh, 3),
        targeted_remaining_usable_wh=round(remaining_usable_wh, 3),
        targeted_fits_budget=targeted_fits,
        targeted_sorties_required=targeted_sorties,
        mission_status=mission_status,
        energy_savings_pct=energy_savings_pct,
        visited_aoi_ids=[a.aoi_id for a in visited_aois],
        unvisited_aoi_ids=[a.aoi_id for a in unvisited_aois],
        visited_mask=visited_mask,
        route_points_m=route_points,
    )


def evaluate_treatment_strategy(
    truth: SyntheticFieldTruth,
    visited_aois: List[DetectedAOI],
    cfg: SimulationConfig,
) -> TreatmentOutcome:
    """Compare conventional blanket spraying vs AgriVyaan precision spraying."""
    tp: TreatmentParams = cfg.treatment
    rng = np.random.default_rng(truth.scenario_seed + 999)
    cell_area_ha = (truth.cell_size_m * truth.cell_size_m) / 10000.0

    selected_mask = np.zeros((truth.rows, truth.cols), dtype=bool)
    for aoi in visited_aois:
        aoi_cells = np.zeros((truth.rows, truth.cols), dtype=bool)
        for r, c in aoi.cells:
            aoi_cells[r, c] = True
        has_disease_truth = bool(np.any(aoi_cells & truth.treatment_eligible_mask))

        if cfg.include_simulated_closeup_classifier:
            if has_disease_truth:
                treat_aoi = bool(rng.random() < cfg.simulated_classifier_disease_sensitivity)
            else:
                treat_aoi = bool(rng.random() < (1.0 - cfg.simulated_classifier_healthy_specificity))
        else:
            treat_aoi = True

        if treat_aoi:
            selected_mask |= aoi_cells

    effective_radius_cells = max(
        0,
        int(math.ceil(max(tp.buffer_m, tp.min_spray_width_m * 0.5) / truth.cell_size_m)),
    )
    if np.any(selected_mask) and effective_radius_cells > 0:
        k = 2 * effective_radius_cells + 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        treatment_mask = cv2.dilate(selected_mask.astype(np.uint8), kernel) > 0
    else:
        treatment_mask = selected_mask.copy()

    raw_selected_ha = float(np.count_nonzero(treatment_mask)) * cell_area_ha
    effective_treatment_ha = min(truth.area_ha, raw_selected_ha * tp.overlap_inefficiency_factor)

    # Widespread infestation safeguard: recommend broader/blanket spraying when targeted area is too large
    if not np.any(treatment_mask):
        recommendation = "no_treatment_needed"
    elif (effective_treatment_ha / max(1e-6, truth.area_ha)) >= tp.widespread_blanket_threshold:
        recommendation = "broader_or_blanket_spraying"
        effective_treatment_ha = truth.area_ha
        treatment_mask = np.ones((truth.rows, truth.cols), dtype=bool)
    else:
        recommendation = "targeted_spraying"

    blanket_pest_l = truth.area_ha * tp.pesticide_rate_l_per_ha
    targeted_pest_l = effective_treatment_ha * tp.pesticide_rate_l_per_ha
    pest_saved_l = blanket_pest_l - targeted_pest_l
    pest_savings_pct = round(100.0 * pest_saved_l / blanket_pest_l, 3) if blanket_pest_l > 0 else None

    blanket_water_l = truth.area_ha * tp.water_rate_l_per_ha
    targeted_water_l = effective_treatment_ha * tp.water_rate_l_per_ha
    water_saved_l = blanket_water_l - targeted_water_l
    water_savings_pct = round(100.0 * water_saved_l / blanket_water_l, 3) if blanket_water_l > 0 else None

    blanket_cost = blanket_pest_l * tp.pesticide_cost_per_l_inr + truth.area_ha * tp.operational_cost_per_ha_inr
    targeted_cost = targeted_pest_l * tp.pesticide_cost_per_l_inr + effective_treatment_ha * tp.operational_cost_per_ha_inr
    cost_saved = blanket_cost - targeted_cost
    cost_savings_pct = round(100.0 * cost_saved / blanket_cost, 3) if blanket_cost > 0 else None

    elig = truth.treatment_eligible_mask
    elig_ha = float(np.count_nonzero(elig)) * cell_area_ha
    covered_elig_ha = float(np.count_nonzero(elig & treatment_mask)) * cell_area_ha
    missed_ha = float(np.count_nonzero(elig & (~treatment_mask))) * cell_area_ha
    fp_treat_ha = float(np.count_nonzero(treatment_mask & (~elig))) * cell_area_ha
    avoided_ha = max(0.0, truth.area_ha - effective_treatment_ha)
    coverage_pct = round(100.0 * covered_elig_ha / elig_ha, 2) if elig_ha > 0 else None

    return TreatmentOutcome(
        recommendation=recommendation,
        blanket_pesticide_l=round(blanket_pest_l, 3),
        targeted_pesticide_l=round(targeted_pest_l, 3),
        pesticide_saved_l=round(pest_saved_l, 3),
        pesticide_savings_pct=pest_savings_pct,
        blanket_water_l=round(blanket_water_l, 2),
        targeted_water_l=round(targeted_water_l, 2),
        water_saved_l=round(water_saved_l, 2),
        water_savings_pct=water_savings_pct,
        blanket_cost_inr=round(blanket_cost, 2),
        targeted_cost_inr=round(targeted_cost, 2),
        cost_saved_inr=round(cost_saved, 2),
        cost_savings_pct=cost_savings_pct,
        treatment_eligible_ha=round(elig_ha, 4),
        effective_treatment_ha=round(effective_treatment_ha, 4),
        unnecessary_spraying_avoided_ha=round(avoided_ha, 4),
        treatment_eligible_missed_ha=round(missed_ha, 4),
        false_positive_treatment_ha=round(fp_treat_ha, 4),
        treatment_coverage_pct=coverage_pct,
        treatment_mask=treatment_mask,
    )
