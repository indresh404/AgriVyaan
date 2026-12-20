from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user
from app.services.memory import list_memory, write_memory

router = APIRouter(tags=["memory"])


@router.get("/fields/{fieldid}/memory")
def get_field_memory(
    fieldid: int,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    assert_farmer_owns_field(user, fieldid)
    items = list_memory(fieldid=fieldid, limit=limit, offset=offset)
    return {"items": items, "total": len(items), "limit": limit, "offset": offset}


@router.get("/fields/{fieldid}/timeline")
def get_field_timeline(
    fieldid: int,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    assert_farmer_owns_field(user, fieldid)
    items = list_memory(fieldid=fieldid, limit=limit, offset=offset)
    # timeline is same as memory but returned in chronological order for UI
    items_sorted = list(reversed(items))
    return {"items": items_sorted, "total": len(items_sorted), "limit": limit, "offset": offset}


@router.post("/fields/{fieldid}/actions")
def mark_action_done(fieldid: int, payload: dict, user: AuthUser = Depends(get_current_user)):
    """Record a farmer action (mark done)."""
    field = assert_farmer_owns_field(user, fieldid)
    note = str(payload.get("note") or "Action marked done")
    row = write_memory(
        fieldid=fieldid,
        fid=user.fid,
        event_type="action",
        payload={"note": note, "action": payload.get("action"), "is_demo": bool(payload.get("is_demo", False))},
    )
    return row
