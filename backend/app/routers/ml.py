import json
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter

router = APIRouter(tags=["ml"])

BASE = Path(__file__).resolve().parents[2]
METRICS_DIR = BASE / "ml" / "metrics"
REGISTRY_PATH = BASE / "ml" / "registry.json"


def _load_json(path: Path) -> Dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


@router.get("/models")
def models_alias():
    return ml_models()

@router.get("/ml/models")
def ml_models():
    """Return active model registry (no fabricated metrics)."""
    registry = _load_json(REGISTRY_PATH)
    return {
        "status": "ok",
        "registry": registry or {"message": "No model registry found"},
        "note": "Models must be trained/evaluated on real data before production use."
    }


@router.get("/ml/metrics")
def ml_metrics():
    """Return real evaluation metrics. Never returns fabricated numbers."""
    metrics = {}
    if METRICS_DIR.exists():
        for p in sorted(METRICS_DIR.glob("*.json")):
            data = _load_json(p)
            if data is not None:
                metrics[p.stem] = data
    registry = _load_json(REGISTRY_PATH)
    return {
        "status": "ok" if metrics else "no_data",
        "message": None if metrics else "No data yet. Train and evaluate a model to generate metrics.",
        "metrics": metrics,
        "registry": registry,
        "notes": [
            "Metrics shown here come from real evaluation files only.",
            "Never present a model's published accuracy as AgriVyaan's accuracy.",
        ],
    }


@router.get("/ml/pipeline")
def ml_pipeline():
    """Pipeline description for the AI explainer page."""
    return {
        "principle": "Rules decide, AI sees and explains, humans verify.",
        "stages": [
            {"id": "capture", "name": "Capture", "type": "field", "status": "IMPLEMENTED", "explanation": "Drone takes geotagged photos of the field."},
            {"id": "quality", "name": "Quality gate", "type": "rules", "status": "IMPLEMENTED", "explanation": "Blurry or badly exposed photos are rejected and counted."},
            {"id": "stage1", "name": "Stage 1 signals", "type": "rules", "status": "IMPLEMENTED", "explanation": "Simple color and vegetation indices flag unusual zones (not a diagnosis)."},
            {"id": "change", "name": "Change detection", "type": "rules", "status": "IMPLEMENTED", "explanation": "Compares each zone with the previous scan, ignoring whole-field seasonal change."},
            {"id": "fusion", "name": "Fusion priority", "type": "rules", "status": "IMPLEMENTED", "explanation": "Combines anomaly, change, weather, stage, neighbours and recency into a priority score."},
            {"id": "stage2", "name": "Stage 2 detection", "type": "ml", "status": "IMPLEMENTED", "explanation": "YOLO (tiled) checks top-risk zones for possible blight patterns."},
            {"id": "verification", "name": "Human verification", "type": "human", "status": "IMPLEMENTED", "explanation": "An operator accepts, rejects, or escalates every finding before advice is shown."},
            {"id": "report", "name": "Report & advice", "type": "rules+llm", "status": "IMPLEMENTED", "explanation": "A verified report is generated; the LLM explains it in simple language."},
        ],
        "fusion_weights": {
            "anomaly": 0.25,
            "change": 0.20,
            "weather": 0.15,
            "stage": 0.15,
            "neighbour": 0.15,
            "recency": 0.10,
            "note": "STARTING VALUES, UNVALIDATED. Must be calibrated on real field data."
        },
        "scores": [
            {"name": "Anomaly score", "range": "0-1", "meaning": "How unusual a zone looks compared to the rest of the field. Not a disease label."},
            {"name": "Detection confidence", "range": "0-1", "meaning": "How confident the model is about a possible blight pattern in a tile."},
            {"name": "Severity", "range": "%", "meaning": "Visible affected area divided by plant area. Not yield loss."},
            {"name": "Evidence strength", "range": "0-1", "meaning": "Cumulative evidence from detections in a cluster. A stopping rule, not a probability."},
            {"name": "Verification", "range": "accepted/rejected/expert", "meaning": "Human operator decision. Only accepted findings appear in farmer advice."},
        ],
        "what_we_dont_know": [
            "Real-world accuracy on our own drone images (no held-out field evaluation yet).",
            "Whether fusion weights are appropriate for local conditions.",
            "Weather-to-blight rules need agronomist review.",
            "Advice rules need agronomist review and local product approval.",
            "Model performance under different lighting, growth stages, and camera setups."
        ]
    }
