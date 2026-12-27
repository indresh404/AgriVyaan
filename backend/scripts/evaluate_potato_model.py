"""Evaluate ConvNeXt-Small Potato Disease Classifier on available AgriVyaan images.

Separates:
  1. Close-up survey images (engine/inputs/closeup_*.png) - unlabelled field close-ups
  2. UAV Potato Alternaria Dataset 2022 (dataset/UAV Potato Alternaria Dataset 2022/{0,1}) -
     labelled UAV canopy patches (0=Healthy/Low, 1=Alternaria / Early Blight).

Outputs real measured predictions, confusion matrix, precision/recall, and latency
to backend/ml/metrics/potato_convnext_eval.json. Never fabricates metrics.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.ml.image_quality import assess_closeup_image_quality
from app.services.ml.potato_classifier import PotatoDiseaseClassifier


def _compute_metrics(y_true: List[str], y_pred: List[str], labels: List[str]) -> Dict[str, Any]:
    matrix: Dict[str, Dict[str, int]] = {
        t: {p: 0 for p in labels} for t in labels
    }
    for t, p in zip(y_true, y_pred):
        if t in matrix and p in matrix[t]:
            matrix[t][p] += 1

    total = len(y_true)
    correct = sum(1 for t, p in zip(y_true, y_pred) if t == p)
    accuracy = round(correct / total, 4) if total else 0.0

    per_class: Dict[str, Dict[str, Any]] = {}
    for cls in ["Healthy", "Early Blight"]:
        tp = matrix.get(cls, {}).get(cls, 0)
        fp = sum(matrix[t].get(cls, 0) for t in labels if t != cls)
        fn = sum(matrix.get(cls, {}).get(p, 0) for p in labels if p != cls)
        prec = round(tp / (tp + fp), 4) if (tp + fp) > 0 else 0.0
        rec = round(tp / (tp + fn), 4) if (tp + fn) > 0 else 0.0
        per_class[cls] = {
            "support": sum(matrix.get(cls, {}).values()),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": prec,
            "recall": rec,
        }

    return {
        "total_images": total,
        "correct": correct,
        "accuracy": accuracy,
        "confusion_matrix": matrix,
        "per_class": per_class,
    }


def main() -> int:
    local_dir = BACKEND_DIR / "models_cache" / "potato-disease-convnext"
    clf = PotatoDiseaseClassifier(local_model_dir=str(local_dir), offline_only=True)
    if not clf.load():
        raise RuntimeError("Failed to load local ConvNeXt-Small model.")

    # 1. Close-up survey images
    closeup_results: List[Dict[str, Any]] = []
    for img_path in sorted((BACKEND_DIR / "engine" / "inputs").glob("closeup_*.png")):
        raw = img_path.read_bytes()
        q = assess_closeup_image_quality(raw, filename=img_path.name)
        if q.rgb_image is None:
            closeup_results.append({
                "image": img_path.name,
                "quality": q.to_dict(),
                "prediction": None,
            })
            continue
        pred = clf.predict(q.rgb_image)
        closeup_results.append({
            "image": img_path.name,
            "quality": q.to_dict(),
            "prediction": pred.to_dict(),
        })

    # 2. Labelled UAV Potato Alternaria Dataset 2022 (50 class 0 + 50 class 1)
    ds_dir = BACKEND_DIR / "dataset" / "UAV Potato Alternaria Dataset 2022"
    cls0_files = sorted((ds_dir / "0").glob("*.JPG"))[:50]
    cls1_files = sorted((ds_dir / "1").glob("*.JPG"))[:50]

    y_true: List[str] = []
    y_pred: List[str] = []
    latencies_ms: List[float] = []
    samples: List[Dict[str, Any]] = []

    for true_label, files in [("Healthy", cls0_files), ("Early Blight", cls1_files)]:
        for p in files:
            raw = p.read_bytes()
            q = assess_closeup_image_quality(
                raw,
                filename=p.name,
                min_width_px=64,
                min_height_px=64,
                blur_threshold=10.0,
            )
            if q.rgb_image is None:
                continue
            t0 = time.perf_counter()
            res = clf.predict(q.rgb_image)
            dt_ms = (time.perf_counter() - t0) * 1000.0
            latencies_ms.append(dt_ms)
            y_true.append(true_label)
            y_pred.append(res.predicted_class)
            if len(samples) < 10:
                samples.append({
                    "image": p.name,
                    "true_label": true_label,
                    "predicted_class": res.predicted_class,
                    "model_score": round(res.model_score, 4),
                    "inference_time_ms": round(dt_ms, 2),
                })

    metrics = _compute_metrics(
        y_true, y_pred, labels=["Healthy", "Early Blight", "Late Blight"]
    )
    mean_latency = round(sum(latencies_ms) / len(latencies_ms), 2) if latencies_ms else 0.0

    out_payload = {
        "type": "potato_convnext_evaluation",
        "model_id": clf.model_id,
        "model_revision": clf.revision,
        "architecture": "convnext_small",
        "device": clf.health_metadata()["device"],
        "author_reported_benchmark": {
            "source": "ixrbhii/potato-disease-convnext model card",
            "held_out_test_images": 247,
            "accuracy": 0.96,
            "macro_f1": 0.971,
            "note": "Author benchmark on clean held-out leaf images; NOT AgriVyaan field accuracy.",
        },
        "closeup_survey_evaluation": {
            "source": "backend/engine/inputs/closeup_*.png",
            "count": len(closeup_results),
            "results": closeup_results,
        },
        "uav_field_patch_evaluation": {
            "source": "backend/dataset/UAV Potato Alternaria Dataset 2022 (0=Healthy/Low, 1=Alternaria/Early Blight)",
            "note": "Domain-shift check on UAV canopy patches (not clean single-leaf photos).",
            "mean_inference_time_ms": mean_latency,
            "metrics": metrics,
            "sample_predictions": samples,
        },
    }

    out_path = BACKEND_DIR / "ml" / "metrics" / "potato_convnext_eval.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out_payload, indent=2), encoding="utf-8")
    print(f"Saved evaluation to {out_path}")
    print(f"Close-up images tested: {len(closeup_results)}")
    print(f"UAV dataset images tested: {metrics['total_images']}, accuracy={metrics['accuracy']}, mean_latency_ms={mean_latency}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
