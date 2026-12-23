"""Sarvam AI service wrapper (STT, TTS, translate, document OCR).

No audio or keys are logged. TTS falls back to text when a language is unsupported.
"""
from __future__ import annotations

import asyncio
import base64
import io
import json
import logging
import re
from typing import Any, Dict, List, Optional

import httpx
from pypdf import PdfReader

from app.config import get_settings

log = logging.getLogger(__name__)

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
        "pace": 1.2,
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


_SHC_EXTRACTION_PROMPT = """You are extracting structured data from an Indian Soil Health Card (or soil test report) from an image, PDF, or OCR text.
Return ONLY valid JSON with these exact keys (use null if not present, [] for empty lists):
{
  "card_number": string or null,
  "sample_id": string or null,
  "farmer_name": string or null,
  "father_husband_name": string or null,
  "village": string or null,
  "tehsil": string or null,
  "district": string or null,
  "state": string or null,
  "total_land_holding": string or null,
  "sample_date": string or null (prefer DD/MM/YYYY),
  "soil_type": string or null,
  "soil_colour": string or null,
  "soil_texture": string or null,
  "location": string or null,
  "ph": number or null,
  "ec": number or null,
  "organic_carbon": number or null,
  "nitrogen": number or null,
  "phosphorus": number or null,
  "potassium": number or null,
  "sulphur": number or null,
  "magnesium": number or null,
  "zinc": number or null,
  "iron": number or null,
  "copper": number or null,
  "boron": number or null,
  "nutrient_statuses": {
    "ph": "low"|"medium"|"normal"|"high"|"sufficient"|"deficient"|null,
    "ec": string or null,
    "organic_carbon": string or null,
    "nitrogen": string or null,
    "phosphorus": string or null,
    "potassium": string or null,
    "sulphur": string or null,
    "magnesium": string or null,
    "zinc": string or null,
    "iron": string or null,
    "copper": string or null,
    "boron": string or null
  },
  "fertilizer_recommendations": [string],
  "nutrient_recommendations": [string],
  "crop_recommendations": [string],
  "raw_text": string or null
}
Rules:
- Never invent or guess values that are not visible in the document.
- If a value is written in Hindi/regional language, transliterate or keep the readable value cleanly.
- Numeric values must be numbers (not strings with units)."""


def _guess_mime(filename: str) -> str:
    lower = (filename or "").lower()
    if lower.endswith(".pdf"):
        return "application/pdf"
    if lower.endswith(".png"):
        return "image/png"
    if lower.endswith(".webp"):
        return "image/webp"
    return "image/jpeg"


def _extract_pdf_text_pypdf(file_bytes: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []
        for page in reader.pages:
            txt = page.extract_text() or ""
            if txt.strip():
                pages.append(txt.strip())
        return "\n".join(pages).strip()
    except Exception as exc:
        log.debug("pypdf extraction failed: %s", exc)
        return ""


async def _extract_with_gemini(
    file_bytes: bytes,
    filename: str,
    extracted_pdf_text: str = "",
) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    api_key = (settings.google_api_key or "").strip()
    if not api_key:
        return None

    mime = _guess_mime(filename)
    parts: List[Dict[str, Any]] = [{"text": _SHC_EXTRACTION_PROMPT}]
    if extracted_pdf_text and len(extracted_pdf_text) >= 40:
        parts.append({"text": f"Extracted PDF text:\n{extracted_pdf_text[:18000]}"})
    else:
        b64 = base64.b64encode(file_bytes).decode("utf-8")
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})

    configured_model = (settings.gemini_model or "gemini-flash-lite-latest").strip()
    models: List[str] = []
    for name in (configured_model, "gemini-2.5-flash-lite", "gemini-flash-lite-latest"):
        if name and name not in models:
            models.append(name)

    payload = {
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "maxOutputTokens": 1800,
        },
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=8.0)) as client:
            for model in models:
                url = (
                    "https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{model}:generateContent"
                )
                resp = await client.post(
                    url,
                    params={"key": api_key},
                    headers={"Content-Type": "application/json"},
                    json=payload,
                )
                if resp.status_code in (404, 429) or resp.status_code >= 500:
                    continue
                if resp.status_code >= 400:
                    break
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    continue
                content_parts = ((candidates[0].get("content") or {}).get("parts")) or []
                text_out = "".join(
                    p.get("text", "") for p in content_parts if isinstance(p, dict)
                ).strip()
                if not text_out:
                    continue
                text_out = re.sub(r"^```(?:json)?\s*|\s*```$", "", text_out, flags=re.IGNORECASE).strip()
                parsed = json.loads(text_out)
                if isinstance(parsed, dict):
                    return parsed
    except Exception as exc:
        log.warning("Gemini SHC extraction failed: %s", exc)
    return None


def _clean_num(val: Any, min_val: Optional[float] = None, max_val: Optional[float] = None) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        num = float(val) if isinstance(val, (int, float)) else float(str(val).replace(",", ".").strip())
    except Exception:
        return None
    if min_val is not None and num < min_val:
        return None
    if max_val is not None and num > max_val:
        return None
    return num


def _normalize_gemini_result(raw: Dict[str, Any], fallback_text: str = "") -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    str_keys = (
        "card_number",
        "sample_id",
        "farmer_name",
        "father_husband_name",
        "village",
        "tehsil",
        "district",
        "state",
        "total_land_holding",
        "sample_date",
        "soil_type",
        "soil_colour",
        "soil_texture",
        "location",
        "raw_text",
    )
    for k in str_keys:
        v = raw.get(k)
        if isinstance(v, str) and v.strip() and v.strip().lower() not in ("null", "none", "n/a"):
            out[k] = v.strip()

    num_bounds = {
        "ph": (0.0, 14.0),
        "ec": (0.0, 50.0),
        "organic_carbon": (0.0, 20.0),
        "nitrogen": (0.0, 5000.0),
        "phosphorus": (0.0, 2000.0),
        "potassium": (0.0, 5000.0),
        "sulphur": (0.0, 2000.0),
        "magnesium": (0.0, 5000.0),
        "zinc": (0.0, 500.0),
        "iron": (0.0, 1000.0),
        "copper": (0.0, 500.0),
        "boron": (0.0, 500.0),
    }
    for k, (lo, hi) in num_bounds.items():
        n = _clean_num(raw.get(k), lo, hi)
        if n is not None:
            out[k] = n

    if isinstance(raw.get("nutrient_statuses"), dict):
        out["nutrient_statuses"] = {
            str(k): str(v).strip().lower()
            for k, v in raw["nutrient_statuses"].items()
            if isinstance(v, str) and v.strip()
        }

    for list_key in ("fertilizer_recommendations", "nutrient_recommendations", "crop_recommendations"):
        v = raw.get(list_key)
        if isinstance(v, list):
            cleaned = [str(item).strip() for item in v if str(item).strip()]
            if cleaned:
                out[list_key] = cleaned

    if not out.get("raw_text") and fallback_text:
        out["raw_text"] = fallback_text
    return out


async def ocr_soil_card(file_bytes: bytes, filename: str = "soil.jpg") -> Dict[str, Any]:
    """OCR a soil health card (photo or PDF).

    Uses pypdf for selectable PDF text, Gemini multimodal for structured photo/PDF
    extraction when configured, and Sarvam Document/Vision OCR as fallback.
    Never fabricates values.
    """
    settings = get_settings()
    is_pdf = (filename or "").lower().endswith(".pdf")
    pdf_text = _extract_pdf_text_pypdf(file_bytes) if is_pdf else ""

    gemini_raw = await _extract_with_gemini(file_bytes, filename, extracted_pdf_text=pdf_text)
    if isinstance(gemini_raw, dict):
        normalized = _normalize_gemini_result(gemini_raw, fallback_text=pdf_text)
        text_for_regex = normalized.get("raw_text") or pdf_text
        if text_for_regex:
            regex_parsed = _parse_soil_values(text_for_regex)
            for k, v in regex_parsed.items():
                if k not in normalized or normalized[k] is None:
                    normalized[k] = v
        normalized["source_confidence"] = "ocr_unverified"
        normalized["ocr_engine"] = "gemini"
        return normalized

    if pdf_text:
        parsed = _parse_soil_values(pdf_text)
        parsed["raw_text"] = pdf_text
        parsed["source_confidence"] = "pdf_text_unverified"
        parsed["ocr_engine"] = "pypdf"
        return parsed

    if not settings.sarvam_api_key:
        return {"raw_text": None, "note": "OCR API key not configured; using device/manual extraction", "source_confidence": "none"}

    attempts = [
        ("/document-intelligence", "file"),
        ("/doc-digitization", "file"),
        ("/vision/ocr", "file"),
    ]
    for path, field_name in attempts:
        try:
            headers = _headers_auth()
            mime = _guess_mime(filename)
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
        except Exception:
            continue

    if not is_pdf:
        try:
            headers = _headers_json()
            b64 = base64.b64encode(file_bytes).decode("utf-8")
            mime = _guess_mime(filename)
            body = {
                "model": "sarvam-vision",
                "messages": [{
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Extract all Soil Health Card details including Farmer Name, Card Number, Sample ID, "
                                "Village, District, State, Soil Type, pH, EC, Organic Carbon, Nitrogen, Phosphorus, "
                                "Potassium, Sulphur, Magnesium, Zinc, Iron, Copper, Boron, and Fertilizer/Crop Recommendations."
                            ),
                        },
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }],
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
        except Exception:
            pass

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
    """Best-effort extraction of all soil health card values from OCR text."""
    result: Dict[str, Any] = {}
    if not text:
        return result

    unit_opt = r"(?:\([^)]*\)|dS/m|kg/ha|mg/kg|ppm|%)?"
    num_patterns = {
        "ph": (rf"(?:p\s*H)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 14.0),
        "ec": (rf"(?:Electrical\s+Conductivity|\bEC\b)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 50.0),
        "organic_carbon": (rf"(?:Organic\s+Carbon|\bOC\b)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 20.0),
        "nitrogen": (rf"(?:Available\s+Nitrogen|Nitrogen)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 5000.0),
        "phosphorus": (rf"(?:Available\s+Phosphorus|Phosphorus)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 2000.0),
        "potassium": (rf"(?:Available\s+Potassium|Potassium)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 5000.0),
        "sulphur": (rf"(?:Available\s+Sulphur|Sulphur|Sulfur)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 2000.0),
        "magnesium": (rf"(?:Magnesium)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 5000.0),
        "zinc": (rf"(?:Available\s+Zinc|Zinc)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 500.0),
        "iron": (rf"(?:Available\s+Iron|Iron)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 1000.0),
        "copper": (rf"(?:Available\s+Copper|Copper)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 500.0),
        "boron": (rf"(?:Available\s+Boron|Boron)\s*{unit_opt}\s*[:=\-]?\s*(?:<|>)?\s*(\d+(?:[.,]\d+)?)", 0.0, 500.0),
    }
    for key, (pat, lo, hi) in num_patterns.items():
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = _clean_num(m.group(1), lo, hi)
            if val is not None:
                result[key] = val

    text_patterns = {
        "card_number": r"(?:Soil\s+Health\s+Card\s*(?:No\.?|Number)|Card\s*(?:No\.?|Number)|SHC\s*(?:No\.?|ID))\s*[:=\-]?\s*([A-Z0-9\-/]{4,})",
        "sample_id": r"(?:Sample\s*(?:No\.?|Number|ID))\s*[:=\-]?\s*([A-Z0-9\-/]{3,})",
        "farmer_name": r"(?:Farmer(?:'s)?\s*Name|Name\s+of\s+Farmer)\s*[:=\-]?\s*([^\n\r,;]{2,60})",
        "father_husband_name": r"(?:Father(?:'s)?|Husband(?:'s)?|Father/Husband(?:'s)?)\s*Name\s*[:=\-]?\s*([^\n\r,;]{2,60})",
        "village": r"(?:Village)\s*[:=\-]?\s*([^\n\r,;]{2,50})",
        "tehsil": r"(?:Tehsil|Taluka|Mandal|Block)\s*[:=\-]?\s*([^\n\r,;]{2,50})",
        "district": r"(?:District)\s*[:=\-]?\s*([^\n\r,;]{2,50})",
        "state": r"(?:State)\s*[:=\-]?\s*([^\n\r,;]{2,50})",
        "total_land_holding": r"(?:Total\s+Land\s+Holding|Land\s+Holding|Area)\s*[:=\-]?\s*([^\n\r]{2,40})",
        "sample_date": r"(?:Sample\s+(?:Collection\s+)?Date|Date\s+of\s+Sample)\s*[:=\-]?\s*(\d{1,2}[/\-]\d{1,2}[/\-]\d{2,4})",
        "soil_type": r"(?:Soil\s+Type)\s*[:=\-]?\s*([^\n\r,;]{2,40})",
        "soil_colour": r"(?:Soil\s+Colo(?:u)?r)\s*[:=\-]?\s*([^\n\r,;]{2,40})",
        "soil_texture": r"(?:Soil\s+Texture)\s*[:=\-]?\s*([^\n\r,;]{2,40})",
    }
    for key, pat in text_patterns.items():
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            val = m.group(1).strip()
            if val:
                result[key] = val

    return result
