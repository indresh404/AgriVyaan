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
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _read_csv(path: Path) -> list[dict[str, Any]]:
    try:
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    except Exception:
        return []


@router.get("/metrics")
def get_metrics():
    root = _repo_root()
    dataset_eval = _read_json(root / "backend" / "ml" / "metrics" / "dataset_eval_2022.json")
    smoke = _read_json(root / "backend" / "ml" / "metrics" / "pipeline_smoke_test.json")
    # Compact chart-friendly series for the mobile UI.
    class_counts = []
    if dataset_eval:
        counts = ((dataset_eval.get("dataset") or {}).get("class_counts") or {})
        labels = {"0": "Healthy/Low", "1": "Alternaria"}
        for k, v in counts.items():
            class_counts.append({"label": labels.get(str(k), str(k)), "value": v})

    return {
        "success": True,
        "data": {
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
        },
    }
