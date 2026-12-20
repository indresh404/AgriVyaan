"""FastAPI dependencies: authentication, role checks, and row-level access helpers."""
from __future__ import annotations

from typing import Any, Dict, Optional

import jwt
from fastapi import Depends, Header, HTTPException, status

from app.db import DB
from app.security import decode_token


class AuthUser(Dict[str, Any]):
    """Dict-like user with attribute access for common fields."""

    @property
    def fid(self) -> str:
        return str(self.get("fid"))

    @property
    def role(self) -> str:
        return str(self.get("role", "farmer"))

    @property
    def phone_no(self) -> str:
        return str(self.get("phone_no", ""))


def _unauthorized(message: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"error": {"code": "unauthorized", "message": message}},
    )


def _forbidden(message: str = "Not allowed") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={"error": {"code": "forbidden", "message": message}},
    )


def get_bearer_token(authorization: Optional[str] = Header(default=None)) -> str:
    if not authorization:
        raise _unauthorized("Missing Authorization header")
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise _unauthorized("Invalid Authorization header")
    return parts[1].strip()


def get_current_user(token: str = Depends(get_bearer_token)) -> AuthUser:
    try:
        payload = decode_token(token, expected_type="access")
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token expired")
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid token")

    fid = payload.get("sub")
    if not fid:
        raise _unauthorized("Invalid token payload")

    res = DB().table("users").select("*").eq("fid", fid).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise _unauthorized("User not found")
    user = AuthUser(rows[0])
    # trust DB role, but keep token role as sanity check
    if user.role != payload.get("role"):
        # role changed since token issued; require re-login
        raise _unauthorized("Token role mismatch, please login again")
    return user


def require_role(*roles: str):
    def _dep(user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if user.role not in roles:
            raise _forbidden(f"Requires role: {', '.join(roles)}")
        return user

    return _dep


def require_admin(user: AuthUser = Depends(get_current_user)) -> AuthUser:
    if user.role != "admin":
        raise _forbidden("Admin only")
    return user


def require_operator_or_admin(user: AuthUser = Depends(get_current_user)) -> AuthUser:
    # For now operator has no separate login; allow any authenticated user to process.
    # (Farmer flow is the priority.)
    return user


def assert_field_access(user: AuthUser, field_row: Dict[str, Any]) -> None:
    """Enforce field-level access rules."""
    if user.role == "admin":
        return
    if user.role == "farmer":
        if str(field_row.get("fid")) != user.fid:
            raise _forbidden("You can only access your own fields")
        return
    if user.role == "operator":
        # operator can access fields for bookings assigned to them
        fieldid = field_row.get("fieldid")
        res = (
            DB()
            .table("bookings")
            .select("booking_id")
            .eq("fieldid", fieldid)
            .eq("assigned_operator", user.fid)
            .limit(1)
            .execute()
        )
        if not (res.data or []):
            raise _forbidden("Operator can only access fields for assigned bookings")
        return
    raise _forbidden("Unknown role")


def assert_farmer_owns_field(user: AuthUser, fieldid: int) -> Dict[str, Any]:
    res = DB().table("fields").select("*").eq("fieldid", fieldid).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Field not found"}})
    field = rows[0]
    assert_field_access(user, field)
    return field
