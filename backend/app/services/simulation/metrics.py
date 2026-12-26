"""Evaluation and aggregation metrics for the Comparative Precision Agriculture Impact Simulator."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import numpy as np

from app.services.simulation.detector import DetectionOutput
from app.services.simulation.energy_spray import InspectionOutcome, TreatmentOutcome
from app.services.simulation.generator import SyntheticFieldTruth
from app.services.simulation.models import SimulationConfig


def compute_scenario_record(
    truth: SyntheticFieldTruth,
    det: DetectionOutput,
    insp: InspectionOutcome,
    treat: TreatmentOutcome,
    cfg: SimulationConfig,
) -> Dict[str, Any]:
    cell_area_m2 = truth.cell_size_m * truth.cell_size_m
    gt = truth.affected_mask
    pred = det.predicted_mask

    gt_affected_m2 = float(np.count_nonzero(gt)) * cell_area_m2
    pred_aoi_m2 = float(np.count_nonzero(pred)) * cell_area_m2
    tp_m2 = float(np.count_nonzero(gt & pred)) * cell_area_m2
    fp_m2 = float(np.count_nonzero((~gt) & pred)) * cell_area_m2
    fn_m2 = float(np.count_nonzero(gt & (~pred))) * cell_area_m2
    union_m2 = float(np.count_nonzero(gt | pred)) * cell_area_m2
    inspected_affected_m2 = float(np.count_nonzero(gt & insp.visited_mask)) * cell_area_m2

    precision: Optional[float] = round(tp_m2 / pred_aoi_m2, 4) if pred_aoi_m2 > 0 else None
    recall: Optional[float] = round(tp_m2 / gt_affected_m2, 4) if gt_affected_m2 > 0 else None
    iou: Optional[float] = round(tp_m2 / union_m2, 4) if union_m2 > 0 else None

    return {
        "scenario_id": truth.scenario_id,
        "scenario_seed": truth.scenario_seed,
        "field_id": truth.field_id,
        "area_m2": truth.area_m2,
        "area_ha": truth.area_ha,
        "rows": truth.rows,
        "cols": truth.cols,
        "spatial_pattern": truth.spatial_pattern,
        "primary_condition": truth.primary_condition,
        "is_healthy_only": truth.spatial_pattern == "healthy_only",
        "patch_count": truth.patch_count,
        "weather_category": truth.environment.weather_category,
        "image_quality_category": truth.environment.image_quality_category,
        "temperature_c": truth.environment.temperature_c,
        "humidity_pct": truth.environment.humidity_pct,
        "wind_speed_mps": truth.environment.wind_speed_mps,
        "quality_passed": det.quality_passed,
        "initial_aoi_count": det.initial_aoi_count,
        "initial_aoi_area_m2": det.initial_aoi_area_m2,
        "merged_aoi_count": det.merged_aoi_count,
        "merged_aoi_area_m2": det.merged_aoi_area_m2,
        "aoi_reduction_pct": det.aoi_reduction_pct,
        "aois_flagged": len(det.aois),
        "aois_visited": len(insp.visited_aoi_ids),
        "aois_unvisited": len(insp.unvisited_aoi_ids),
        "gt_affected_m2": round(gt_affected_m2, 2),
        "predicted_aoi_m2": round(pred_aoi_m2, 2),
        "tp_m2": round(tp_m2, 2),
        "fp_m2": round(fp_m2, 2),
        "fn_m2": round(fn_m2, 2),
        "inspected_affected_m2": round(inspected_affected_m2, 2),
        "area_precision": precision,
        "area_recall": recall,
        "iou": iou,
        "meets_recall_target": (recall >= cfg.recall_target) if recall is not None else None,
        "full_distance_m": insp.full_distance_m,
        "targeted_distance_m": insp.targeted_distance_m,
        "full_duration_s": insp.full_duration_s,
        "targeted_duration_s": insp.targeted_duration_s,
        "full_total_wh": insp.full_total_wh,
        "targeted_total_wh": insp.targeted_total_wh,
        "energy_savings_pct": insp.energy_savings_pct,
        "mission_status": insp.mission_status,
        "targeted_fits_budget": insp.targeted_fits_budget,
        "targeted_sorties_required": insp.targeted_sorties_required,
        "recommendation": treat.recommendation,
        "blanket_pesticide_l": treat.blanket_pesticide_l,
        "targeted_pesticide_l": treat.targeted_pesticide_l,
        "pesticide_saved_l": treat.pesticide_saved_l,
        "pesticide_savings_pct": treat.pesticide_savings_pct,
        "blanket_water_l": treat.blanket_water_l,
        "targeted_water_l": treat.targeted_water_l,
        "water_saved_l": treat.water_saved_l,
        "water_savings_pct": treat.water_savings_pct,
        "blanket_cost_inr": treat.blanket_cost_inr,
        "targeted_cost_inr": treat.targeted_cost_inr,
        "cost_saved_inr": treat.cost_saved_inr,
        "cost_savings_pct": treat.cost_savings_pct,
        # Keep spray_savings_pct alias for backwards compatibility
        "spray_savings_pct": treat.water_savings_pct,
        "treatment_eligible_ha": treat.treatment_eligible_ha,
        "effective_treatment_ha": treat.effective_treatment_ha,
        "unnecessary_spraying_avoided_ha": treat.unnecessary_spraying_avoided_ha,
        "treatment_eligible_missed_ha": treat.treatment_eligible_missed_ha,
        "false_positive_treatment_ha": treat.false_positive_treatment_ha,
        "treatment_coverage_pct": treat.treatment_coverage_pct,
    }


def _summarize_series(values: List[Optional[float]]) -> Dict[str, Any]:
    clean = [float(v) for v in values if v is not None]
    excluded = len(values) - len(clean)
    if not clean:
        return {
            "valid_count": 0,
            "excluded_count": excluded,
            "mean": None,
            "median": None,
            "p10": None,
            "p90": None,
            "min": None,
            "max": None,
        }
    arr = np.array(clean, dtype=np.float64)
    return {
        "valid_count": len(clean),
        "excluded_count": excluded,
        "mean": round(float(np.mean(arr)), 4),
        "median": round(float(np.median(arr)), 4),
        "p10": round(float(np.percentile(arr, 10)), 4),
        "p90": round(float(np.percentile(arr, 90)), 4),
        "min": round(float(np.min(arr)), 4),
        "max": round(float(np.max(arr)), 4),
    }


def aggregate_scenarios(
    scenarios: List[Dict[str, Any]], cfg: SimulationConfig
) -> Dict[str, Any]:
    total = len(scenarios)
    energy_vals = [s["energy_savings_pct"] for s in scenarios]
    pest_vals = [s["pesticide_savings_pct"] for s in scenarios]
    water_vals = [s["water_savings_pct"] for s in scenarios]
    cost_vals = [s["cost_savings_pct"] for s in scenarios]
    aoi_red_vals = [s["aoi_reduction_pct"] for s in scenarios]
    recall_vals = [s["area_recall"] for s in scenarios]
    cov_vals = [s["treatment_coverage_pct"] for s in scenarios]
    missed_vals = [s["fn_m2"] for s in scenarios]

    clean_energy = [float(v) for v in energy_vals if v is not None]
    clean_recall_target = [s["meets_recall_target"] for s in scenarios if s["meets_recall_target"] is not None]
    within_budget = sum(1 for s in scenarios if s["targeted_fits_budget"])
    blanket_recs = sum(1 for s in scenarios if s["recommendation"] == "broader_or_blanket_spraying")

    def _group_breakdown(key: str) -> List[Dict[str, Any]]:
        groups: Dict[str, List[Dict[str, Any]]] = {}
        for s in scenarios:
            groups.setdefault(str(s[key]), []).append(s)
        out: List[Dict[str, Any]] = []
        for g_name, items in sorted(groups.items()):
            out.append({
                "group": g_name,
                "count": len(items),
                "median_energy_savings_pct": _summarize_series([x["energy_savings_pct"] for x in items])["median"],
                "median_pesticide_savings_pct": _summarize_series([x["pesticide_savings_pct"] for x in items])["median"],
                "median_spray_savings_pct": _summarize_series([x["water_savings_pct"] for x in items])["median"],
                "median_recall": _summarize_series([x["area_recall"] for x in items])["median"],
                "median_coverage_pct": _summarize_series([x["treatment_coverage_pct"] for x in items])["median"],
                "mean_fn_m2": _summarize_series([x["fn_m2"] for x in items])["mean"],
            })
        return out

    return {
        "scenarios_evaluated": total,
        "healthy_only_count": sum(1 for s in scenarios if s["is_healthy_only"]),
        "blanket_recommended_count": blanket_recs,
        "missions_within_budget_count": within_budget,
        "missions_within_budget_pct": round(100.0 * within_budget / total, 2) if total else None,
        "drone_profile": cfg.drone.profile.value,
        "pesticide_savings_pct": _summarize_series(pest_vals),
        "water_savings_pct": _summarize_series(water_vals),
        "cost_savings_pct": _summarize_series(cost_vals),
        "spray_savings_pct": _summarize_series(water_vals),
        "energy_savings_pct": _summarize_series(energy_vals),
        "aoi_reduction_pct": _summarize_series(aoi_red_vals),
        "area_recall": _summarize_series(recall_vals),
        "treatment_coverage_pct": _summarize_series(cov_vals),
        "missed_affected_m2": _summarize_series(missed_vals),
        "pct_positive_energy_savings": round(100.0 * sum(1 for v in clean_energy if v > 0) / len(clean_energy), 2) if clean_energy else None,
        "pct_negative_energy_savings": round(100.0 * sum(1 for v in clean_energy if v < 0) / len(clean_energy), 2) if clean_energy else None,
        "pct_meeting_recall_target": round(100.0 * sum(1 for v in clean_recall_target if v) / len(clean_recall_target), 2) if clean_recall_target else None,
        "by_spatial_pattern": _group_breakdown("spatial_pattern"),
        "by_image_quality": _group_breakdown("image_quality_category"),
        "by_weather": _group_breakdown("weather_category"),
    }
