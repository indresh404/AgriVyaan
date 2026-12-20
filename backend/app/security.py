"""Security utilities: PIN hashing (bcrypt) and JWT creation/verification.

No secrets are logged. All secrets come from config.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Literal

import bcrypt
import jwt

from app.config import get_settings


TokenType = Literal["access", "refresh"]


def hash_pin(pin: str) -> str:
    pin_bytes = pin.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pin_bytes, salt).decode("utf-8")


def verify_pin(pin: str, pin_hash: str) -> bool:
    if not pin_hash:
        return False
    try:
        return bcrypt.checkpw(pin.encode("utf-8"), pin_hash.encode("utf-8"))
    except Exception:
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def create_token(*, fid: str, role: str, token_type: TokenType) -> str:
    settings = get_settings()
    if token_type == "access":
        exp = _now() + timedelta(minutes=settings.jwt_access_minutes)
    else:
        exp = _now() + timedelta(days=settings.jwt_refresh_days)
    payload: Dict[str, Any] = {
        "sub": str(fid),
        "role": role,
        "type": token_type,
        "iat": int(_now().timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str, *, expected_type: TokenType | None = None) -> Dict[str, Any]:
    settings = get_settings()
    payload = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    if expected_type and payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def create_token_pair(*, fid: str, role: str) -> Dict[str, str]:
    return {
        "access_token": create_token(fid=fid, role=role, token_type="access"),
        "refresh_token": create_token(fid=fid, role=role, token_type="refresh"),
        "token_type": "bearer",
    }
