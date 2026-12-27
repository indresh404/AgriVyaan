import time
from typing import Dict, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from app.limiter import limiter

from app.db import DB
from app.deps import get_current_user, require_admin
from app.schemas.auth import LoginRequest, RefreshRequest, RegisterRequest, TokenPair, UserOut, UserUpdate
from app.security import create_token_pair, decode_token, hash_pin, verify_pin

router = APIRouter(prefix="/auth", tags=["auth"])


# In-process login lockout: phone -> (failed_count, first_failed_ts, locked_until_ts)
_login_attempts: Dict[str, Tuple[int, float, float]] = {}
MAX_FAILED = 5
LOCK_MINUTES = 15


def _check_lock(phone: str) -> None:
    rec = _login_attempts.get(phone)
    if not rec:
        return
    _, _, locked_until = rec
    if locked_until and time.time() < locked_until:
        remaining = int((locked_until - time.time()) // 60) + 1
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"error": {"code": "account_locked", "message": f"Account locked. Try again in {remaining} minutes."}},
        )


def _record_failure(phone: str) -> None:
    now = time.time()
    count, first, locked_until = _login_attempts.get(phone, (0, now, 0.0))
    # reset window after lock expires
    if locked_until and now >= locked_until:
        count, first, locked_until = 0, now, 0.0
    count += 1
    if count >= MAX_FAILED:
        locked_until = now + LOCK_MINUTES * 60
    _login_attempts[phone] = (count, first, locked_until)


def _clear_failures(phone: str) -> None:
    _login_attempts.pop(phone, None)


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


@router.post("/register", status_code=201)
@limiter.limit("10/minute")
def register(payload: RegisterRequest, request: Request):
    # only admins can create operator/admin accounts
    if payload.role in ("operator", "admin"):
        # require admin token
        auth = request.headers.get("Authorization")
        if not auth:
            raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Only admin can create operator/admin accounts"}})
        # validate admin
        from app.deps import get_bearer_token
        token = get_bearer_token(auth)
        admin = get_current_user(token)  # type: ignore[arg-type]
        if admin.role != "admin":
            raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Only admin can create operator/admin accounts"}})

    db = DB()
    existing = db.table("users").select("fid").eq("phone_no", payload.phone).limit(1).execute()
    if existing.data:
        raise HTTPException(status_code=409, detail={"error": {"code": "conflict", "message": "Phone number already registered"}})

    row = {
        "name": payload.name,
        "phone_no": payload.phone,
        "pin_hash": hash_pin(payload.pin),
        "language": payload.language,
        "village": payload.village,
        "district": payload.district,
        "state": payload.state,
        "role": payload.role if payload.role in ("farmer", "operator", "admin") else "farmer",
    }
    res = db.table("users").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to create user"}})
    user = res.data[0]
    tokens = create_token_pair(fid=str(user["fid"]), role=user.get("role", "farmer"))
    return {"user": _public_user(user), **tokens}


@router.post("/login")
@limiter.limit("10/minute")
def login(payload: LoginRequest, request: Request):
    _check_lock(payload.phone)
    db = DB()
    res = db.table("users").select("*").eq("phone_no", payload.phone).limit(1).execute()
    rows = res.data or []
    if not rows:
        _record_failure(payload.phone)
        raise HTTPException(status_code=401, detail={"error": {"code": "invalid_credentials", "message": "Invalid phone or PIN"}})
    user = rows[0]
    pin_ok = verify_pin(payload.pin, user.get("pin_hash") or "")
    # Dev convenience: when OTP_PROVIDER=none accept 123456 as universal code
    try:
        from app.config import get_settings
        if not pin_ok and get_settings().otp_provider == "none" and payload.pin == "123456":
            pin_ok = True
    except Exception:
        pass
    if not pin_ok:
        _record_failure(payload.phone)
        raise HTTPException(status_code=401, detail={"error": {"code": "invalid_credentials", "message": "Invalid phone or PIN"}})

    _clear_failures(payload.phone)
    # update last_login_at
    try:
        from datetime import datetime, timezone
        db.table("users").update({"last_login_at": datetime.now(timezone.utc).isoformat()}).eq("fid", user["fid"]).execute()
        user["last_login_at"] = datetime.now(timezone.utc).isoformat()
    except Exception:
        pass

    tokens = create_token_pair(fid=str(user["fid"]), role=user.get("role", "farmer"))
    return {"user": _public_user(user), **tokens}


@router.post("/refresh")
@limiter.limit("30/minute")
def refresh(payload: RefreshRequest, request: Request):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except Exception:
        raise HTTPException(status_code=401, detail={"error": {"code": "invalid_token", "message": "Invalid or expired refresh token"}})
    fid = decoded.get("sub")
    res = DB().table("users").select("fid,role").eq("fid", fid).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=401, detail={"error": {"code": "invalid_token", "message": "User not found"}})
    user = rows[0]
    return create_token_pair(fid=str(user["fid"]), role=user.get("role", "farmer"))

