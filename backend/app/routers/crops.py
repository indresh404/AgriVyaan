from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user
from app.schemas.crop import CropCreate, CropUpdate

router = APIRouter(prefix="/crops", tags=["crops"])

VALID_STATUS = {"active", "harvested", "failed", "archived"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _with_field_names(rows: list[dict]) -> list[dict]:
    if not rows:
        return rows
    field_ids = sorted({r.get("field_id") for r in rows if r.get("field_id") is not None})
    names: Dict[Any, str] = {}
    if field_ids:
        try:
            fields = DB().table("fields").select("fieldid,name").in_("fieldid", field_ids).execute()
            names = {f.get("fieldid"): f.get("name") for f in (fields.data or [])}
        except Exception:
            names = {}
    for r in rows:
        r["field_name"] = names.get(r.get("field_id"))
    return rows


def _get_owned_crop(crop_id: str, user: AuthUser) -> dict:
    try:
        uuid.UUID(str(crop_id))
    except Exception:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_id", "message": "Invalid crop id"}})
    res = DB().table("crops").select("*").eq("id", crop_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Crop not found"}})
    row = rows[0]
    if user.role != "admin" and str(row.get("fid")) != user.fid:
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "You can only access your own crops"}})
    return row


@router.get("")
def list_crops(
    field_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    user: AuthUser = Depends(get_current_user),
):
    q = DB().table("crops").select("*")
    if user.role != "admin":
        q = q.eq("fid", user.fid)
    if field_id is not None:
        q = q.eq("field_id", field_id)
    if status:
        q = q.eq("status", status)
    res = q.order("created_at", desc=True).execute()
    rows = _with_field_names(list(res.data or []))
    return {"success": True, "data": rows, "items": rows, "total": len(rows)}


@router.post("", status_code=201)
def create_crop(payload: CropCreate, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, payload.field_id)
    if payload.status not in VALID_STATUS:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_status", "message": f"Status must be one of {sorted(VALID_STATUS)}"}})

    # One active crop per field keeps the app simple for farmers.
    if (payload.status or "active") == "active":
        existing = (
            DB().table("crops")
            .select("id,crop_name")
            .eq("field_id", payload.field_id)
            .eq("fid", field.get("fid") or user.fid)
            .eq("status", "active")
            .limit(1)
            .execute()
        )
        rows = existing.data or []
        if rows:
            crop_id = rows[0].get("id")
            updates = {
                "crop_name": payload.crop_name.strip(),
                "variety": payload.variety,
                "sowing_date": payload.sowing_date,
                "expected_harvest_date": payload.expected_harvest_date,
                "growth_stage": payload.growth_stage or "Germination",
                "status": "active",
                "notes": payload.notes,
                "updated_at": _now(),
            }
            res = DB().table("crops").update(updates).eq("id", crop_id).execute()
            created = (res.data or [{**rows[0], **updates}])[0]
            try:
                DB().table("fields").update({
                    "crop_type": payload.crop_name.strip(),
                    "variety": payload.variety,
                    "planting_date": payload.sowing_date,
                }).eq("fieldid", payload.field_id).execute()
            except Exception:
                pass
            created["field_name"] = field.get("name")
            return {"success": True, "data": created, "message": "Crop updated (one active crop per field)"}

    row = {
        "field_id": payload.field_id,
        "fid": field.get("fid") or user.fid,
        "crop_name": payload.crop_name.strip(),
        "variety": payload.variety,
        "sowing_date": payload.sowing_date,
        "expected_harvest_date": payload.expected_harvest_date,
        "growth_stage": payload.growth_stage or "Germination",
        "status": payload.status,
        "notes": payload.notes,
        "updated_at": _now(),
    }
    res = DB().table("crops").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to create crop"}})
    created = res.data[0]
    # Keep the legacy fields.crop_type/variety/planting_date columns in sync so
    # the fields list reflects the latest crop.
    try:
        DB().table("fields").update({
            "crop_type": payload.crop_name.strip(),
            "variety": payload.variety,
            "planting_date": payload.sowing_date,
        }).eq("fieldid", payload.field_id).execute()
    except Exception:
        pass
    created["field_name"] = field.get("name")
    return {"success": True, "data": created, "message": "Crop created"}


@router.get("/{crop_id}")
def get_crop(crop_id: str, user: AuthUser = Depends(get_current_user)):
    row = _get_owned_crop(crop_id, user)
    return {"success": True, "data": _with_field_names([row])[0]}


@router.put("/{crop_id}")
@router.patch("/{crop_id}")
def update_crop(crop_id: str, payload: CropUpdate, user: AuthUser = Depends(get_current_user)):
    row = _get_owned_crop(crop_id, user)
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "status" in updates and updates["status"] not in VALID_STATUS:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_status", "message": f"Status must be one of {sorted(VALID_STATUS)}"}})
    if not updates:
        return {"success": True, "data": row}
    updates["updated_at"] = _now()
    res = DB().table("crops").update(updates).eq("id", crop_id).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Crop not found"}})
    out = res.data[0]
    if updates.get("crop_name"):
        try:
            DB().table("fields").update({
                "crop_type": updates["crop_name"],
                **({"variety": updates["variety"]} if "variety" in updates else {}),
                **({"planting_date": updates["sowing_date"]} if "sowing_date" in updates else {}),
            }).eq("fieldid", row["field_id"]).execute()
        except Exception:
            pass
    return {"success": True, "data": out, "message": "Crop updated"}


@router.delete("/{crop_id}")
def delete_crop(crop_id: str, user: AuthUser = Depends(get_current_user)):
    _get_owned_crop(crop_id, user)
    DB().table("crops").delete().eq("id", crop_id).execute()
    return {"success": True, "data": {"id": crop_id}, "message": "Crop deleted"}
