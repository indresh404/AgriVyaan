from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException

from app.db import DB
from app.deps import AuthUser, get_current_user
from app.services.agent.pending import create_pending_action, confirm_and_execute
from app.services.agent.guardrails import check_guardrails
from app.services.fusion.stage import get_growth_stage

router = APIRouter(prefix="/agent", tags=["agent"])


def _safe_reply(text: str) -> str:
    ok, reason = check_guardrails(text)
    if not ok:
        return "I cannot give that answer. I can only share verified information and I cannot confirm disease or give pesticide doses. Please ask your operator or Kisan Call Centre (1800-180-1551)."
    return text


@router.post("/chat")
def agent_chat(payload: Dict[str, Any], user: AuthUser = Depends(get_current_user)):
    """Simple safe agent. Uses tool-like lookups and enforces confirmation for writes."""
    message = str(payload.get("message") or "").strip()
    fieldid = payload.get("fieldid")
    lang = payload.get("language") or user.get("language") or "en"
    if not message:
        raise HTTPException(status_code=400, detail={"error": {"code": "bad_request", "message": "message is required"}})

    lower = message.lower()

    # Intent: book scan (write -> pending action)
    if "book" in lower and ("scan" in lower or "drone" in lower):
        if not fieldid:
            return {"reply_text": _safe_reply("Which field should I book the scan for? Please tell me the field."), "ui_command": None, "pending_action": None}
        # propose pending action
        action = create_pending_action(fid=user.fid, tool="book_scan", args={"fieldid": fieldid, "date": payload.get("date")})
        reply = f"Please confirm: book a scan for field {fieldid}" + (f" on {payload.get('date')}" if payload.get('date') else "") + ". Reply YES to confirm, or NO to cancel."
        return {
            "reply_text": _safe_reply(reply),
            "pending_action": {"action_id": action.get("action_id"), "tool": "book_scan", "expires_at": action.get("expires_at")},
            "ui_command": {"type": "confirm_action", "action_id": action.get("action_id")},
        }

    # Intent: cancel request
    if "cancel" in lower and ("request" in lower or "booking" in lower):
        booking_id = payload.get("booking_id")
        if not booking_id:
            return {"reply_text": "Which request should I cancel? Please share the request number.", "pending_action": None}
        action = create_pending_action(fid=user.fid, tool="cancel_request", args={"booking_id": booking_id})
        return {
            "reply_text": _safe_reply(f"Please confirm: cancel request {booking_id}. Reply YES to confirm."),
            "pending_action": {"action_id": action.get("action_id"), "tool": "cancel_request", "expires_at": action.get("expires_at")},
            "ui_command": {"type": "confirm_action", "action_id": action.get("action_id")},
        }

    # Intent: report
    if "report" in lower:
        q = DB().table("reports").select("*").eq("fid", user.fid).in_("status", ["verified", "delivered"]).order("created_at", desc=True).limit(1).execute()
        rows = q.data or []
        if not rows:
            return {"reply_text": _safe_reply("I do not see a verified report yet. Your operator must verify it before I can show advice."), "pending_action": None}
        r = rows[0]
        return {
            "reply_text": _safe_reply(f"Your latest verified report (ID {r.get('report_id')}) is ready. It may show possible crop stress patterns. Open the report for details."),
            "ui_command": {"navigate": "report", "id": r.get("report_id")},
            "pending_action": None,
            "source": "reports",
        }

    # Intent: risk
    if "risk" in lower or "problem" in lower or "blight" in lower:
        if not fieldid:
            return {"reply_text": _safe_reply("Which field do you want to check? Please select a field."), "pending_action": None}
        scans = DB().table("scans").select("*").eq("fieldid", fieldid).order("created_at", desc=True).limit(1).execute()
        scan = (scans.data or [None])[0]
        if not scan:
            return {"reply_text": _safe_reply("I do not have a scan for this field yet. You can book a scan."), "pending_action": None}
        summary = scan.get("summary") or {}
        priorities = summary.get("zone_priorities") or []
        high = [z for z in priorities if z.get("band") == "escalate"]
        if high:
            return {"reply_text": _safe_reply(f"I see {len(high)} zone(s) that may need a closer look. This is not a confirmed disease. An operator must verify before advice."), "source": "scan_summary", "pending_action": None}
        return {"reply_text": _safe_reply("I do not see a high-risk pattern in the latest scan. This is not a guarantee. Keep checking your field."), "source": "scan_summary", "pending_action": None}

    # Default
    return {
        "reply_text": _safe_reply("I can help with your field report, risk, next check, or booking a scan. I only use your saved field data. I cannot confirm disease or give pesticide doses."),
        "pending_action": None,
        "ui_command": None,
    }


@router.post("/confirm/{action_id}")
def confirm_action(action_id: str, user: AuthUser = Depends(get_current_user)):
    result = confirm_and_execute(action_id, fid=user.fid)
    if not result.get("ok"):
        raise HTTPException(status_code=400, detail={"error": {"code": "action_failed", "message": result.get("error", "Could not confirm action")}})
    return result
