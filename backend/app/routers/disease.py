"""FastAPI router for close-up potato leaf disease classification."""
from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import structlog
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.config import get_settings
from app.db import DB
from app.deps import AuthUser, get_current_user, require_operator_or_admin
from app.services.fusion.disease_fusion import fuse_closeup_evidence
from app.services.ml.image_quality import assess_closeup_image_quality
from app.services.ml.potato_classifier import (
    ClassifierUnavailableError,
    get_potato_classifier,
)

log = structlog.get_logger()

router = APIRouter(prefix="/disease", tags=["disease"])

SUPPORTED_CROPS = {"potato"}
_INFERENCE_SEMAPHORE: Optional[asyncio.Semaphore] = None


def _get_semaphore(max_concurrency: int) -> asyncio.Semaphore:
    global _INFERENCE_SEMAPHORE
    if _INFERENCE_SEMAPHORE is None:
        _INFERENCE_SEMAPHORE = asyncio.Semaphore(max(1, max_concurrency))
    return _INFERENCE_SEMAPHORE


def _validate_coordinates(
    latitude: Optional[float], longitude: Optional[float]
) -> Optional[str]:
    if latitude is None and longitude is None:
        return None
    if latitude is None or longitude is None:
        return "Both latitude and longitude must be provided together."
    if not (-90.0 <= float(latitude) <= 90.0):
        return "latitude must be between -90 and 90."
    if not (-180.0 <= float(longitude) <= 180.0):
        return "longitude must be between -180 and 180."
    return None


def _persist_prediction_best_effort(record: Dict[str, Any]) -> None:
    """Persist classification record to Supabase if configured; never fail inference."""
    settings = get_settings()
    if not settings.supabase_configured:
        return
    try:
        db = DB()
        db.table("leaf_disease_classifications").insert(record).execute()
    except Exception as exc:
        log.warning("disease_prediction_db_persist_skipped", error=str(exc)[:200])


@router.get("/health")
def disease_health():
    """Return honest model readiness without exposing secrets or internal paths."""
    classifier = get_potato_classifier()
    meta = classifier.health_metadata()
    status_code = 200 if meta["inference_ready"] else 503
    return JSONResponse(
        status_code=status_code,
        content={
            "model_loaded": meta["model_loaded"],
            "model_id": meta["model_id"],
            "model_architecture": meta["model_architecture"],
            "model_revision": meta["model_revision"],
            "device": meta["device"],
            "dtype": meta["dtype"],
            "inference_ready": meta["inference_ready"],
            "model_status": meta["model_status"],
            "supported_crops": sorted(SUPPORTED_CROPS),
            "supported_classes": meta["supported_classes"],
            "confidence_threshold": meta["confidence_threshold"],
            "load_time_ms": meta["load_time_ms"],
            "error": meta["error"],
        },
    )


@router.post("/predict")
async def predict_leaf_disease(
    request: Request,
    image: UploadFile = File(...),
    crop_type: str = Form(...),
    field_id: Optional[int] = Form(default=None),
    aoi_id: Optional[str] = Form(default=None),
    capture_timestamp: Optional[str] = Form(default=None),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
):
    """Run quality validation and ConvNeXt-Small potato leaf disease classification."""
    request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
    settings = get_settings()
    classifier = get_potato_classifier()

    normalized_crop = (crop_type or "").strip().lower()
    if normalized_crop not in SUPPORTED_CROPS:
        return JSONResponse(
            status_code=422,
            content={
                "request_id": request_id,
                "crop_type": crop_type,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": "unsupported_crop",
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": None,
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": [
                    f"Crop '{crop_type}' is not supported by this model. Supported crops: potato."
                ],
                "error": {
                    "code": "unsupported_crop",
                    "message": (
                        f"Unsupported crop_type '{crop_type}'. Only 'potato' is supported by {classifier.model_id}."
                    ),
                },
            },
        )

    coord_err = _validate_coordinates(latitude, longitude)
    if coord_err:
        return JSONResponse(
            status_code=422,
            content={
                "request_id": request_id,
                "crop_type": normalized_crop,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": "invalid_coordinates",
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": None,
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": [],
                "error": {"code": "invalid_coordinates", "message": coord_err},
            },
        )

    image_bytes = await image.read()
    quality = assess_closeup_image_quality(
        image_bytes,
        filename=image.filename,
        content_type=image.content_type,
        max_upload_mb=settings.disease_max_upload_mb,
        min_width_px=settings.disease_min_width_px,
        min_height_px=settings.disease_min_height_px,
        blur_threshold=settings.disease_blur_threshold,
        dark_mean=settings.disease_dark_mean,
        bright_mean=settings.disease_bright_mean,
    )

    if not quality.passed:
        status_code = 400 if quality.status == "invalid_image" else 422
        inference_status = (
            "invalid_image" if quality.status == "invalid_image" else "rejected_quality"
        )
        return JSONResponse(
            status_code=status_code,
            content={
                "request_id": request_id,
                "crop_type": normalized_crop,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": inference_status,
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": quality.to_dict(),
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": [quality.message],
                "error": {
                    "code": quality.status,
                    "message": quality.message,
                    "reasons": quality.reasons,
                },
            },
        )

    if not classifier.is_loaded:
        return JSONResponse(
            status_code=503,
            content={
                "request_id": request_id,
                "crop_type": normalized_crop,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": "model_unavailable",
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": quality.to_dict(),
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": ["AI classification unavailable."],
                "error": {
                    "code": "model_unavailable",
                    "message": "Potato disease classifier is not loaded or unavailable.",
                },
            },
        )

    sem = _get_semaphore(settings.disease_max_concurrency)
    try:
        async with sem:
            result = await asyncio.wait_for(
                asyncio.to_thread(classifier.predict, quality.rgb_image),
                timeout=settings.disease_inference_timeout_s,
            )
    except asyncio.TimeoutError:
        return JSONResponse(
            status_code=504,
            content={
                "request_id": request_id,
                "crop_type": normalized_crop,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": "inference_timeout",
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": quality.to_dict(),
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": ["Model inference timed out. Please retry."],
                "error": {
                    "code": "inference_timeout",
                    "message": "Inference exceeded configured timeout.",
                },
            },
        )
    except ClassifierUnavailableError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "request_id": request_id,
                "crop_type": normalized_crop,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": "model_unavailable",
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": quality.to_dict(),
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": ["AI classification unavailable."],
                "error": {"code": "model_unavailable", "message": str(exc)},
            },
        )
    except Exception as exc:
        log.error("disease_inference_failed", request_id=request_id, error=str(exc))
        return JSONResponse(
            status_code=500,
            content={
                "request_id": request_id,
                "crop_type": normalized_crop,
                "model_id": classifier.model_id,
                "model_architecture": "convnext_small",
                "model_revision": classifier.revision,
                "inference_status": "inference_failed",
                "predicted_class": None,
                "model_score": None,
                "class_scores": [],
                "image_quality": quality.to_dict(),
                "requires_verification": True,
                "inference_time_ms": 0.0,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "warnings": [],
                "error": {"code": "inference_failed", "message": "Model inference failed."},
            },
        )

    res_dict = result.to_dict()
    warnings = list(res_dict["warnings"])
    if aoi_id and latitude is None and longitude is None:
        warnings.append(
            "No GPS coordinates were supplied; AOI association relies on explicit operator selection."
        )

    fusion = fuse_closeup_evidence(
        aerial_evidence={"aoi_id": aoi_id} if aoi_id else {},
        closeup_evidence={
            "predicted_class": res_dict["predicted_class"],
            "model_score": res_dict["model_score"],
            "class_scores": res_dict["class_scores"],
            "image_quality": quality.to_dict(),
            "inference_status": res_dict["status"],
            "model_id": res_dict["model_id"],
        },
        human_verification={"status": "pending"},
    )

    prediction_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()
    if field_id is not None:
        _persist_prediction_best_effort(
            {
                "id": prediction_id,
                "field_id": field_id,
                "aoi_id": aoi_id,
                "crop_type": normalized_crop,
                "model_id": res_dict["model_id"],
                "model_revision": res_dict["model_revision"],
                "predicted_class": res_dict["predicted_class"],
                "model_score": res_dict["model_score"],
                "class_scores": res_dict["class_scores"],
                "quality_status": quality.status,
                "inference_status": res_dict["status"],
                "verification_status": "pending",
                "capture_timestamp": capture_timestamp,
                "latitude": latitude,
                "longitude": longitude,
                "created_at": now_iso,
            }
        )

    return {
        "prediction_id": prediction_id,
        "request_id": request_id,
        "crop_type": normalized_crop,
        "model_id": res_dict["model_id"],
        "model_architecture": res_dict["model_architecture"],
        "model_revision": res_dict["model_revision"],
        "inference_status": res_dict["status"],
        "predicted_class": res_dict["predicted_class"],
        "model_score": res_dict["model_score"],
        "class_scores": res_dict["class_scores"],
        "image_quality": quality.to_dict(),
        "requires_verification": res_dict["requires_verification"],
        "is_uncertain": res_dict["is_uncertain"],
        "confidence_threshold": res_dict["confidence_threshold"],
        "inference_time_ms": res_dict["inference_time_ms"],
        "field_id": field_id,
        "aoi_id": aoi_id,
        "capture_timestamp": capture_timestamp,
        "latitude": latitude,
        "longitude": longitude,
        "verification_status": "pending",
        "evidence_fusion": fusion,
        "warnings": warnings,
        "error": None,
        "attribution": "Model: ixrbhii/potato-disease-convnext (CC BY 4.0, IXR / agritechixr). Author test accuracy (96.0% on 247 held-out images) is not AgriVyaan field accuracy.",
    }


class VerifyPredictionIn(BaseModel):
    verification_status: str = Field(
        pattern="^(verified|rejected|needs_further_inspection)$"
    )
    notes: Optional[str] = Field(default=None, max_length=500)


@router.post("/predictions/{prediction_id}/verify")
def verify_disease_prediction(
    prediction_id: str,
    payload: VerifyPredictionIn,
    user: AuthUser = Depends(require_operator_or_admin),
):
    """Record operator verification for a close-up leaf disease classification."""
    settings = get_settings()
    if not settings.supabase_configured:
        raise HTTPException(
            status_code=503,
            detail={"error": {"code": "db_not_configured", "message": "Supabase is not configured."}},
        )
    db = DB()
    res = (
        db.table("leaf_disease_classifications")
        .select("*")
        .eq("id", prediction_id)
        .limit(1)
        .execute()
    )
    rows = res.data or []
    if not rows:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "not_found", "message": "Prediction record not found."}},
        )
    now_iso = datetime.now(timezone.utc).isoformat()
    update = {
        "verification_status": payload.verification_status,
        "verified_by": user.fid,
        "verified_at": now_iso,
        "verification_notes": payload.notes,
    }
    out = (
        db.table("leaf_disease_classifications")
        .update(update)
        .eq("id", prediction_id)
        .execute()
    )
    return (out.data or [{**rows[0], **update}])[0]


@router.get("/predictions")
def list_disease_predictions(
    field_id: Optional[int] = None,
    aoi_id: Optional[str] = None,
    user: AuthUser = Depends(get_current_user),
):
    """List close-up leaf disease classifications for an authorised field."""
    settings = get_settings()
    if not settings.supabase_configured:
        return {"items": [], "total": 0}
    db = DB()
    q = db.table("leaf_disease_classifications").select("*")
    if field_id is not None:
        q = q.eq("field_id", field_id)
    if aoi_id is not None:
        q = q.eq("aoi_id", aoi_id)
    res = q.order("created_at", desc=True).limit(100).execute()
    items = res.data or []
    return {"items": items, "total": len(items)}
