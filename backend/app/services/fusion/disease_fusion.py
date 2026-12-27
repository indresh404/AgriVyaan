"""Deterministic evidence fusion for aerial, close-up model, environmental, and human verification.

Evidence categories are kept strictly separate:
  A. Aerial evidence (vegetation anomaly, colour anomaly, AOI priority, georeference quality)
  B. Close-up model evidence (predicted class, model score, class scores, image quality, inference status)
  C. Environmental evidence (weather, humidity, temperature, soil readings, field history)
  D. Human verification (pending, verified, rejected, needs_further_inspection)

This module NEVER uses an LLM to invent or override predictions, and NEVER
inflates model confidence using weather conditions.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional


def fuse_closeup_evidence(
    *,
    aerial_evidence: Optional[Dict[str, Any]] = None,
    closeup_evidence: Optional[Dict[str, Any]] = None,
    environmental_evidence: Optional[Dict[str, Any]] = None,
    human_verification: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Combine four distinct evidence categories using deterministic, explainable rules."""
    aerial = dict(aerial_evidence or {})
    closeup = dict(closeup_evidence or {})
    env = dict(environmental_evidence or {})
    verification = dict(human_verification or {"status": "pending"})

    inference_status = str(closeup.get("inference_status") or "not_performed")
    predicted_class = closeup.get("predicted_class")
    model_score = closeup.get("model_score")
    quality_passed = (closeup.get("image_quality") or {}).get("passed")
    has_aerial_anomaly = bool(
        aerial.get("has_anomaly")
        or (aerial.get("aoi_priority") is not None and float(aerial.get("aoi_priority", 0)) >= 0.4)
    )

    # Deterministic summary rule
    if inference_status == "model_unavailable":
        summary = "AI classification unavailable."
        recommended_action = "Perform manual field inspection and record symptoms."
        decision_band = "model_unavailable"
    elif inference_status in ("rejected_quality", "invalid_image") or quality_passed is False:
        summary = "Image quality is insufficient. Capture a focused potato leaf photograph in good daylight."
        recommended_action = "Retake a clear, well-lit close-up leaf photograph."
        decision_band = "retake_required"
    elif inference_status == "not_performed" or not predicted_class:
        if has_aerial_anomaly:
            summary = "Suspicious vegetation region. Close-up inspection needed."
            recommended_action = "Visit the flagged AOI and capture a close-up leaf photograph."
            decision_band = "closeup_needed"
        else:
            summary = "Model inference not performed."
            recommended_action = "Capture a close-up leaf image if field anomalies are observed."
            decision_band = "not_performed"
    elif inference_status == "uncertain":
        summary = "Uncertain classification. Capture another image."
        recommended_action = (
            "Model confidence is below the provisional threshold. "
            "Capture another focused potato leaf photograph; do not apply treatment based on this result."
        )
        decision_band = "uncertain"
    elif str(predicted_class).strip().lower() == "healthy":
        summary = (
            "No visible symptoms matching the supported disease classes were identified in this image."
        )
        recommended_action = (
            "Continue routine monitoring. Do not claim the entire field is healthy based on one leaf."
        )
        decision_band = "healthy_leaf"
    else:
        label_lower = str(predicted_class).strip().lower()
        summary = (
            f"Possible {label_lower} detected in the submitted leaf image. "
            "Operator verification required."
        )
        recommended_action = (
            "Inspect the flagged area in person, verify leaf symptoms, and request agronomist or extension review before any treatment."
        )
        decision_band = "possible_disease"

    rules_applied: List[str] = [
        f"inference_status={inference_status}",
        f"has_aerial_anomaly={has_aerial_anomaly}",
        f"verification_status={verification.get('status', 'pending')}",
        "environmental_risk_kept_separate_from_model_score",
    ]

    return {
        "summary": summary,
        "decision_band": decision_band,
        "recommended_action": recommended_action,
        "requires_verification": True,
        "rules_applied": rules_applied,
        "categories": {
            "aerial_evidence": {
                "vegetation_anomaly": aerial.get("vegetation_anomaly"),
                "colour_anomaly": aerial.get("colour_anomaly"),
                "aoi_id": aerial.get("aoi_id"),
                "aoi_priority": aerial.get("aoi_priority"),
                "georeference_quality": aerial.get("georeference_quality", "unknown"),
                "georeference_warning": aerial.get("georeference_warning"),
            },
            "closeup_model_evidence": {
                "predicted_class": predicted_class,
                "model_score": model_score,
                "class_scores": closeup.get("class_scores") or [],
                "image_quality": closeup.get("image_quality"),
                "inference_status": inference_status,
                "model_id": closeup.get("model_id"),
            },
            "environmental_evidence": {
                "weather_risk": env.get("weather_risk"),
                "humidity_pct": env.get("humidity_pct"),
                "temperature_c": env.get("temperature_c"),
                "soil_readings": env.get("soil_readings"),
                "field_history": env.get("field_history"),
                "note": "Environmental risk is reported separately and does not alter model_score.",
            },
            "human_verification": {
                "status": verification.get("status", "pending"),
                "verified_by": verification.get("verified_by"),
                "verified_at": verification.get("verified_at"),
                "notes": verification.get("notes"),
            },
        },
    }
