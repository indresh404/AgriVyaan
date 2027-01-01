"""FastAPI router for the AgriVyaan Potato Disease Knowledge Base."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.db import DB
from app.deps import AuthUser, get_current_user, require_admin
from app.services.disease_kb import (
    CHEMICAL_UNAVAILABLE_MSG,
    get_disease_record,
    list_potato_diseases,
    map_model_label,
)

router = APIRouter(prefix="/disease-kb", tags=["disease-knowledge-base"])


class UpdateDiseaseKBRequest(BaseModel):
    short_description: Optional[str] = Field(default=None, max_length=1000)
    symptoms: Optional[List[Dict[str, Any]]] = None
    prevention: Optional[List[Dict[str, Any]]] = None
    non_chemical_management: Optional[List[Dict[str, Any]]] = None
    verification_status: Optional[Literal["source_reported", "needs_review", "verified", "outdated", "not_available"]] = None
    source_status: Optional[Literal["source_reported", "needs_review", "verified", "outdated", "not_available"]] = None
    regional_applicability: Optional[str] = Field(default=None, max_length=300)


class AddDiseaseSourceRequest(BaseModel):
    organisation: str = Field(..., min_length=2, max_length=200)
    source_title: str = Field(..., min_length=2, max_length=300)
    source_url: str = Field(..., min_length=8, max_length=500)
    source_type: Literal["university_extension", "icar_cpri", "cibrc", "ppqs", "state_au", "other"] = "icar_cpri"
    reliability_status: Literal["source_reported", "needs_review", "verified", "outdated", "not_available"] = "verified"
    regional_notes: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = Field(default=None, max_length=500)


class VerifyChemicalGuidanceRequest(BaseModel):
    formulation: str = Field(..., min_length=2, max_length=200)
    approved_application_method: str = Field(..., min_length=2, max_length=200)
    label_directions: str = Field(..., min_length=4, max_length=1000)
    pre_harvest_interval: Optional[str] = Field(default=None, max_length=120)
    safety_precautions: Optional[str] = Field(default=None, max_length=500)
    registration_reference: str = Field(..., min_length=3, max_length=200)
    source_url: str = Field(..., min_length=8, max_length=500)
    regional_applicability: Optional[str] = Field(default="India (CIBRC)", max_length=200)


@router.get("/diseases")
def get_potato_diseases(
    include_unverified: bool = Query(default=False),
    user: AuthUser = Depends(get_current_user),
):
    """List supported potato disease records (Early Blight and Late Blight)."""
    allow_unverified = include_unverified and user.role == "admin"
    items = list_potato_diseases(include_unverified_chemicals=allow_unverified)
    return {"items": items, "total": len(items)}


@router.get("/diseases/by-label/{model_label}")
def get_disease_by_model_label(
    model_label: str,
    user: AuthUser = Depends(get_current_user),
):
    """Map an AI model class label to a verified KB record (returns null for healthy/unsupported)."""
    mapped = map_model_label(model_label)
    if mapped["status"] == "healthy":
        return {
            "mapping_status": "healthy",
            "disease": None,
            "message": "Healthy prediction does not require disease management guidance.",
        }
    if mapped["status"] != "matched" or not mapped["slug"]:
        raise HTTPException(
            status_code=404,
            detail={"error": {"code": "unsupported_disease_label", "message": f"No KB record matches label '{model_label}'."}},
        )
    rec = get_disease_record(mapped["slug"], include_unverified_chemicals=False)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Disease record not found"}})
    return {"mapping_status": "matched", "disease": rec}


@router.get("/diseases/{slug_or_id}")
def get_disease_detail(
    slug_or_id: str,
    include_unverified: bool = Query(default=False),
    user: AuthUser = Depends(get_current_user),
):
    """Retrieve Early Blight or Late Blight details, sources, and eligible chemical guidance."""
    allow_unverified = include_unverified and user.role == "admin"
    rec = get_disease_record(slug_or_id, include_unverified_chemicals=allow_unverified)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Disease record not found"}})
    return {"disease": rec}


@router.get("/diseases/{slug_or_id}/sources")
def get_disease_sources(slug_or_id: str, user: AuthUser = Depends(get_current_user)):
    rec = get_disease_record(slug_or_id, include_unverified_chemicals=False)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Disease record not found"}})
    return {"disease_id": rec["id"], "disease_name": rec["disease_name"], "sources": rec.get("sources") or []}


@router.get("/diseases/{slug_or_id}/chemical-guidance")
def get_disease_chemical_guidance(
    slug_or_id: str,
    include_unverified: bool = Query(default=False),
    user: AuthUser = Depends(get_current_user),
):
    allow_unverified = include_unverified and user.role == "admin"
    rec = get_disease_record(slug_or_id, include_unverified_chemicals=allow_unverified)
    if not rec:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Disease record not found"}})
    chems = rec.get("chemical_guidance") or []
    return {
        "disease_id": rec["id"],
        "disease_name": rec["disease_name"],
        "status": "available" if chems else "unavailable",
        "message": CHEMICAL_UNAVAILABLE_MSG if not chems else "Verified guidance available.",
        "items": chems,
    }


@router.patch("/diseases/{disease_id}")
def admin_update_disease(
    disease_id: str,
    body: UpdateDiseaseKBRequest,
    user: AuthUser = Depends(require_admin),
):
    """Admin-only update of disease knowledge base descriptions, management, or review status."""
    patch = body.model_dump(exclude_none=True)
    if not patch:
        raise HTTPException(status_code=400, detail={"error": {"code": "empty_patch", "message": "No fields to update"}})
    now = datetime.now(timezone.utc).isoformat()
    patch["updated_at"] = now
    patch["last_reviewed_at"] = now
    res = DB().table("crop_disease_knowledge").update(patch).eq("id", disease_id).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Disease record not found"}})
    return {"disease": rows[0]}


@router.post("/diseases/{disease_id}/sources")
def admin_add_disease_source(
    disease_id: str,
    body: AddDiseaseSourceRequest,
    user: AuthUser = Depends(require_admin),
):
    """Admin-only endpoint to add an authoritative source (ICAR, CPRI, CIBRC, State AU)."""
    if not body.source_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_url", "message": "source_url must be http(s)"}})
    now = datetime.now(timezone.utc).isoformat()
    row = {
        "id": str(uuid.uuid4()),
        "disease_knowledge_id": disease_id,
        **body.model_dump(),
        "retrieved_at": now,
        "verified_at": now if body.reliability_status == "verified" else None,
        "is_current": True,
    }
    res = DB().table("crop_disease_sources").insert(row).execute()
    return {"source": (res.data or [row])[0]}


@router.patch("/chemical-guidance/{guidance_id}/verify")
def admin_verify_chemical_guidance(
    guidance_id: str,
    body: VerifyChemicalGuidanceRequest,
    user: AuthUser = Depends(require_admin),
):
    """Admin-only verification of Indian CIBRC/PPQS/CPRI chemical registration."""
    if not body.source_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_url", "message": "source_url must be http(s)"}})
    now = datetime.now(timezone.utc).isoformat()
    patch = {
        **body.model_dump(),
        "verification_status": "verified",
        "is_legacy_reference": False,
        "last_verified_at": now,
    }
    res = DB().table("crop_disease_chemical_guidance").update(patch).eq("id", guidance_id).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Chemical guidance record not found"}})
    return {"guidance": rows[0]}
