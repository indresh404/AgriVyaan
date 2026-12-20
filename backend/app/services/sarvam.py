"""Sarvam AI service wrapper (STT, TTS, translate, document OCR).

No audio or keys are logged. TTS falls back to text when a language is unsupported.
"""
from __future__ import annotations

import asyncio
import base64
import re
from typing import Any, Dict, Optional

import httpx

from app.config import get_settings

SARVAM_BASE = "https://api.sarvam.ai"
TIMEOUT = 30.0


def _headers_json() -> Dict[str, str]:
    settings = get_settings()
    if not settings.sarvam_api_key:
        raise RuntimeError("SARVAM_API_KEY is not configured")
    return {"api-subscription-key": settings.sarvam_api_key, "Content-Type": "application/json"}


def _headers_auth() -> Dict[str, str]:
    settings = get_settings()
    if not settings.sarvam_api_key:
        raise RuntimeError("SARVAM_API_KEY is not configured")
    return {"api-subscription-key": settings.sarvam_api_key}


async def _post_with_retry(path: str, *, headers: Dict[str, str], data: Any = None, files: Any = None, json_body: Any = None) -> httpx.Response:
    last_exc: Optional[Exception] = None
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.post(f"{SARVAM_BASE}{path}", headers=headers, data=data, files=files, json=json_body)
            if resp.status_code >= 500 and attempt < 2:
                await asyncio.sleep(0.5 * (2 ** attempt))
                continue
            resp.raise_for_status()
            return resp
        except Exception as e:
            last_exc = e
            if attempt < 2:
                await asyncio.sleep(0.5 * (2 ** attempt))
                continue
    detail = getattr(last_exc, 'response', None)
    status = getattr(detail, 'status_code', None)
    body = ''
    try:
        body = (detail.text[:200] if detail is not None and hasattr(detail, 'text') else '')
    except Exception:
        body = ''
    raise RuntimeError(f"Sarvam request failed: {type(last_exc).__name__} {status or ''} {body}".strip())


async def stt(audio_bytes: bytes, lang: str = "unknown", filename: str = "audio.wav") -> Dict[str, Any]:
    """Speech-to-text."""
    headers = _headers_auth()
    data = {"model": "saarika:v2", "language_code": lang}
    files = {"file": (filename, audio_bytes, "audio/wav")}
    resp = await _post_with_retry("/speech-to-text", headers=headers, data=data, files=files)
    out = resp.json()
    return {"transcript": out.get("transcript") or "", "language_code": out.get("language_code") or lang, "raw": out}


async def tts(text: str, lang: str = "en-IN", speaker: str = "ritu") -> Dict[str, Any]:
    """Text-to-speech. Returns audio bytes when available."""
    headers = _headers_json()
    # Normalize language code (accept 'en' or 'en-IN')
    lang_code = lang if "-" in lang else {
        "en": "en-IN", "hi": "hi-IN", "mr": "mr-IN", "gu": "gu-IN",
        "pa": "pa-IN", "ta": "ta-IN", "te": "te-IN", "kn": "kn-IN",
        "bn": "bn-IN", "ml": "ml-IN", "or": "od-IN",
    }.get(lang.lower(), "en-IN")
    body = {
        "inputs": [text[:500]],
        "target_language_code": lang_code,
        "speaker": speaker,
        "model": "bulbul:v3",
        "pace": 1.0,
        "speech_sample_rate": 22050,
        "enable_preprocessing": True,
    }
    resp = await _post_with_retry("/text-to-speech", headers=headers, json_body=body)
    out = resp.json()
    audios = out.get("audios") or []
    audio_b64 = audios[0] if audios else None
    audio_bytes = base64.b64decode(audio_b64) if audio_b64 else None
    return {"audio_bytes": audio_bytes, "language": lang_code, "content_type": "audio/wav", "raw": out}


async def translate(text: str, src: str, tgt: str) -> str:
    try:
        headers = _headers_json()
    except Exception:
        return text
    body = {"input": text, "source_language_code": src, "target_language_code": tgt, "model": "mayura:v1"}
    try:
        resp = await _post_with_retry("/translate", headers=headers, json_body=body)
        out = resp.json()
        return out.get("translated_text") or text
    except Exception:
        return text


async def ocr_soil_card(file_bytes: bytes, filename: str = "soil.jpg") -> Dict[str, Any]:
    """OCR a soil health card.

    Tries Sarvam document APIs. If unavailable, returns empty extracted values (never fabricates).
    Always returns a dict with raw_text + parsed soil fields when found.
    """
    settings = get_settings()
    if not settings.sarvam_api_key:
        return {"raw_text": None, "note": "SARVAM_API_KEY not configured; manual entry required", "source_confidence": "none"}

    # Try common Sarvam document endpoints (versions vary)
    attempts = [
        ("/document-intelligence", "file"),
        ("/doc-digitization", "file"),
        ("/vision/ocr", "file"),
    ]
    last_err = None
    for path, field_name in attempts:
        try:
            headers = _headers_auth()
            mime = "application/pdf" if filename.lower().endswith(".pdf") else "image/jpeg"
            files = {field_name: (filename, file_bytes, mime)}
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.post(f"{SARVAM_BASE}{path}", headers=headers, files=files)
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            out = resp.json()
            raw_text = _extract_text_from_ocr_response(out)
            parsed = _parse_soil_values(raw_text or "")
            parsed["raw_text"] = raw_text
            parsed["source_confidence"] = "ocr_unverified"
            parsed["ocr_engine"] = "sarvam"
            return parsed
        except Exception as e:
            last_err = e
            continue

    # Fallback: try Sarvam chat/vision style if available (best-effort)
    try:
        headers = _headers_json()
        b64 = base64.b64encode(file_bytes).decode("utf-8")
        mime = "application/pdf" if filename.lower().endswith(".pdf") else "image/jpeg"
        body = {
            "model": "sarvam-vision",
            "messages": [{
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract soil health card values. Return plain text with pH, Nitrogen, Phosphorus, Potassium, Organic Carbon if visible."},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                ]
            }]
        }
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            resp = await client.post(f"{SARVAM_BASE}/v1/chat/completions", headers=headers, json=body)
        if resp.status_code < 400:
            out = resp.json()
            raw_text = (((out.get("choices") or [{}])[0]).get("message") or {}).get("content") or ""
            parsed = _parse_soil_values(raw_text)
            parsed["raw_text"] = raw_text
            parsed["source_confidence"] = "ocr_unverified"
            parsed["ocr_engine"] = "sarvam-vision"
            return parsed
    except Exception as e:
        last_err = e

    return {"raw_text": None, "note": "OCR unavailable right now. Please enter values manually.", "source_confidence": "none"}


def _extract_text_from_ocr_response(out: Any) -> str:
    if isinstance(out, str):
        return out
    if not isinstance(out, dict):
        return ""
    # common shapes
    for key in ("text", "raw_text", "content", "output", "result"):
        v = out.get(key)
        if isinstance(v, str) and v.strip():
            return v
    # nested pages/lines
    pages = out.get("pages") or out.get("data") or []
    lines = []
    if isinstance(pages, list):
        for p in pages:
            if isinstance(p, str):
                lines.append(p)
            elif isinstance(p, dict):
                for k in ("text", "content", "line"):
                    if isinstance(p.get(k), str):
                        lines.append(p[k])
                for ln in (p.get("lines") or []):
                    if isinstance(ln, str):
                        lines.append(ln)
                    elif isinstance(ln, dict) and isinstance(ln.get("text"), str):
                        lines.append(ln["text"])
    return "\n".join(lines).strip()


def _parse_soil_values(text: str) -> Dict[str, Any]:
    """Best-effort extraction of common soil values from OCR text. Returns only values actually found."""
    result: Dict[str, Any] = {}
    if not text:
        return result
    patterns = {
        "ph": r"(?:pH|ph)\s*[:\-=]?\s*(\d+(?:\.\d+)?)",
        "nitrogen": r"(?:Nitrogen|Available\s*Nitrogen|\bN\b)\s*[:\-=]?\s*(\d+(?:\.\d+)?)",
        "phosphorus": r"(?:Phosphorus|Available\s*Phosphorus|\bP\b)\s*[:\-=]?\s*(\d+(?:\.\d+)?)",
        "potassium": r"(?:Potassium|Available\s*Potassium|\bK\b)\s*[:\-=]?\s*(\d+(?:\.\d+)?)",
        "organic_carbon": r"(?:Organic\s*Carbon|OC)\s*[:\-=]?\s*(\d+(?:\.\d+)?)",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            try:
                val = float(m.group(1))
                # basic sanity bounds
                if key == "ph" and not (0 <= val <= 14):
                    continue
                result[key] = val
            except ValueError:
                pass
    return result
