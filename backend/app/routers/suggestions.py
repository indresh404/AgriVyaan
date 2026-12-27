from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import DB
from app.deps import AuthUser, get_current_user
from app.schemas.crop import SuggestionUpdate

router = APIRouter(prefix="/suggestions", tags=["suggestions"])

VALID_STATUS = {"open", "completed", "dismissed"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_owned(suggestion_id: str, user: AuthUser) -> dict:
    try:
        uuid.UUID(str(suggestion_id))
    except Exception:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_id", "message": "Invalid suggestion id"}})
    res = DB().table("suggestions").select("*").eq("id", suggestion_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Suggestion not found"}})
    row = rows[0]
    if user.role != "admin" and str(row.get("fid")) != user.fid:
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "You can only access your own suggestions"}})
    return row


@router.get("")
def list_suggestions(
    status: Optional[str] = Query(default=None),
    user: AuthUser = Depends(get_current_user),
):
    q = DB().table("suggestions").select("*")
    if user.role != "admin":
        q = q.eq("fid", user.fid)
    if status:
        q = q.eq("status", status)
    res = q.order("created_at", desc=True).execute()
    rows = list(res.data or [])
    return {"success": True, "data": rows, "items": rows, "total": len(rows)}


@router.post("/generate", status_code=201)
def generate_suggestions(user: AuthUser = Depends(get_current_user)):
    """Generate simple rule-based suggestions from the user's real stored data.

    These are labelled as system recommendations, not AI-confirmed diagnoses.
    """
    db = DB()
    fields = (db.table("fields").select("*").eq("fid", user.fid).execute().data or [])
    crops = (db.table("crops").select("*").eq("fid", user.fid).execute().data or [])
    soils = (db.table("soil_health").select("*").eq("fid", user.fid).execute().data or [])
    existing = (db.table("suggestions").select("title,field_id,status").eq("fid", user.fid).execute().data or [])
    open_titles = {
        (str(s.get("title")), str(s.get("field_id")))
        for s in existing
        if s.get("status") == "open"
    }

    field_names = {f.get("fieldid"): f.get("name") for f in fields}
    candidates: List[Dict[str, Any]] = []

    def add(title: str, description: str, category: str, priority: str, field_id: Optional[int] = None, crop_id: Optional[str] = None):
        if (title, str(field_id)) in open_titles:
            return
        open_titles.add((title, str(field_id)))
        candidates.append({
            "fid": user.fid,
            "field_id": field_id,
            "crop_id": crop_id,
            "title": title,
            "description": description,
            "category": category,
            "priority": priority,
            "status": "open",
            "updated_at": _now(),
        })

    today = date.today()
    for crop in crops:
        cname = crop.get("crop_name") or "crop"
        fname = field_names.get(crop.get("field_id")) or "your field"
        cid = crop.get("id")
        fid_ = crop.get("field_id")
        sow = crop.get("sowing_date")
        if sow:
            try:
                sown = date.fromisoformat(str(sow)[:10])
                days = (today - sown).days
                if 0 <= days <= 10:
                    add(
                        f"Monitor early growth of {cname} in {fname}",
                        f"{cname} was sown {days} day(s) ago. Check germination, plant spacing and moisture in {fname}.",
                        "crop_monitoring", "medium", fid_, cid,
                    )
                elif days > 10:
                    add(
                        f"Schedule irrigation check for {cname} in {fname}",
                        f"{cname} in {fname} is {days} days past sowing. Inspect soil moisture and irrigate if the top soil is dry.",
                        "irrigation", "medium", fid_, cid,
                    )
            except Exception:
                pass
        if not crop.get("expected_harvest_date"):
            add(
                f"Add expected harvest date for {cname} in {fname}",
                f"Record the expected harvest date and growth stage for {cname} so reminders stay accurate.",
                "crop_growth", "low", fid_, cid,
            )

    for soil in soils:
        field_id = soil.get("fieldid") or soil.get("field_id")
        fname = field_names.get(field_id) or "your field"
        if soil.get("is_verified") is False:
            add(
                f"Verify soil test values for {fname}",
                f"A soil health draft for {fname} is not verified yet. Review the extracted values and confirm them.",
                "soil_health", "high", field_id, None,
            )
        ph = soil.get("ph")
        if isinstance(ph, (int, float)):
            if ph < 6.0:
                add(
                    f"Soil acidity check for {fname}",
                    f"Recorded soil pH is {ph:.1f} (acidic). Consult a local agriculture officer before applying lime.",
                    "soil_health", "high", field_id, None,
                )
            elif ph > 8.5:
                add(
                    f"Soil alkalinity check for {fname}",
                    f"Recorded soil pH is {ph:.1f} (alkaline). Discuss gypsum or organic matter options with an agriculture officer.",
                    "soil_health", "high", field_id, None,
                )
        for key, label in (("nitrogen", "Nitrogen"), ("phosphorus", "Phosphorus"), ("potassium", "Potassium")):
            val = soil.get(key)
            if isinstance(val, (int, float)) and val < 30:
                add(
                    f"Low {label} reported for {fname}",
                    f"The stored soil test shows low {label} ({val:g}). Confirm with your soil health card and follow local fertilizer advice.",
                    "fertilizer", "medium", field_id, None,
                )

    for field in fields:
        if not any(c.get("field_id") == field.get("fieldid") for c in crops):
            add(
                f"Add crop details for {field.get('name', 'your field')}",
                f"No crop is recorded for {field.get('name', 'your field')} yet. Add the crop, variety and sowing date.",
                "crop_monitoring", "medium", field.get("fieldid"), None,
            )

    created: List[dict] = []
    for row in candidates:
        res = db.table("suggestions").insert(row).execute()
        if res.data:
            created.extend(res.data)

    return {"success": True, "data": created, "created": len(created), "message": f"{len(created)} suggestion(s) generated"}


@router.patch("/{suggestion_id}")
def update_suggestion(suggestion_id: str, payload: SuggestionUpdate, user: AuthUser = Depends(get_current_user)):
    row = _get_owned(suggestion_id, user)
    if payload.status not in VALID_STATUS:
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_status", "message": f"Status must be one of {sorted(VALID_STATUS)}"}})
    updates = {"status": payload.status, "updated_at": _now()}
    res = DB().table("suggestions").update(updates).eq("id", suggestion_id).execute()
    out = (res.data or [{**row, **updates}])[0]
    return {"success": True, "data": out, "message": "Suggestion updated"}
