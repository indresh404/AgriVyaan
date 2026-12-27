import base64
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, ValidationError

from app.config import get_settings
from app.db import DB
from app.deps import AuthUser, get_current_user
from app.services.agent.pending import create_pending_action, confirm_and_execute
from app.services.agent.guardrails import check_guardrails
from app.services.agent.flow import AgentFlowError, execute_action, handle_message
from app.services.agent.llm import ask_gemini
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


# ---------------------------------------------------------------------------
# Conversational agent (Flutter Voice AI / assistant overlay)
# ---------------------------------------------------------------------------

class AgentMessageRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    context: Optional[Dict[str, Any]] = None
    language: str = Field(default="en", max_length=16)
    session_id: Optional[str] = None


class AgentExecuteRequest(BaseModel):
    action: str = Field(min_length=1, max_length=64)
    payload: Dict[str, Any]
    confirmed: bool = False
    session_id: Optional[str] = None


class AgentSpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language_code: str = Field(default="en-IN", max_length=16)
    speaker: str = Field(default="ritu", max_length=32)


class AgentTranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    source_lang: Optional[str] = Field(default=None, max_length=16)
    target_lang: Optional[str] = Field(default=None, max_length=16)
    source_language_code: Optional[str] = Field(default=None, max_length=16)
    target_language_code: Optional[str] = Field(default=None, max_length=16)


class AgentAskRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: str = Field(default="en", max_length=16)
    farm_context: Optional[str] = Field(default=None, max_length=4000)


@router.post("/ask")
def agent_ask(payload: AgentAskRequest):
    """Public read-only Gemini Q&A used by the local/demo voice assistant.

    It never reads or writes farm data and never performs an action. Only the
    narrow farm context sent by the app is shared with the model.
    """
    reply = ask_gemini(
        payload.message,
        language=payload.language,
        farm_context=payload.farm_context or "",
    )
    if not reply:
        return {
            "success": True,
            "data": {"reply": "", "source": "unavailable", "language": payload.language},
        }
    return {
        "success": True,
        "data": {
            "reply": _safe_reply(reply),
            "source": "gemini",
            "language": payload.language,
        },
    }


@router.post("/message")
def agent_message(payload: AgentMessageRequest, user: AuthUser = Depends(get_current_user)):
    """Conversational turn. Never writes to the database unless the user confirms."""
    try:
        data = handle_message(
            payload.message,
            user=user,
            context=payload.context,
            language=payload.language,
        )
    except AgentFlowError as exc:
        status = 400
        raise HTTPException(status_code=status, detail={"error": {"code": exc.code, "message": exc.message}})
    data["session_id"] = payload.session_id
    return {"success": True, "data": data}


@router.post("/execute")
def agent_execute(payload: AgentExecuteRequest, user: AuthUser = Depends(get_current_user)):
    """Execute an allowlisted action after explicit user confirmation."""
    if not payload.confirmed:
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "confirmation_required", "message": "Please confirm before saving."}},
        )
    try:
        result = execute_action(payload.action, payload.payload, user)
    except AgentFlowError as exc:
        status = 403 if exc.code == "forbidden" else 404 if exc.code == "not_found" else 400
        raise HTTPException(status_code=status, detail={"error": {"code": exc.code, "message": exc.message}})
    except ValidationError as exc:
        errors = []
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", []))
            errors.append({"field": loc, "message": str(err.get("msg", "Invalid value"))})
        raise HTTPException(
            status_code=422,
            detail={"error": {"code": "validation_error", "message": "Some fields are missing or invalid.", "details": errors}},
        )
    result["session_id"] = payload.session_id
    return {"success": True, "data": result, "message": result.get("message")}


@router.post("/transcribe")
async def agent_transcribe(
    file: UploadFile = File(...),
    language: str = Form(default="unknown"),
    user: AuthUser = Depends(get_current_user),
):
    """Speech-to-text via Sarvam. Returns explicit errors when unavailable."""
    settings = get_settings()
    if not settings.sarvam_configured:
        raise HTTPException(
            status_code=503,
            detail={"error": {"code": "voice_not_configured", "message": "SARVAM_API_KEY is not configured on the backend. Type your message instead."}},
        )
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail={"error": {"code": "empty_audio", "message": "Audio file is empty"}})
    lang = (language or "unknown").strip() or "unknown"
    try:
        from app.services.sarvam import stt
        out = await stt(audio, lang=lang, filename=file.filename or "audio.wav")
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": {"code": "stt_failed", "message": f"Speech-to-text failed: {exc}"}},
        )
    transcript = (out.get("transcript") or "").strip()
    data = {
        "transcript": transcript,
        "language_code": out.get("language_code") or lang,
    }
    if not transcript:
        return {"success": True, "data": data, "message": "No speech was recognised. Please try again or type your message."}
    return {"success": True, "data": data}


@router.post("/speak")
async def agent_speak(payload: AgentSpeakRequest, user: AuthUser = Depends(get_current_user)):
    """Text-to-speech via Sarvam. Returns base64 audio for the mobile app."""
    settings = get_settings()
    if not settings.sarvam_configured:
        raise HTTPException(
            status_code=503,
            detail={"error": {"code": "voice_not_configured", "message": "SARVAM_API_KEY is not configured on the backend. Showing text instead."}},
        )
    try:
        from app.services.sarvam import tts
        out = await tts(payload.text, lang=payload.language_code, speaker=payload.speaker)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": {"code": "tts_failed", "message": f"Text-to-speech failed: {exc}"}},
        )
    audio = out.get("audio_bytes")
    if not audio:
        raise HTTPException(status_code=502, detail={"error": {"code": "tts_empty", "message": "No audio was generated."}})
    return {
        "success": True,
        "data": {
            "audio_base64": base64.b64encode(audio).decode("ascii"),
            "content_type": out.get("content_type") or "audio/wav",
            "language": out.get("language") or payload.language_code,
        },
    }


@router.post("/translate")
async def agent_translate(payload: AgentTranslateRequest):
    """Translate text through the backend Sarvam proxy (keeps the API key off the phone).

    This is stateless and read-only, so it is public like `/agent/ask` and
    `/agent/tts`; demo/offline voice sessions have no bearer token.
    """
    src = (payload.source_lang or payload.source_language_code or "en-IN").strip() or "en-IN"
    tgt = (payload.target_lang or payload.target_language_code or "en-IN").strip() or "en-IN"
    if src == tgt:
        return {"success": True, "data": {"translated_text": payload.text, "translated": False}}
    settings = get_settings()
    if not settings.sarvam_configured:
        return {
            "success": True,
            "data": {"translated_text": payload.text, "translated": False},
            "message": "Translation is not configured; returning the original text.",
        }
    try:
        from app.services.sarvam import translate
        translated = await translate(payload.text, src=src, tgt=tgt)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail={"error": {"code": "translate_failed", "message": f"Translation failed: {exc}"}},
        )
    return {
        "success": True,
        "data": {
            "translated_text": translated or payload.text,
            "translated": bool(translated and translated != payload.text),
            "source_language_code": src,
            "target_language_code": tgt,
        },
    }
