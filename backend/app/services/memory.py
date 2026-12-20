"""Crop memory service: write/read/purge."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from app.config import get_settings
from app.db import DB

ALLOWED_EVENT_TYPES = {
    "scan", "zone_scores", "weather", "finding", "verification",
    "advice", "action", "followup", "soil_link", "agent_note",
}


def write_memory(*, fieldid: int, fid: str, event_type: str, payload: Dict[str, Any], event_at: Optional[datetime] = None) -> Dict[str, Any]:
    if event_type not in ALLOWED_EVENT_TYPES:
        raise ValueError(f"Invalid event_type: {event_type}")
    settings = get_settings()
    now = event_at or datetime.now(timezone.utc)
    row = {
        "fieldid": fieldid,
        "fid": fid,
        "event_type": event_type,
        "payload": payload,
        "event_at": now.isoformat(),
        "expires_at": (now + timedelta(days=settings.memory_retention_days)).isoformat(),
    }
    res = DB().table("crop_memory").insert(row).execute()
    return (res.data or [row])[0]


def list_memory(*, fieldid: int, limit: int = 50, offset: int = 0) -> List[Dict[str, Any]]:
    res = (
        DB().table("crop_memory")
        .select("*")
        .eq("fieldid", fieldid)
        .order("event_at", desc=True)
        .range(offset, offset + limit - 1)
        .execute()
    )
    return res.data or []


def purge_expired() -> int:
    """Delete expired memory rows. Returns count (best-effort)."""
    now = datetime.now(timezone.utc).isoformat()
    # Supabase-py doesn't return count easily for delete; do select-then-delete pattern
    res = DB().table("crop_memory").select("memory_id").lt("expires_at", now).execute()
    rows = res.data or []
    for r in rows:
        try:
            DB().table("crop_memory").delete().eq("memory_id", r["memory_id"]).execute()
        except Exception:
            pass
    return len(rows)
