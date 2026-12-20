"""Agent tools (read) and pending-action helpers (write). 

Write tools NEVER execute directly; they create pending actions for confirmation.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from app.db import DB
from app.config import get_settings


def create_pending_action(*, fid: str, tool: str, args: Dict[str, Any]) -> Dict[str, Any]:
    row = {
        "fid": fid,
        "tool": tool,
        "args": args,
        "status": "pending",
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
    }
    res = DB().table("pending_actions").insert(row).execute()
    return (res.data or [row])[0]


def get_pending_action(action_id: str) -> Optional[Dict[str, Any]]:
    res = DB().table("pending_actions").select("*").eq("action_id", action_id).limit(1).execute()
    rows = res.data or []
    return rows[0] if rows else None


def confirm_and_execute(action_id: str, *, fid: str) -> Dict[str, Any]:
    action = get_pending_action(action_id)
    if not action:
        return {"ok": False, "error": "Action not found"}
    if str(action.get("fid")) != str(fid):
        return {"ok": False, "error": "Not your action"}
    if action.get("status") != "pending":
        return {"ok": False, "error": f"Action is {action.get('status')}"}
    # expiry check
    exp = action.get("expires_at")
    if exp:
        try:
            exp_dt = datetime.fromisoformat(exp.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) > exp_dt:
                DB().table("pending_actions").update({"status": "expired"}).eq("action_id", action_id).execute()
                return {"ok": False, "error": "Action expired. Please ask again."}
        except Exception:
            pass

    tool = action.get("tool")
    args = action.get("args") or {}
    result = _execute_tool(tool, args, fid=fid)
    DB().table("pending_actions").update({"status": "executed"}).eq("action_id", action_id).execute()
    return {"ok": True, "tool": tool, "result": result}


def _execute_tool(tool: str, args: Dict[str, Any], *, fid: str) -> Dict[str, Any]:
    db = DB()
    if tool == "book_scan":
        # create booking
        fieldid = args.get("fieldid")
        date = args.get("date")
        row = {"fid": fid, "fieldid": fieldid, "preferred_date": date, "service_type": "scan", "status": "Pending", "notes": "Booked via assistant (confirmed)"}
        res = db.table("bookings").insert(row).execute()
        return {"booking": (res.data or [row])[0]}
    if tool == "cancel_request":
        booking_id = args.get("booking_id")
        res = db.table("bookings").update({"status": "Cancelled"}).eq("booking_id", booking_id).eq("fid", fid).execute()
        return {"cancelled": bool(res.data)}
    if tool == "mark_action_done":
        fieldid = args.get("fieldid")
        note = args.get("note", "Marked done via assistant")
        from app.services.memory import write_memory
        row = write_memory(fieldid=int(fieldid), fid=fid, event_type="action", payload={"note": note, "source": "agent_confirmed"})
        return {"memory": row}
    if tool == "share_report":
        # record intent; actual sharing handled by app
        return {"shared": True, "report_id": args.get("report_id"), "note": "Share recorded. Use the app share button to send."}
    return {"error": "Unknown tool"}
