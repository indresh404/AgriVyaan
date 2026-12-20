from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user
from app.schemas.fields import SoilConfirm, SoilCreate

router = APIRouter(prefix="/soil", tags=["soil"])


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
        "is_verified": False,
    }
    # only fill values if OCR actually returned them
    if isinstance(extracted, dict):
        for k in ("ph", "nitrogen", "phosphorus", "potassium", "organic_carbon"):
            if k in extracted and extracted[k] is not None:
                draft[k] = extracted[k]

    res = DB().table("soil_health").insert(draft).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to save OCR draft"}})
    out = res.data[0]
    out["ocr_status"] = "extracted" if extracted else "unavailable"
    if ocr_error:
        out["ocr_note"] = "OCR could not be completed. Please enter values manually."
    out["is_verified"] = False
    return out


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
