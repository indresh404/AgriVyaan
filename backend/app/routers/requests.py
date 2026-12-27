from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user, require_operator_or_admin
from app.schemas.fields import BookingCreate, BookingUpdate

router = APIRouter(tags=["requests"])

VALID_STATUSES = {
    "Pending", "Reviewed", "Scheduled", "InProgress",
    "FlightCompleted", "ReportPending", "ReportReady", "Cancelled",
}

STATUS_PRIORITY = {
    "Pending": 0, "Reviewed": 1, "Scheduled": 2, "InProgress": 3,
    "FlightCompleted": 4, "ReportPending": 5, "ReportReady": 6, "Cancelled": 9,
}


@router.post("/requests", status_code=201)
def create_request(payload: BookingCreate, user: AuthUser = Depends(get_current_user)):
    field = assert_farmer_owns_field(user, payload.fieldid)
    row = {
        "fid": field.get("fid"),
        "fieldid": payload.fieldid,
        "preferred_date": payload.preferred_date,
        "preferred_time_slot": payload.preferred_time_slot,
        "service_type": payload.service_type or "scan",
        "notes": payload.notes,
        "status": "Pending",
    }
    res = DB().table("bookings").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to create request"}})
    return res.data[0]


@router.get("/requests")
def list_requests(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    db = DB()
    q = db.table("bookings").select("*", count="exact")
    if user.role == "farmer":
        q = q.eq("fid", user.fid)
    elif user.role == "operator":
        q = q.eq("assigned_operator", user.fid)
    # admin sees all
    if status_filter:
        q = q.eq("status", status_filter)
    res = q.order("booking_id", desc=True).range(offset, offset + limit - 1).execute()
    return {"items": res.data or [], "total": res.count or 0, "limit": limit, "offset": offset}


@router.patch("/requests/{booking_id}")
def update_request(booking_id: int, payload: BookingUpdate, user: AuthUser = Depends(get_current_user)):
    db = DB()
    res = db.table("bookings").select("*").eq("booking_id", booking_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Request not found"}})
    row = rows[0]

    # access: farmer owns it; operator assigned; admin all
    if user.role == "farmer" and str(row.get("fid")) != user.fid:
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Not your request"}})
    if user.role == "operator" and str(row.get("assigned_operator")) != user.fid:
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Not assigned to you"}})

    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if "status" in updates and updates["status"] not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_status", "message": f"Status must be one of {sorted(VALID_STATUSES)}"}})

    # farmers can only cancel or update notes/preferences; operators/admin can change status/assignment
    if user.role == "farmer":
        allowed = {"preferred_date", "preferred_time_slot", "notes", "status"}
        if set(updates.keys()) - allowed:
            raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Farmers can only update preferences, notes, or cancel"}})
        if "status" in updates and updates["status"] != "Cancelled":
            raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Farmers can only set status to Cancelled"}})
        if updates.get("status") == "Cancelled":
            if row.get("status", "Pending") not in {"Pending", "Reviewed", "Scheduled"}:
                raise HTTPException(status_code=409, detail={"error": {"code": "cancellation_unavailable", "message": "This booking can no longer be cancelled"}})
            created_at = row.get("created_at")
            try:
                booked_at = (
                    created_at
                    if isinstance(created_at, datetime)
                    else datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
                )
            except (TypeError, ValueError):
                raise HTTPException(status_code=409, detail={"error": {"code": "cancellation_unavailable", "message": "The booking time is unavailable, so this booking cannot be cancelled"}})
            if booked_at.tzinfo is None:
                booked_at = booked_at.replace(tzinfo=timezone.utc)
            now = datetime.now(timezone.utc)
            if booked_at > now or now - booked_at >= timedelta(hours=8):
                raise HTTPException(status_code=409, detail={"error": {"code": "cancellation_window_expired", "message": "Bookings can only be cancelled within 8 hours of placing them"}})

    updates["updated_at"] = datetime.now(timezone.utc).isoformat()
    out = db.table("bookings").update(updates).eq("booking_id", booking_id).execute()
    return (out.data or [row])[0]


@router.get("/operator/queue")
def operator_queue(
    limit: int = Query(default=50, ge=1, le=200),
    user: AuthUser = Depends(require_operator_or_admin),
):
    db = DB()
    q = db.table("bookings").select("*")
    if user.role == "operator":
        q = q.eq("assigned_operator", user.fid)
    # show active requests
    res = q.execute()
    items = res.data or []
    # deterministic ranking: status priority, then preferred_date (soonest), then booking_id
    def sort_key(r):
        status = r.get("status", "Pending")
        prio = STATUS_PRIORITY.get(status, 5)
        pref = r.get("preferred_date") or "9999-12-31"
        return (prio, pref, r.get("booking_id") or 0)
    items = [r for r in items if r.get("status") not in ("Cancelled", "ReportReady")]
    items.sort(key=sort_key)
    return {"items": items[:limit], "total": len(items), "limit": limit, "offset": 0}
