from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user
from app.schemas.fields import SoilConfirm, SoilCreate

router = APIRouter(prefix="/soil", tags=["soil"])

SOIL_BUCKET = "soil-reports"


class SoilAnalyzeRequest(BaseModel):
    fieldid: Optional[int] = None
    ph: Optional[float] = None
    nitrogen: Optional[float] = None
    phosphorus: Optional[float] = None
    potassium: Optional[float] = None
    organic_carbon: Optional[float] = None


def _field_names(field_ids: List[Any]) -> Dict[Any, str]:
    ids = sorted({fid for fid in field_ids if fid is not None})
    if not ids:
        return {}
    try:
        res = DB().table("fields").select("fieldid,name").in_("fieldid", ids).execute()
        return {r.get("fieldid"): r.get("name") for r in (res.data or [])}
    except Exception:
        return {}


def _upload_report_file(fid: str, fieldid: int, filename: str, content: bytes) -> Optional[str]:
    """Best-effort upload of the original soil card to Supabase Storage.

    Returns a signed URL or None. Never raises: OCR/entry must still work when
    the storage bucket has not been created yet.
    """
    try:
        ext = Path(filename or "soil.jpg").suffix.lower() or ".jpg"
        if len(ext) > 6 or not ext.startswith("."):
            ext = ".jpg"
        path = f"{fid}/{fieldid}/{uuid.uuid4().hex}{ext}"
        mime = "application/pdf" if ext == ".pdf" else "image/jpeg" if ext in (".jpg", ".jpeg") else "image/png" if ext == ".png" else "application/octet-stream"
        storage = DB().storage()
        bucket = storage.from_(SOIL_BUCKET)
        bucket.upload(path, content, {"content-type": mime, "upsert": "true"})
        try:
            signed = bucket.create_signed_url(path, 60 * 60 * 24 * 7)
            if isinstance(signed, dict):
                return signed.get("signedURL") or signed.get("signed_url") or signed.get("signedUrl")
            if isinstance(signed, str):
                return signed
        except Exception:
            pass
        try:
            return bucket.get_public_url(path)
        except Exception:
            return None
    except Exception:
        return None


def _insert_soil_draft(draft: dict, optional: dict) -> dict:
    """Insert a soil row, omitting optional migrated columns if the schema is older."""
    row = {**draft, **{k: v for k, v in optional.items() if v is not None}}
    try:
        res = DB().table("soil_health").insert(row).execute()
    except Exception as exc:
        if optional and ("column" in str(exc).lower() or "schema cache" in str(exc).lower()):
            res = DB().table("soil_health").insert(draft).execute()
        else:
            raise
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to save soil record"}})
    return res.data[0]


@router.get("/reports")
def list_soil_reports(
    fieldid: Optional[int] = Query(default=None),
    user: AuthUser = Depends(get_current_user),
):
    q = DB().table("soil_health").select("*")
    if user.role != "admin":
        q = q.eq("fid", user.fid)
    if fieldid is not None:
        q = q.eq("fieldid", fieldid)
    try:
        res = q.order("created_at", desc=True).execute()
    except Exception:
        res = q.execute()
    rows = list(res.data or [])
    names = _field_names([r.get("fieldid") for r in rows])
    for r in rows:
        r["field_name"] = names.get(r.get("fieldid"))
    return {"success": True, "data": rows, "items": rows, "total": len(rows)}


@router.post("", status_code=201)
def create_soil_manual(payload: SoilCreate, user: AuthUser = Depends(get_current_user)):
    # ensure farmer owns the field
    field = assert_farmer_owns_field(user, payload.fieldid)
    row = {
        "fieldid": payload.fieldid,
        "fid": field.get("fid"),
        "ph": payload.ph,
        "nitrogen": payload.nitrogen,
        "phosphorus": payload.phosphorus,
        "potassium": payload.potassium,
        "organic_carbon": payload.organic_carbon,
        "source": payload.source,
        "raw_text": payload.raw_text,
        "is_verified": False,
    }
    res = DB().table("soil_health").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to save soil record"}})
    return res.data[0]


@router.post("/ocr")
async def soil_ocr(fieldid: str, file: UploadFile = File(...), user: AuthUser = Depends(get_current_user)):
    """Upload a soil card image/PDF. Uses Sarvam Document AI when configured.
    Returns a draft with is_verified=false. Never fabricates values.
    """
    try:
        fieldid_int = int(fieldid)
    except Exception:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_fieldid", "message": "fieldid must be a number"}})
    field = assert_farmer_owns_field(user, fieldid_int)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail={"error": {"code": "empty_file", "message": "Uploaded file is empty"}})

    extracted = None
    ocr_error = None
    try:
        from app.services.sarvam import ocr_soil_card
        extracted = await ocr_soil_card(content, filename=file.filename or "soil.jpg")
    except Exception as e:
        ocr_error = str(e)

    report_url = _upload_report_file(user.fid, fieldid_int, file.filename or "soil.jpg", content)

    draft = {
        "fieldid": fieldid_int,
        "fid": field.get("fid"),
        "ph": None,
        "nitrogen": None,
        "phosphorus": None,
        "potassium": None,
        "organic_carbon": None,
        "source": "ocr",
        "raw_text": extracted.get("raw_text") if isinstance(extracted, dict) else None,
        "report_url": report_url,
        "is_verified": False,
    }
    # only fill values if OCR actually returned them
    if isinstance(extracted, dict):
        for k in ("ph", "nitrogen", "phosphorus", "potassium", "organic_carbon"):
            if k in extracted and extracted[k] is not None:
                draft[k] = extracted[k]

    analysis_result = None
    if isinstance(extracted, dict):
        analysis_result = {
            "ocr_engine": extracted.get("ocr_engine"),
            "source_confidence": extracted.get("source_confidence"),
            "values_found": [k for k in ("ph", "nitrogen", "phosphorus", "potassium", "organic_carbon") if draft.get(k) is not None],
            "note": extracted.get("note"),
        }

    out = _insert_soil_draft(draft, {"image_url": report_url, "analysis_result": analysis_result})
    if isinstance(extracted, dict):
        out["extracted_details"] = extracted
        for k in (
            "ec",
            "sulphur",
            "magnesium",
            "zinc",
            "iron",
            "copper",
            "boron",
            "card_number",
            "sample_id",
            "farmer_name",
            "father_husband_name",
            "village",
            "tehsil",
            "district",
            "state",
            "total_land_holding",
            "sample_date",
            "soil_type",
            "soil_colour",
            "soil_texture",
            "location",
            "nutrient_statuses",
            "fertilizer_recommendations",
            "nutrient_recommendations",
            "crop_recommendations",
        ):
            if k in extracted and extracted[k] is not None:
                out[k] = extracted[k]
    found_any = bool(
        isinstance(extracted, dict)
        and any(
            extracted.get(k) is not None
            for k in (
                "ph", "ec", "organic_carbon", "nitrogen", "phosphorus", "potassium",
                "sulphur", "magnesium", "zinc", "iron", "copper", "boron",
                "farmer_name", "card_number", "sample_id",
            )
        )
    )
    out["ocr_status"] = "extracted" if found_any else "unavailable"
    if ocr_error:
        out["ocr_note"] = "OCR could not be completed. Please enter values manually."
    elif isinstance(extracted, dict) and extracted.get("note"):
        out["ocr_note"] = extracted.get("note")
    if not report_url:
        out["upload_note"] = "The original file could not be stored (storage bucket may be missing). Values can still be reviewed manually."
    out["is_verified"] = False
    return out


@router.post("/analyze")
def analyze_soil(payload: SoilAnalyzeRequest, user: AuthUser = Depends(get_current_user)):
    """Rule-based interpretation of real soil values only.

    If fieldid is given and no values are supplied, the latest stored soil
    record for that field is used. Missing values are never invented.
    """
    values: Dict[str, Optional[float]] = {
        "ph": payload.ph,
        "nitrogen": payload.nitrogen,
        "phosphorus": payload.phosphorus,
        "potassium": payload.potassium,
        "organic_carbon": payload.organic_carbon,
    }
    source = "provided"
    if all(v is None for v in values.values()) and payload.fieldid is not None:
        assert_farmer_owns_field(user, payload.fieldid)
        try:
            res = DB().table("soil_health").select("*").eq("fieldid", payload.fieldid).order("created_at", desc=True).limit(1).execute()
        except Exception:
            res = DB().table("soil_health").select("*").eq("fieldid", payload.fieldid).limit(1).execute()
        rows = res.data or []
        if not rows:
            raise HTTPException(
                status_code=404,
                detail={"error": {"code": "no_soil_report", "message": "No soil report found for this field yet."}},
            )
        row = rows[0]
        for k in values:
            val = row.get(k)
            values[k] = val if isinstance(val, (int, float)) else None
        source = "stored_report"

    if all(v is None for v in values.values()):
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "no_values", "message": "Provide soil values or a fieldid with a saved soil report."}},
        )

    notes: List[Dict[str, str]] = []
    ph = values["ph"]
    if isinstance(ph, (int, float)):
        if ph < 6.0:
            notes.append({"key": "ph", "level": "low", "message": f"Recorded pH {ph:g} is acidic. Consult a local agriculture officer before applying lime."})
        elif ph > 8.5:
            notes.append({"key": "ph", "level": "high", "message": f"Recorded pH {ph:g} is alkaline. Discuss gypsum or organic matter with an agriculture officer."})
        else:
            notes.append({"key": "ph", "level": "normal", "message": f"Recorded pH {ph:g} is in the neutral range."})
    for key, label in (("nitrogen", "Nitrogen"), ("phosphorus", "Phosphorus"), ("potassium", "Potassium")):
        val = values[key]
        if isinstance(val, (int, float)):
            if val < 30:
                notes.append({"key": key, "level": "low", "message": f"Recorded {label} ({val:g}) is low. Confirm on your soil health card and follow local fertilizer advice."})
            else:
                notes.append({"key": key, "level": "ok", "message": f"Recorded {label} is {val:g}."})
    oc = values["organic_carbon"]
    if isinstance(oc, (int, float)):
        if oc < 0.5:
            notes.append({"key": "organic_carbon", "level": "low", "message": f"Recorded organic carbon ({oc:g}) is low. Adding organic matter is generally beneficial; consult local advice."})
        else:
            notes.append({"key": "organic_carbon", "level": "ok", "message": f"Recorded organic carbon is {oc:g}."})

    missing = [k for k, v in values.items() if v is None]
    return {
        "success": True,
        "data": {
            "fieldid": payload.fieldid,
            "values": values,
            "missing": missing,
            "findings": notes,
            "source": source,
            "disclaimer": "This is general guidance from recorded soil values only, not a confirmed diagnosis or fertilizer dose.",
        },
        "message": "Soil analysis completed from recorded values." if notes else "No values available to analyze.",
    }


@router.patch("/{soil_id}")
def update_soil(soil_id: str, payload: SoilCreate, user: AuthUser = Depends(get_current_user)):
    # fetch existing
    res = DB().table("soil_health").select("*").eq("soil_id", soil_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Soil record not found"}})
    row = rows[0]
    assert_farmer_owns_field(user, int(row["fieldid"]))
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    updates.pop("fieldid", None)
    updates["is_verified"] = False  # any edit resets verification
    out = DB().table("soil_health").update(updates).eq("soil_id", soil_id).execute()
    return (out.data or [row])[0]


@router.post("/{soil_id}/confirm")
def confirm_soil(soil_id: str, payload: SoilConfirm, user: AuthUser = Depends(get_current_user)):
    res = DB().table("soil_health").select("*").eq("soil_id", soil_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Soil record not found"}})
    row = rows[0]
    assert_farmer_owns_field(user, int(row["fieldid"]))
    out = DB().table("soil_health").update({"is_verified": payload.is_verified}).eq("soil_id", soil_id).execute()
    return (out.data or [row])[0]
