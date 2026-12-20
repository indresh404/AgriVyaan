from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.deps import AuthUser, get_current_user

router = APIRouter(prefix="/agent", tags=["voice"])


@router.post("/voice")
async def agent_voice(file: UploadFile = File(...), user: AuthUser = Depends(get_current_user)):
    """Voice endpoint: STT -> agent -> TTS (best-effort).

    Returns transcript, reply_text, and audio_url when available.
    """
    audio = await file.read()
    if not audio:
        raise HTTPException(status_code=400, detail={"error": {"code": "empty_audio", "message": "Audio file is empty"}})

    transcript = ""
    language = user.get("language") or "en"
    stt_error = None
    try:
        from app.services.sarvam import stt
        stt_out = await stt(audio, lang="unknown", filename=file.filename or "audio.wav")
        transcript = stt_out.get("transcript") or ""
        language = stt_out.get("language_code") or language
    except Exception:
        stt_error = "Speech-to-text unavailable"

    if not transcript:
        return {
            "transcript": "",
            "reply_text": "I could not hear that clearly. Please try again.",
            "audio_url": None,
            "ui_command": None,
            "pending_action": None,
            "status": "stt_unavailable" if stt_error else "empty_transcript",
        }

    # Reuse chat logic by calling the agent router function directly
    from app.routers.agent import agent_chat
    chat_out = agent_chat({"message": transcript, "language": language}, user=user)
    reply_text = chat_out.get("reply_text") or ""

    audio_url = None
    # TTS best-effort
    try:
        from app.services.sarvam import tts
        tts_out = await tts(reply_text, lang=language)
        # In production: upload tts_out['audio_bytes'] to storage and return signed URL.
        # Here we return unavailable if we can't store.
        if tts_out.get("audio_bytes"):
            audio_url = None  # storage upload not wired in this minimal build
    except Exception:
        pass

    return {
        "transcript": transcript,
        "reply_text": reply_text,
        "audio_url": audio_url,
        "ui_command": chat_out.get("ui_command"),
        "pending_action": chat_out.get("pending_action"),
        "language": language,
        "note": "TTS audio storage upload is a deployment step (store in report-audio bucket and return signed URL).",
    }
