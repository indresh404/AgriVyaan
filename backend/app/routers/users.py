from fastapi import APIRouter, Depends, HTTPException

from app.db import DB
from app.deps import AuthUser, get_current_user
from app.schemas.auth import UserUpdate

router = APIRouter(tags=["users"])


def _public_user(row: dict) -> dict:
    return {
        "fid": str(row.get("fid")),
        "name": row.get("name"),
        "phone_no": row.get("phone_no"),
        "village": row.get("village"),
        "district": row.get("district"),
        "state": row.get("state"),
        "language": row.get("language"),
        "role": row.get("role", "farmer"),
        "created_at": row.get("created_at"),
        "last_login_at": row.get("last_login_at"),
    }


@router.get("/me")
def get_me(user: AuthUser = Depends(get_current_user)):
    return _public_user(user)


@router.patch("/me")
def update_me(payload: UserUpdate, user: AuthUser = Depends(get_current_user)):
    updates = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not updates:
        return _public_user(user)
    res = DB().table("users").update(updates).eq("fid", user.fid).execute()
    if not res.data:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "User not found"}})
    return _public_user(res.data[0])


@router.delete("/me")
def delete_me(user: AuthUser = Depends(get_current_user)):
    """Delete all user data (privacy requirement)."""
    db = DB()
    fid = user.fid
    # delete dependent rows in order (best-effort; FK constraints may vary)
    for table, col in [
        ("pending_actions", "fid"),
        ("crop_memory", "fid"),
        ("reports", "fid"),
        ("scans", "fid"),
        ("bookings", "fid"),
        ("soil_health", "fid"),
        ("fields", "fid"),
    ]:
        try:
            db.table(table).delete().eq(col, fid).execute()
        except Exception:
            pass
    db.table("users").delete().eq("fid", fid).execute()
    return {"message": "Account and all associated data deleted"}
