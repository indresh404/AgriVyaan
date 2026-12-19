from fastapi import FastAPI, UploadFile, File, HTTPException
import httpx
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

app = FastAPI()

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY")


@app.post("/voice/understand")
async def understand_voice(audio: UploadFile = File(...)):
    if not SARVAM_API_KEY:
        raise HTTPException(500, "SARVAM_API_KEY is not configured")

    audio_bytes = await audio.read()

    if not audio_bytes:
        raise HTTPException(400, "Empty audio file")

    headers = {
        "api-subscription-key": SARVAM_API_KEY,
    }

    files = {
        "file": (
            audio.filename or "farmer.wav",
            audio_bytes,
            audio.content_type or "audio/wav",
        )
    }

    data = {
        "model": "saaras:v4",
        "mode": "transcribe",
    }

    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.sarvam.ai/speech-to-text",
            headers=headers,
            files=files,
            data=data,
        )

    if response.status_code != 200:
        raise HTTPException(
            response.status_code,
            response.text,
        )

    result = response.json()
    transcript = result.get("transcript", "")

    # Basic intent recognition
    text = transcript.lower()

    if any(word in text for word in ["drone book", "book drone", "ड्रोन बुक"]):
        intent = "BOOK_DRONE"
    elif any(word in text for word in ["report", "रिपोर्ट"]):
        intent = "VIEW_REPORT"
    elif any(word in text for word in ["field", "खेत"]):
        intent = "VIEW_FIELDS"
    elif any(word in text for word in ["app", "explain", "help", "ऐप", "बताओ"]):
        intent = "EXPLAIN_APP"
    else:
        intent = "UNKNOWN"

    return {
        "transcript": transcript,
        "language": result.get("language_code"),
        "intent": intent,
    }
