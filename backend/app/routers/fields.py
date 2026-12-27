from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import DB
from app.deps import AuthUser, assert_field_access, assert_farmer_owns_field, get_current_user, require_operator_or_admin
from app.schemas.fields import BoundaryUpdate, FieldCreate, FieldUpdate

router = APIRouter(prefix="/fields", tags=["fields"])


def _maybe_h3(lat: Optional[float], lon: Optional[float]) -> Optional[str]:
    if lat is None or lon is None:
        return None
    try:
        import h3
        return h3.latlng_to_cell(lat, lon, 8)
    except Exception:
        return None


@router.post("", status_code=201)
def create_field(payload: FieldCreate, user: AuthUser = Depends(get_current_user)):
    if user.role not in ("farmer", "admin"):
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Only farmers or admins can create fields"}})
    row = {
        "fid": user.fid,
        "name": payload.name,
        "lat": payload.lat,
        "long": payload.long,
        "area_ha": payload.area_ha,
        "crop_type": payload.crop_type or "potato",
        "variety": payload.variety,
        "planting_date": payload.planting_date,
        "boundary_geojson": payload.boundary_geojson,
        "h3_index": _maybe_h3(payload.lat, payload.long),
    }
    res = DB().table("fields").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to create field"}})
    return res.data[0]


@router.get("")
def list_fields(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    db = DB()
    q = db.table("fields").select("*", count="exact")
    if user.role == "farmer":
        q = q.eq("fid", user.fid)
    elif user.role == "operator":
        # fields for bookings assigned to operator
        b = db.table("bookings").select("fieldid").eq("assigned_operator", user.fid).execute()
        fieldids = list({r["fieldid"] for r in (b.data or []) if r.get("fieldid") is not None})
        if not fieldids:
            return {"items": [], "total": 0, "limit": limit, "offset": offset}
        q = q.in_("fieldid", fieldids)
    # admin sees all
    res = q.order("fieldid", desc=True).range(offset, offset + limit - 1).execute()
    return {"items": res.data or [], "total": res.count or 0, "limit": limit, "offset": offset}


@router.get("/{fieldid}")
def get_field(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    return field


@router.patch("/{fieldid}")
def update_field(fieldid: int, payload: FieldUpdate, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    # farmers can update own fields; operators cannot update field details except boundary endpoint
    if user.role == "operator":
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Operators cannot edit field details"}})
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "lat" in updates or "long" in updates:
        lat = updates.get("lat", field.get("lat"))
        lon = updates.get("long", field.get("long"))
        updates["h3_index"] = _maybe_h3(lat, lon)
    if not updates:
        return field
    res = DB().table("fields").update(updates).eq("fieldid", fieldid).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Field not found"}})
    return res.data[0]


@router.delete("/{fieldid}")
def delete_field(fieldid: int, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, fieldid)
    if user.role == "operator":
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Operators cannot delete fields"}})
    DB().table("fields").delete().eq("fieldid", fieldid).execute()
    return {"message": "Field deleted", "fieldid": fieldid}


@router.post("/{fieldid}/boundary")
def set_boundary(fieldid: int, payload: BoundaryUpdate, user: AuthUser = Depends(require_operator_or_admin)):
    # operator must be assigned; admin ok
    assert_farmer_owns_field(user, fieldid)
    geo = payload.boundary_geojson
    if not isinstance(geo, dict) or "type" not in geo:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_geojson", "message": "boundary_geojson must be a GeoJSON object"}})
    res = DB().table("fields").update({"boundary_geojson": geo}).eq("fieldid", fieldid).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Field not found"}})
    return res.data[0]
