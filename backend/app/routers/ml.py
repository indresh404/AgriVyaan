from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/ml", tags=["ml"])


def _repo_root() -> Path:
    # backend/app/routers/ml.py -> backend/app/routers -> backend/app -> backend -> repo
    return Path(__file__).resolve().parents[3]


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def _read_csv(path: Path) -> list[dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


@router.get("/pipeline")
def get_pipeline():
    return {
        "status": "ok",
        "stages": [
            {"name": "Image capture", "status": "IMPLEMENTED", "type": "Input", "explanation": "Drone or upload captures field images for analysis."},
            {"name": "Quality gate", "status": "IMPLEMENTED", "type": "Rules", "explanation": "Rejects blurry/dark images using blur and brightness checks."},
            {"name": "Zone features", "status": "IMPLEMENTED", "type": "Rules", "explanation": "Computes vegetation/stress indicators per field zone (ExG/HSV/canopy)."},
            {"name": "Anomaly scoring", "status": "IMPLEMENTED", "type": "Rules", "explanation": "Compares zones against field baseline to find unusual areas."},
            {"name": "Fusion priority", "status": "IMPLEMENTED", "type": "Rules", "explanation": "Combines anomaly, weather, stage, neighbour and recency into priority."},
            {"name": "Verification & advice", "status": "IMPLEMENTED", "type": "Human+Rules", "explanation": "Operator verifies findings; app shows safe next actions."},
        ],
        "fusion_weights": {"anomaly": 0.30, "change": 0.20, "weather": 0.20, "stage": 0.10, "neighbour": 0.10, "recency": 0.10, "note": "Starting values, unvalidated. Tune with field feedback."},
        "scores": [
            {"name": "Anomaly", "range": "0-1", "meaning": "How unusual the zone looks compared to field baseline."},
            {"name": "Change", "range": "0-1", "meaning": "How much the zone worsened since previous scan."},
            {"name": "Weather risk", "range": "0-1", "meaning": "Weather pressure (humidity/rain/temperature)."},
            {"name": "Priority", "range": "0-1", "meaning": "Combined priority for checking this zone."},
        ],
        "what_we_dont_know": [
            "No field-validated disease classifier accuracy yet.",
            "Thresholds need calibration on local field data.",
            "Drone image quality and lighting can affect scores.",
        ],
    }


@router.get("/metrics")
def get_metrics():
    root = _repo_root()
    dataset_eval = _read_json(root / "backend" / "ml" / "metrics" / "dataset_eval_2022.json")
    smoke = _read_json(root / "backend" / "ml" / "metrics" / "pipeline_smoke_test.json")

    class_counts = []
    if dataset_eval:
        counts = ((dataset_eval.get("dataset") or {}).get("class_counts") or {})
        labels = {"0": "Healthy/Low", "1": "Alternaria"}
        for k, v in counts.items():
            class_counts.append({"label": labels.get(str(k), str(k)), "value": v})

    # Compatibility: old ai_explained.html expects status/metrics map.
    metrics_map = {}
    if dataset_eval:
        metrics_map["dataset_eval_2022"] = dataset_eval
    if smoke:
        metrics_map["pipeline_smoke_test"] = smoke

    data = {
        "dataset_eval": dataset_eval,
        "pipeline_smoke_test": smoke,
        "charts": {
            "class_counts": class_counts,
            "quality_pass_rate": [
                {"label": "Healthy/Low", "value": (((dataset_eval or {}).get("sample_evaluation") or {}).get("by_class") or {}).get("0", {}).get("quality_pass_rate", 0)},
                {"label": "Alternaria", "value": (((dataset_eval or {}).get("sample_evaluation") or {}).get("by_class") or {}).get("1", {}).get("quality_pass_rate", 0)},
            ],
        },
        "fusion": {
            "status": "active",
            "components": ["weather_risk", "growth_stage_risk", "neighbour_alert", "zone_priority"],
            "endpoint": "/v1/fields/{fieldid}/risk",
        },
    }
    return {"status": "ok", "metrics": metrics_map, "success": True, "data": data}
