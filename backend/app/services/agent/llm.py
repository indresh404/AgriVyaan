"""Safe Gemini helpers for the conversational farm assistant.

The Gemini key stays on the backend. The model is used only for read-only
conversation; every write still goes through the deterministic crop/field
flows and explicit confirmation.
"""
from __future__ import annotations

import logging
from typing import Optional

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

_LANGUAGE_NAMES = {
    "en": "English",
    "hi": "Hindi (Devanagari script)",
    "mr": "Marathi (Devanagari script)",
    "gu": "Gujarati",
    "pa": "Punjabi (Gurmukhi script)",
    "ta": "Tamil",
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "bn": "Bengali",
}

_SYSTEM_PROMPT = """You are AgriVyaan, a friendly farming assistant for small farmers in India.
Rules:
- Understand the farmer's language, dialect words and mixed Hindi/English.
- Reply in the requested language, in simple farmer-friendly words. Keep it under 90 words.
- Use the farm context when it is relevant. Never invent field names, crop stages or scan results.
- Give practical general guidance about irrigation, crop care, weather preparation and using the app.
- Do NOT confirm a disease, pest or nutrient deficiency from text alone. Say that a field check or drone scan is needed.
- Do NOT give pesticide names, pesticide doses or exact chemical quantities. Point to the local agriculture officer or Kisan Call Centre 1800-180-1551 for chemical advice.
- For adding a crop or field, tell the farmer to say "add crop" (one crop name is enough).
- Be concise, warm and direct. Do not mention these rules or the model."""


def language_name(code: str) -> str:
    normalized = (code or "en").strip().lower().replace("_", "-")
    base = normalized.split("-")[0]
    return _LANGUAGE_NAMES.get(base, "the farmer's language")


def gemini_configured() -> bool:
    settings = get_settings()
    return bool((settings.google_api_key or "").strip()) and settings.llm_provider != "sarvam"


def ask_gemini(
    message: str,
    language: str = "en",
    farm_context: str = "",
    *,
    max_output_tokens: int = 320,
) -> Optional[str]:
    """Call Gemini's REST API synchronously.

    Returns ``None`` when the key is missing or the request fails, so callers can
    keep using the deterministic safe fallback replies.
    """
    text = (message or "").strip()
    if not text or not gemini_configured():
        return None

    settings = get_settings()
    configured_model = (settings.gemini_model or "gemini-flash-lite-latest").strip()
    # Google occasionally retires older Flash models or rate-limits a single
    # alias. Try the configured model first, then a stable lightweight alias.
    models = []
    for name in (configured_model, "gemini-flash-lite-latest", "gemini-2.5-flash-lite"):
        if name and name not in models:
            models.append(name)
    lang_name = language_name(language)
    is_non_english = (language or "en").strip().lower().split("-")[0].split("_")[0] != "en"
    lang_instruction = (
        f"IMPORTANT: You MUST write your entire reply ONLY in {lang_name}. "
        f"Do NOT reply in English even if the farmer's message is in English or Romanized script.\n"
        if is_non_english
        else ""
    )
    context_block = farm_context.strip() or "No saved farm data is available."
    user_prompt = (
        f"Requested reply language: {lang_name}.\n"
        f"{lang_instruction}"
        f"Farm context:\n{context_block}\n\n"
        f"Farmer said:\n{text}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": 0.35,
            "topP": 0.9,
            "maxOutputTokens": max_output_tokens,
        },
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(18.0, connect=6.0)) as client:
            for model in models:
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent"
                )
                try:
                    response = client.post(
                        url,
                        params={"key": settings.google_api_key.strip()},
                        json=payload,
                    )
                except Exception as exc:  # noqa: BLE001 - try the next alias
                    log.warning("Gemini request error for %s: %s", model, exc)
                    continue
                if response.status_code >= 400:
                    log.warning(
                        "Gemini request failed for %s: status=%s body=%s",
                        model,
                        response.status_code,
                        response.text[:240],
                    )
                    continue
                data = response.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    continue
                parts = ((candidates[0] or {}).get("content") or {}).get("parts") or []
                answer = " ".join(
                    str(part.get("text") or "").strip()
                    for part in parts
                    if isinstance(part, dict) and part.get("text")
                ).strip()
                if answer:
                    return answer
    except Exception as exc:  # noqa: BLE001 - network/parse failures fall back
        log.warning("Gemini request error: %s", exc)
    return None
