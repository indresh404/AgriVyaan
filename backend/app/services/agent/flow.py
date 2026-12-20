"""Rule-based conversational agent flow.

The agent is stateless on the server: the client sends back the `context`
returned by the previous turn (intent, slots, awaiting). This keeps multi-turn
conversations reliable across restarts and multiple devices.

Writes never happen from `/message` unless the user explicitly confirms with
yes/save (or the client calls `/execute` with confirmed=true).
"""
from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field
from app.schemas.crop import CropCreate, CropUpdate
from app.schemas.fields import FieldCreate
from app.services.agent.guardrails import check_guardrails

ALLOWED_ACTIONS = {"create_field", "create_crop", "update_crop"}

CANCEL_WORDS = {
    "cancel", "stop", "abort", "exit", "quit", "never mind", "nevermind",
    "forget it", "cancel it", "stop it",
}
YES_WORDS = {
    "yes", "yeah", "yep", "confirm", "save", "ok", "okay", "sure", "correct",
    "haan", "han", "ha", "ji", "ji haan", "theek hai", "thik hai", "save it",
    "confirm it", "do it", "proceed",
}
NO_WORDS = {"no", "nope", "don't", "dont", "nahi", "nahin", "cancel", "not now"}

SKIP_WORDS = {
    "skip", "no", "none", "nothing", "not sure", "dont know", "don't know",
    "unknown", "na", "n/a", "no idea", "later", "not now",
}

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

CROP_FLOW = [
    ("field_id", True),
    ("crop_name", True),
    ("variety", False),
    ("sowing_date", False),
    ("expected_harvest_date", False),
]

FIELD_FLOW = [
    ("name", True),
    ("area_ha", False),
    ("crop_type", False),
]

UPDATE_CROP_FLOW = [
    ("crop_id", True),
    ("growth_stage", True),
]


class AgentFlowError(Exception):
    def __init__(self, message: str, code: str = "agent_error"):
        super().__init__(message)
        self.message = message
        self.code = code


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _safe_reply(text: str) -> str:
    ok, _reason = check_guardrails(text)
    if not ok:
        return (
            "I cannot give that answer. I can only share verified information and "
            "I cannot confirm disease or give pesticide doses. Please ask your "
            "operator or Kisan Call Centre (1800-180-1551)."
        )
    return text


def _normalize(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip())


def _lower(text: Any) -> str:
    return _normalize(text).lower().strip(" .!?,;:\"'").strip()


def _match_word_set(text: str, words: set) -> bool:
    norm = _lower(text)
    return norm in words


def parse_date(text: Any, today: Optional[date] = None) -> Optional[str]:
    """Parse common natural-language dates into YYYY-MM-DD. Returns None if not a date."""
    today = today or date.today()
    s = _lower(text)
    if not s:
        return None
    if s in {"today", "aaj"}:
        return today.isoformat()
    if s in {"tomorrow", "kal"}:
        return (today + timedelta(days=1)).isoformat()
    if s in {"yesterday"}:
        return (today - timedelta(days=1)).isoformat()
    if s in {"day after tomorrow", "parso"}:
        return (today + timedelta(days=2)).isoformat()

    def _valid(y: int, m: int, d: int) -> Optional[str]:
        try:
            if not (1990 <= y <= 2100):
                return None
            return date(y, m, d).isoformat()
        except ValueError:
            return None

    # YYYY-MM-DD or YYYY/MM/DD
    m = re.search(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b", s)
    if m:
        return _valid(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    # DD-MM-YYYY or DD/MM/YYYY
    m = re.search(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b", s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # prefer day-first (common in India); fall back to month-first
        return _valid(y, mo, d) or _valid(y, d, mo)

    # 12 Jan 2026 / 12 January / 12th Jan
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]+)\.?(?:\s+(\d{4}))?\b", s)
    if m and m.group(2) in MONTHS:
        y = int(m.group(3)) if m.group(3) else today.year
        return _valid(y, MONTHS[m.group(2)], int(m.group(1)))

    # Jan 12 2026 / January 12
    m = re.search(r"\b([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s+(\d{4}))?\b", s)
    if m and m.group(1) in MONTHS:
        y = int(m.group(3)) if m.group(3) else today.year
        return _valid(y, MONTHS[m.group(1)], int(m.group(2)))

    return None


def _contains_date_words(text: str) -> bool:
    s = _lower(text)
    return bool(
        re.search(r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}", s)
        or re.search(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{4}", s)
        or any(month in s for month in MONTHS)
        or s in {"today", "tomorrow", "yesterday", "aaj", "kal", "parso"}
    )


def _format_date_human(iso: Optional[str]) -> str:
    if not iso:
        return "not set"
    try:
        return date.fromisoformat(str(iso)[:10]).strftime("%d %b %Y")
    except Exception:
        return str(iso)


def _get_user_fields(user: AuthUser) -> List[dict]:
    q = DB().table("fields").select("*")
    if user.role != "admin":
        q = q.eq("fid", user.fid)
    res = q.order("fieldid", desc=False).execute()
    return list(res.data or [])


def _get_user_crops(user: AuthUser) -> List[dict]:
    q = DB().table("crops").select("*")
    if user.role != "admin":
        q = q.eq("fid", user.fid)
    res = q.order("created_at", desc=True).execute()
    return list(res.data or [])


def _field_label(f: dict) -> str:
    name = f.get("name") or "Unnamed field"
    fid = f.get("fieldid")
    area = f.get("area_ha")
    suffix = f" ({area} ha)" if area not in (None, "") else ""
    return f"{name} (ID {fid}){suffix}"


def _list_fields_text(fields: List[dict]) -> str:
    if not fields:
        return ""
    parts = [f"{i + 1}. {f.get('name') or 'Unnamed'} (ID {f.get('fieldid')})" for i, f in enumerate(fields)]
    return " You have: " + ", ".join(parts) + "."


def _ordinal_index(text: str) -> Optional[int]:
    s = _lower(text)
    word_map = {
        "first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2,
        "fourth": 3, "4th": 3, "fifth": 4, "5th": 4, "last": -1,
    }
    for w, idx in word_map.items():
        if re.search(rf"\b{re.escape(w)}\b", s):
            return idx
    return None


def resolve_field(text: str, fields: List[dict]) -> Optional[dict]:
    if not fields:
        return None
    s = _lower(text)
    if not s:
        return None
    # explicit ID: "field 3", "#3", "id 3"
    m = re.search(r"\b(?:field|fieldid|field id|id|#|number)\s*#?\s*(\d+)\b", s)
    if m:
        wanted = int(m.group(1))
        for f in fields:
            if str(f.get("fieldid")) == str(wanted):
                return f
    # bare number
    if re.fullmatch(r"\d+", s):
        wanted = int(s)
        for f in fields:
            if str(f.get("fieldid")) == str(wanted):
                return f
        idx = wanted - 1
        if 0 <= idx < len(fields):
            return fields[idx]
        return None
    idx = _ordinal_index(s)
    if idx is not None and idx < len(fields):
        return fields[idx]
    # exact name match
    for f in fields:
        name = _lower(f.get("name"))
        if name and (s == name or name == s):
            return f
    # name contained in text (longest first)
    by_len = sorted(fields, key=lambda f: len(str(f.get("name") or "")), reverse=True)
    for f in by_len:
        name = _lower(f.get("name"))
        if name and len(name) >= 2 and re.search(rf"\b{re.escape(name)}\b", s):
            return f
    # text contained in name (e.g. "north" -> "North plot")
    for f in fields:
        name = _lower(f.get("name"))
        if name and len(s) >= 3 and s in name:
            return f
    # single field shortcuts
    if len(fields) == 1 and s in {
        "my field", "the field", "it", "this field", "my land", "my farm", "same field", "that field",
    }:
        return fields[0]
    return None


def resolve_crop(text: str, crops: List[dict]) -> Optional[dict]:
    if not crops:
        return None
    s = _lower(text)
    if not s:
        return None
    m = re.search(r"\b(?:crop|#|number|id)\s*#?\s*(\d+)\b", s)
    if m:
        idx = int(m.group(1)) - 1
        if 0 <= idx < len(crops):
            return crops[idx]
    if re.fullmatch(r"\d+", s):
        idx = int(s) - 1
        if 0 <= idx < len(crops):
            return crops[idx]
    idx = _ordinal_index(s)
    if idx is not None and idx < len(crops):
        return crops[idx]
    for c in crops:
        name = _lower(c.get("crop_name"))
        if name and (s == name or re.search(rf"\b{re.escape(name)}\b", s)):
            return c
    for c in crops:
        name = _lower(c.get("crop_name"))
        if name and len(s) >= 3 and s in name:
            return c
    return None


def _is_navigation_command(msg: str) -> bool:
    s = _lower(msg)
    patterns = [
        r"\bgo to\b", r"\bopen\b", r"\bshow me\b", r"\bshow my\b", r"\bnavigate to\b",
        r"\btake me to\b", r"\bswitch to\b", r"\bview my\b", r"\blist my\b",
    ]
    return any(re.search(p, s) for p in patterns)


# ---------------------------------------------------------------------------
# intent detection
# ---------------------------------------------------------------------------

def detect_intent(message: str) -> str:
    s = _lower(message)
    if not s:
        return "UNKNOWN"

    # create crop
    if any(p in s for p in (
        "add crop", "add a crop", "create crop", "create a crop", "new crop",
        "record crop", "register crop", "add new crop",
    )) or re.search(r"\b(i\s+)?(sowed|sown|planted)\b", s):
        return "CREATE_CROP"
    # create field
    if any(p in s for p in (
        "add field", "add a field", "create field", "create a field", "new field",
        "register field", "add new field", "add my field",
    )):
        return "CREATE_FIELD"
    # update crop
    if any(p in s for p in ("update crop", "edit crop", "change crop", "growth stage", "mark as harvested", "mark harvested")):
        return "UPDATE_CROP"

    # explicit screen navigation ("go to suggestions", "open profile", ...)
    strong_nav = {"home": ("home", "dashboard"), "fields": ("field", "fields"), "voice": ("voice", "assistant", "agent"),
                  "suggestions": ("suggestion", "suggestions"), "profile": ("profile", "account", "settings")}
    if re.search(r"\b(go to|open|navigate to|take me to|switch to)\b", s):
        for route, words in strong_nav.items():
            if any(re.search(rf"\b{re.escape(w)}\b", s) for w in words):
                return "NAVIGATE_TO_SCREEN"

    # soil upload
    if ("soil" in s and any(w in s for w in ("upload", "report", "health card", "card", "test"))) or "soil health" in s:
        return "UPLOAD_SOIL_REPORT"

    # suggestions
    if "suggestion" in s or "recommendation" in s or "advice list" in s:
        return "VIEW_SUGGESTIONS"
    # crops
    if ("crop" in s and any(w in s for w in ("my", "show", "list", "view", "open", "see", "what"))) and "add" not in s:
        return "VIEW_CROPS"
    # fields
    if ("field" in s and any(w in s for w in ("my", "show", "list", "view", "open", "see", "how many"))) and "add" not in s and "create" not in s:
        return "VIEW_FIELDS"
    # weather
    if any(w in s for w in ("weather", "forecast", "rain", "raining", "temperature", "humidity")):
        return "VIEW_WEATHER"
    # navigation
    nav_map = {
        "home": ("home", "dashboard"),
        "fields": ("field", "fields", "my fields"),
        "voice": ("voice", "assistant", "agent", "talk"),
        "suggestions": ("suggestion", "suggestions"),
        "profile": ("profile", "account", "settings"),
    }
    if _is_navigation_command(s):
        for route, words in nav_map.items():
            if any(re.search(rf"\b{re.escape(w)}\b", s) for w in words):
                return "NAVIGATE_TO_SCREEN"

    # greetings / help
    if s in {"hi", "hello", "hey", "namaste", "namaskar", "help", "what can you do", "what can you do?", "who are you"} \
            or any(p in s for p in ("what can you do", "how can you help", "help me", "thank you", "thanks")):
        return "GENERAL_AGRICULTURE_HELP"

    # questions
    if s.endswith("?") or re.match(r"^(what|how|why|when|which|who|where|is|are|can|should|do|does|did)\b", s) \
            or any(p in s for p in ("how to", "how do i", "how can i", "tips for", "best time to", "care for")):
        return "ASK_QUESTION"

    return "UNKNOWN"


# ---------------------------------------------------------------------------
# state helpers
# ---------------------------------------------------------------------------

def _fresh_context(intent: Optional[str] = None, slots: Optional[dict] = None) -> dict:
    return {
        "intent": intent,
        "slots": dict(slots or {}),
        "awaiting": None,
    }


def _slot_order(intent: str) -> List[Tuple[str, bool]]:
    if intent == "CREATE_CROP":
        return CROP_FLOW
    if intent == "CREATE_FIELD":
        return FIELD_FLOW
    if intent == "UPDATE_CROP":
        return UPDATE_CROP_FLOW
    return []


def _prefill_command(intent: str, slots: dict) -> Optional[dict]:
    if intent == "CREATE_CROP":
        values = {k: slots.get(k) for k in ("field_id", "crop_name", "variety", "sowing_date", "expected_harvest_date") if k in slots}
        return {"type": "prefill_form", "form": "crop", "values": values}
    if intent == "CREATE_FIELD":
        values = {k: slots.get(k) for k in ("name", "area_ha", "crop_type") if k in slots}
        return {"type": "prefill_form", "form": "field", "values": values}
    return None


def _response(
    *,
    reply: str,
    intent: str,
    context: Dict[str, Any],
    missing_fields: Optional[List[str]] = None,
    question: Optional[str] = None,
    ui_commands: Optional[List[dict]] = None,
    requires_confirmation: bool = False,
    confirmation: Optional[dict] = None,
    extra: Optional[dict] = None,
) -> dict:
    commands = [c for c in (ui_commands or []) if c]
    out: Dict[str, Any] = {
        "reply": _safe_reply(reply),
        "reply_text": _safe_reply(reply),
        "intent": intent,
        "context": context,
        "slots": context.get("slots") or {},
        "missing_fields": missing_fields or [],
        "question": question,
        "ui_command": commands[0] if commands else None,
        "ui_commands": commands,
        "requires_confirmation": requires_confirmation,
        "confirmation": confirmation,
        "pending_action": None,
    }
    if extra:
        out.update(extra)
    return out


def _ask_slot(intent: str, slot: str, slots: dict, fields: List[dict], crops: List[dict], context: dict) -> dict:
    """Build the one-question-at-a-time prompt for the given slot."""
    question = ""
    commands: List[dict] = []
    prefill = _prefill_command(intent, slots)
    if prefill:
        commands.append(prefill)

    if slot == "field_id":
        if not fields:
            ctx = _fresh_context()
            commands.append({"type": "navigate", "route": "fields"})
            return _response(
                reply="You do not have any fields saved yet. Please add a field first from the My Fields tab, then ask me again.",
                intent=intent, context=ctx, ui_commands=commands,
            )
        question = f"Which field is this for?{_list_fields_text(fields)} Reply with the field name or number."
    elif slot == "crop_name":
        question = "What crop are you growing? For example: wheat, rice, maize, potato or tomato."
    elif slot == "variety":
        crop = slots.get("crop_name") or "crop"
        question = f"Which variety of {crop} is it? Say 'skip' if you are not sure."
    elif slot == "sowing_date":
        question = "When was it sown? Give a date like 2026-01-15, or say 'skip'."
    elif slot == "expected_harvest_date":
        question = "When do you expect to harvest? Give a date like 2026-05-10, or say 'skip'."
    elif slot == "name":
        question = "What would you like to name the new field?"
    elif slot == "area_ha":
        question = "What is the area of the field in hectares? Say 'skip' if you are not sure."
    elif slot == "crop_type":
        question = "Which crop is or will be grown in this field? Say 'skip' if none yet."
    elif slot == "crop_id":
        if not crops:
            ctx = _fresh_context()
            commands.append({"type": "navigate", "route": "fields"})
            return _response(
                reply="You do not have any crops saved yet. Add a crop first and I can update it for you.",
                intent=intent, context=ctx, ui_commands=commands,
            )
        lines = []
        for i, c in enumerate(crops):
            lines.append(f"{i + 1}. {c.get('crop_name')} in field {c.get('field_id')} (stage: {c.get('growth_stage') or 'unknown'})")
        question = "Which crop do you want to update? " + "; ".join(lines)
    elif slot == "growth_stage":
        question = "What is the new growth stage? For example: Germination, Vegetative, Flowering, Fruiting, Maturity or Harvested."
    else:
        question = "Could you tell me a bit more?"

    context = {**context, "intent": intent, "awaiting": slot, "slots": slots}
    missing = [s for s, _req in _slot_order(intent) if s not in slots]
    return _response(
        reply=question, intent=intent, context=context, question=question,
        missing_fields=missing, ui_commands=commands,
    )


def _build_confirmation(intent: str, slots: dict, fields: List[dict], context: dict) -> dict:
    commands: List[dict] = []
    prefill = _prefill_command(intent, slots)
    if prefill:
        commands.append(prefill)

    if intent == "CREATE_CROP":
        field = next((f for f in fields if str(f.get("fieldid")) == str(slots.get("field_id"))), None)
        fname = field.get("name") if field else f"field {slots.get('field_id')}"
        payload = {
            "field_id": int(slots["field_id"]),
            "crop_name": slots["crop_name"],
            "variety": slots.get("variety"),
            "sowing_date": slots.get("sowing_date"),
            "expected_harvest_date": slots.get("expected_harvest_date"),
            "growth_stage": "Germination",
            "status": "active",
        }
        summary = (
            f"Please confirm: add crop '{payload['crop_name']}'"
            + (f" ({payload['variety']})" if payload.get("variety") else "")
            + f" to {fname}"
            + f", sown {_format_date_human(payload.get('sowing_date'))}"
            + f", expected harvest {_format_date_human(payload.get('expected_harvest_date'))}. "
            + "Say yes to save or no to cancel."
        )
        action = "create_crop"
    elif intent == "CREATE_FIELD":
        payload = {
            "name": slots["name"],
            "area_ha": slots.get("area_ha"),
            "crop_type": slots.get("crop_type"),
        }
        summary = (
            f"Please confirm: add field '{payload['name']}'"
            + (f", area {payload['area_ha']} ha" if payload.get("area_ha") is not None else "")
            + (f", crop {payload['crop_type']}" if payload.get("crop_type") else "")
            + ". Say yes to save or no to cancel."
        )
        action = "create_field"
    elif intent == "UPDATE_CROP":
        payload = {
            "crop_id": slots["crop_id"],
            "growth_stage": slots["growth_stage"],
        }
        summary = f"Please confirm: update crop growth stage to '{payload['growth_stage']}'. Say yes to save or no to cancel."
        action = "update_crop"
    else:
        raise AgentFlowError("Unsupported action", "unsupported_action")

    cmd = {"type": "confirm_action", "action": action, "payload": payload, "summary": summary}
    commands.insert(0, cmd)
    ctx = {**context, "intent": intent, "awaiting": "confirm", "slots": slots}
    return _response(
        reply=summary,
        intent=intent,
        context=ctx,
        question=summary,
        ui_commands=commands,
        requires_confirmation=True,
        confirmation={"action": action, "payload": payload, "summary": summary},
    )


def _advance(intent: str, slots: dict, context: dict, fields: List[dict], crops: List[dict]) -> dict:
    order = _slot_order(intent)
    for slot, _required in order:
        if slot not in slots:
            return _ask_slot(intent, slot, slots, fields, crops, context)
    return _build_confirmation(intent, slots, fields, context)


def _apply_answer(slot: str, message: str, slots: dict, fields: List[dict], crops: List[dict]) -> Tuple[bool, Optional[str]]:
    """Apply the user's answer to a slot. Returns (accepted, error_question)."""
    text = _normalize(message)
    s = _lower(message)

    if slot == "field_id":
        f = resolve_field(text, fields)
        if not f:
            return False, f"I could not find that field.{_list_fields_text(fields)} Please reply with the field name or number."
        slots["field_id"] = f.get("fieldid")
        return True, None

    if slot == "crop_name":
        cleaned = re.sub(
            r"^(?:it is|it's|its|the crop is|crop is|grow|growing|i grow|i am growing|i'm growing|we grow)\s+",
            "", s, flags=re.IGNORECASE,
        ).strip(" .!?,")
        if not cleaned or cleaned in SKIP_WORDS or len(cleaned) > 100:
            return False, "Please tell me the crop name, for example wheat, rice or potato."
        slots["crop_name"] = _normalize(cleaned)[:100]
        return True, None

    if slot == "variety":
        if s in SKIP_WORDS or s in {"", "no idea"}:
            slots["variety"] = None
        else:
            slots["variety"] = text[:100]
        return True, None

    if slot == "sowing_date":
        if s in SKIP_WORDS:
            slots["sowing_date"] = None
            return True, None
        parsed = parse_date(text)
        if parsed:
            slots["sowing_date"] = parsed
            return True, None
        if not _contains_date_words(text):
            slots["sowing_date"] = None  # treat an unrecognised non-date phrase as skip
            return True, None
        return False, "I could not read that date. Please use YYYY-MM-DD (for example 2026-01-15) or say 'skip'."

    if slot == "expected_harvest_date":
        if s in SKIP_WORDS:
            slots["expected_harvest_date"] = None
            return True, None
        parsed = parse_date(text)
        if parsed:
            sow = slots.get("sowing_date")
            if sow and parsed < str(sow):
                return False, "The harvest date cannot be before the sowing date. Please give another date or say 'skip'."
            slots["expected_harvest_date"] = parsed
            return True, None
        if not _contains_date_words(text):
            slots["expected_harvest_date"] = None
            return True, None
        return False, "I could not read that date. Please use YYYY-MM-DD (for example 2026-05-10) or say 'skip'."

    if slot == "name":
        cleaned = re.sub(r"^(?:call it|name it|it is|it's|the name is|name)\s+", "", text, flags=re.IGNORECASE).strip(" .!?,")
        if not cleaned or len(cleaned) > 120:
            return False, "Please give the field a short name (up to 120 characters)."
        slots["name"] = cleaned
        return True, None

    if slot == "area_ha":
        if s in SKIP_WORDS:
            slots["area_ha"] = None
            return True, None
        m = re.search(r"(\d+(?:\.\d+)?)", s)
        if not m:
            return False, "Please give the area as a number in hectares (for example 1.5), or say 'skip'."
        val = float(m.group(1))
        if val < 0 or val > 100000:
            return False, "That area looks unusual. Please give a value in hectares or say 'skip'."
        slots["area_ha"] = val
        return True, None

    if slot == "crop_type":
        if s in SKIP_WORDS:
            slots["crop_type"] = None
        else:
            slots["crop_type"] = text[:100]
        return True, None

    if slot == "crop_id":
        c = resolve_crop(text, crops)
        if not c:
            return False, "I could not find that crop. Please reply with the crop name or number from the list."
        slots["crop_id"] = c.get("id")
        slots["_crop_name"] = c.get("crop_name")
        return True, None

    if slot == "growth_stage":
        cleaned = re.sub(r"^(?:it is|it's|stage is|new stage is|change to|set to|mark as)\s+", "", text, flags=re.IGNORECASE).strip(" .!?,")
        if not cleaned or len(cleaned) > 60:
            return False, "Please tell me the new growth stage (for example Vegetative, Flowering, Maturity)."
        allowed = {"germination", "vegetative", "flowering", "fruiting", "maturity", "harvested", "harvest"}
        if cleaned.lower() not in allowed:
            # Accept but normalise title-case; don't fabricate
            cleaned = cleaned.title()
        elif cleaned.lower() == "harvest":
            cleaned = "Harvested"
        slots["growth_stage"] = cleaned
        return True, None

    return False, "I did not understand that. Could you try again?"


# ---------------------------------------------------------------------------
# action execution
# ---------------------------------------------------------------------------

def execute_action(action: str, payload: Dict[str, Any], user: AuthUser) -> dict:
    """Execute an allowlisted, already-confirmed write action."""
    if action not in ALLOWED_ACTIONS:
        raise AgentFlowError(f"Action '{action}' is not allowed.", "action_not_allowed")
    if not isinstance(payload, dict):
        raise AgentFlowError("payload must be an object", "invalid_payload")

    if action == "create_field":
        data = FieldCreate(**payload)
        if user.role not in ("farmer", "admin"):
            raise AgentFlowError("Only farmers can add fields.", "forbidden")
        row = {
            "fid": user.fid,
            "name": data.name.strip(),
            "lat": data.lat,
            "long": data.long,
            "area_ha": data.area_ha,
            "crop_type": data.crop_type or "other",
            "variety": data.variety,
            "planting_date": data.planting_date,
            "boundary_geojson": data.boundary_geojson,
            "h3_index": None,
        }
        res = DB().table("fields").insert(row).execute()
        if not res.data:
            raise AgentFlowError("Failed to save the field.", "db_error")
        created = res.data[0]
        return {
            "action": action,
            "data": created,
            "message": f"Field '{created.get('name')}' saved (ID {created.get('fieldid')}).",
            "ui_command": {"type": "navigate", "route": "fields", "params": {"field_id": created.get("fieldid")}},
        }

    if action == "create_crop":
        data = CropCreate(**payload)
        field = assert_farmer_owns_field(user, data.field_id)
        row = {
            "field_id": data.field_id,
            "fid": field.get("fid") or user.fid,
            "crop_name": data.crop_name.strip(),
            "variety": data.variety,
            "sowing_date": data.sowing_date,
            "expected_harvest_date": data.expected_harvest_date,
            "growth_stage": data.growth_stage or "Germination",
            "status": data.status,
            "notes": data.notes,
            "updated_at": datetime.now().astimezone().isoformat(),
        }
        res = DB().table("crops").insert(row).execute()
        if not res.data:
            raise AgentFlowError("Failed to save the crop.", "db_error")
        created = res.data[0]
        try:
            DB().table("fields").update({
                "crop_type": data.crop_name.strip(),
                "variety": data.variety,
                "planting_date": data.sowing_date,
            }).eq("fieldid", data.field_id).execute()
        except Exception:
            pass
        created["field_name"] = field.get("name")
        return {
            "action": action,
            "data": created,
            "message": f"Crop '{created.get('crop_name')}' saved to {field.get('name') or 'your field'}.",
            "ui_command": {"type": "navigate", "route": "fields", "params": {"field_id": data.field_id}},
        }

    if action == "update_crop":
        if not payload.get("crop_id"):
            raise AgentFlowError("crop_id is required", "invalid_payload")
        crop_id = str(payload["crop_id"])
        try:
            uuid.UUID(crop_id)
        except Exception:
            raise AgentFlowError("Invalid crop id.", "invalid_payload")
        res = DB().table("crops").select("*").eq("id", crop_id).limit(1).execute()
        rows = res.data or []
        if not rows:
            raise AgentFlowError("Crop not found.", "not_found")
        crop = rows[0]
        if user.role != "admin" and str(crop.get("fid")) != user.fid:
            raise AgentFlowError("You can only update your own crops.", "forbidden")
        update_payload = {k: v for k, v in payload.items() if k != "crop_id"}
        data = CropUpdate(**update_payload)
        updates = {k: v for k, v in data.model_dump().items() if v is not None}
        if not updates:
            raise AgentFlowError("Nothing to update.", "invalid_payload")
        updates["updated_at"] = datetime.now().astimezone().isoformat()
        out = DB().table("crops").update(updates).eq("id", crop_id).execute()
        updated = (out.data or [{**crop, **updates}])[0]
        updated["field_name"] = None
        return {
            "action": action,
            "data": updated,
            "message": f"Crop '{crop.get('crop_name')}' updated.",
            "ui_command": {"type": "navigate", "route": "fields", "params": {"field_id": crop.get("field_id")}},
        }

    raise AgentFlowError("Unsupported action", "unsupported_action")


# ---------------------------------------------------------------------------
# main message handler
# ---------------------------------------------------------------------------

def handle_message(message: str, user: AuthUser, context: Optional[dict] = None, language: str = "en") -> dict:
    msg = _normalize(message)
    if not msg:
        raise AgentFlowError("message is required", "bad_request")

    ctx_in = context if isinstance(context, dict) else {}
    ctx: Dict[str, Any] = {
        "intent": ctx_in.get("intent") if isinstance(ctx_in.get("intent"), str) else None,
        "slots": dict(ctx_in.get("slots") or {}) if isinstance(ctx_in.get("slots"), dict) else {},
        "awaiting": ctx_in.get("awaiting") if isinstance(ctx_in.get("awaiting"), str) else None,
    }
    s = _lower(msg)
    extra = {"language": language or "en"}

    # --- cancel anywhere ---
    if s in CANCEL_WORDS:
        was_active = bool(ctx.get("intent"))
        return _response(
            reply="Cancelled. Nothing was saved." if was_active else "Okay. What would you like to do?",
            intent=ctx.get("intent") or "UNKNOWN",
            context=_fresh_context(),
            extra=extra,
        )

    # --- active guided flow ---
    if ctx.get("intent") in ("CREATE_CROP", "CREATE_FIELD", "UPDATE_CROP") and ctx.get("awaiting"):
        intent = ctx["intent"]
        awaiting = ctx["awaiting"]
        slots = dict(ctx.get("slots") or {})

        if awaiting == "confirm":
            fields = _get_user_fields(user) if intent in ("CREATE_CROP", "CREATE_FIELD") else []
            crops = _get_user_crops(user) if intent == "UPDATE_CROP" else []
            # explicit navigation breaks out of confirmation
            if _is_navigation_command(msg) and not _match_word_set(msg, YES_WORDS) and not _match_word_set(msg, NO_WORDS):
                ctx = _fresh_context()
            elif _match_word_set(msg, NO_WORDS):
                return _response(
                    reply="Cancelled. Nothing was saved.",
                    intent=intent, context=_fresh_context(), extra=extra,
                )
            elif _match_word_set(msg, YES_WORDS):
                conf = _build_confirmation(intent, slots, fields, {"intent": intent, "slots": slots})
                action = (conf.get("confirmation") or {}).get("action")
                payload = (conf.get("confirmation") or {}).get("payload") or {}
                result = execute_action(action, payload, user)
                commands = [result.get("ui_command")] if result.get("ui_command") else []
                return _response(
                    reply=result["message"],
                    intent=intent,
                    context=_fresh_context(),
                    ui_commands=commands,
                    extra={**extra, "result": result.get("data"), "pending_action": None},
                )
            else:
                conf = _build_confirmation(intent, slots, fields, {"intent": intent, "slots": slots})
                question = "Please reply yes to save or no to cancel. " + (conf.get("question") or "")
                return _response(
                    reply=question, intent=intent, context=ctx, question=question,
                    requires_confirmation=True,
                    confirmation=conf.get("confirmation"),
                    ui_commands=conf.get("ui_commands"),
                    extra=extra,
                )

        if ctx.get("intent") in ("CREATE_CROP", "CREATE_FIELD", "UPDATE_CROP") and not _is_navigation_command(msg):
            fields = _get_user_fields(user) if ctx["intent"] in ("CREATE_CROP", "CREATE_FIELD") else []
            crops = _get_user_crops(user) if ctx["intent"] == "UPDATE_CROP" else []
            accepted, error_q = _apply_answer(awaiting, msg, slots, fields, crops)
            if not accepted:
                ctx = {**ctx, "slots": slots, "awaiting": awaiting}
                prefill = _prefill_command(intent, slots)
                return _response(
                    reply=error_q or "Please try again.", intent=intent, context=ctx,
                    question=error_q, ui_commands=[prefill] if prefill else [], extra=extra,
                )
            ctx = {"intent": intent, "slots": slots, "awaiting": None}
            out = _advance(intent, slots, ctx, fields, crops)
            out.update(extra)
            return out

        # navigation command: drop the active flow and fall through
        ctx = _fresh_context()

    # --- fresh intent detection ---
    intent = detect_intent(msg)

    if intent == "NAVIGATE_TO_SCREEN":
        return _handle_navigate(msg, extra)

    if intent == "CREATE_CROP":
        fields = _get_user_fields(user)
        slots: Dict[str, Any] = {}
        # opportunistic extraction from the first message
        field = resolve_field(msg, fields)
        if field:
            slots["field_id"] = field.get("fieldid")
        m = re.search(
            r"(?:add|create|new|record|register)\s+(?:a\s+|new\s+)?crop\s+(?:of\s+)?([a-zA-Z][a-zA-Z ]{1,40}?)(?=\s+(?:in|to|on|for|at)\b|\s+sown\b|\s+planted\b|\d{4}|$)",
            msg, flags=re.IGNORECASE,
        )
        if not m:
            m = re.search(r"\b(?:sowed|sown|planted|grow|growing)\s+([a-zA-Z][a-zA-Z ]{1,40}?)(?=\s+(?:in|to|on|for|at)\b|\s+(?:today|yesterday|tomorrow)\b|\d{4}|$)", msg, flags=re.IGNORECASE)
        if m:
            cand = m.group(1).strip().lower()
            if cand and cand not in {"a", "the", "my", "crop", "new"} and not _contains_date_words(cand):
                slots["crop_name"] = cand[:100]
        if _contains_date_words(msg):
            parsed = parse_date(msg)
            if parsed:
                slots["sowing_date"] = parsed
        ctx = {"intent": "CREATE_CROP", "slots": slots, "awaiting": None}
        out = _advance("CREATE_CROP", slots, ctx, fields, [])
        out.update(extra)
        return out

    if intent == "CREATE_FIELD":
        fields = _get_user_fields(user)
        slots = {}
        m = re.search(
            r"(?:add|create|new|register)\s+(?:a\s+|new\s+)?field\s+(?:named|called)?\s*([a-zA-Z0-9][a-zA-Z0-9 _-]{0,80})",
            msg, flags=re.IGNORECASE,
        )
        if m:
            cand = m.group(1).strip(" .!?,")
            if cand and cand.lower() not in {"for", "with", "in"}:
                slots["name"] = cand[:120]
        ctx = {"intent": "CREATE_FIELD", "slots": slots, "awaiting": None}
        out = _advance("CREATE_FIELD", slots, ctx, fields, [])
        out.update(extra)
        return out

    if intent == "UPDATE_CROP":
        crops = _get_user_crops(user)
        slots = {}
        crop = resolve_crop(msg, crops)
        if crop:
            slots["crop_id"] = crop.get("id")
        m = re.search(r"(?:growth stage|stage)\s*(?:to|is|as)?\s*([a-zA-Z ]{3,40})", msg, flags=re.IGNORECASE)
        if m:
            cand = m.group(1).strip()
            if cand:
                slots["growth_stage"] = cand.title()
        ctx = {"intent": "UPDATE_CROP", "slots": slots, "awaiting": None}
        out = _advance("UPDATE_CROP", slots, ctx, [], crops)
        out.update(extra)
        return out

    if intent == "VIEW_FIELDS":
        return _handle_view_fields(user, extra)

    if intent == "VIEW_CROPS":
        return _handle_view_crops(user, msg, extra)

    if intent == "VIEW_SUGGESTIONS":
        return _handle_view_suggestions(user, extra)

    if intent == "VIEW_WEATHER":
        return _response(
            reply="Weather is not connected yet, so I cannot give a live forecast. I can still help with your saved fields, crops, soil reports and suggestions.",
            intent=intent, context=_fresh_context(), extra=extra,
        )

    if intent == "UPLOAD_SOIL_REPORT":
        fields = _get_user_fields(user)
        field = resolve_field(msg, fields)
        params = {"field_id": field.get("fieldid")} if field else {}
        cmds = [{"type": "navigate", "route": "fields", "params": {**params, "open_soil_upload": True}}]
        if not fields:
            reply = "You do not have any fields yet. Please add a field first, then upload a soil health card for it."
        elif field:
            reply = f"Opening the soil health card upload for {field.get('name')}. You can upload a photo or PDF of the card, then review the values before saving."
        else:
            reply = "Opening soil health card upload. Choose the field you want to add the soil report to."
        return _response(reply=reply, intent=intent, context=_fresh_context(), ui_commands=cmds, extra=extra)

    if intent == "GENERAL_AGRICULTURE_HELP":
        reply = (
            "Hello! I am your AgriVyaan farm assistant. I can add or update crops, add fields, show your fields, "
            "crops and suggestions, and guide you to upload a soil health card. I only use your saved data and I cannot "
            "confirm diseases or give pesticide doses. What would you like to do?"
        )
        return _response(reply=reply, intent=intent, context=_fresh_context(), extra=extra)

    if intent == "ASK_QUESTION":
        reply = (
            "I can only give general, safe guidance from your saved data. For specific crop problems, upload or open a "
            "verified soil report, or contact your local agriculture officer or Kisan Call Centre (1800-180-1551). "
            "I cannot confirm a disease or recommend pesticide doses. You can ask me to add a crop, show your fields, "
            "or open suggestions."
        )
        # Basic safe keyword guidance (no doses, no diagnosis)
        low = _lower(msg)
        if any(w in low for w in ("water", "irrigation", "irrigate")):
            reply = (
                "General guidance: irrigate based on soil moisture and crop stage rather than a fixed schedule. "
                "Check that the top soil is moist before watering and avoid waterlogging. I cannot give a precise "
                "schedule without your field data. Would you like to add or update a crop for reminders?"
            )
        elif any(w in low for w in ("fertilizer", "fertiliser", "urea", "npk")):
            reply = (
                "General guidance: fertilizer amounts depend on your soil test values and crop stage. "
                "I cannot recommend pesticide doses or exact fertilizer quantities. Please follow your verified soil "
                "health card and local agriculture officer advice. You can upload a soil health card in My Fields."
            )
        elif any(w in low for w in ("yellow", "pest", "disease", "blight", "spot", "wilt", "insect")):
            reply = (
                "I cannot confirm a disease or pest from text, and I cannot give pesticide doses. Please inspect the "
                "crop, note the affected area, and contact your local agriculture officer or Kisan Call Centre "
                "(1800-180-1551). You can also upload a soil health card for nutrient-related checks."
            )
        return _response(reply=reply, intent=intent, context=_fresh_context(), extra=extra)

    # fallback
    reply = (
        "I can help you add or update a crop, add a field, show your fields, crops or suggestions, or guide you to "
        "upload a soil health card. Could you rephrase that?"
    )
    return _response(reply=reply, intent="UNKNOWN", context=_fresh_context(), extra=extra)


def _handle_navigate(msg: str, extra: dict) -> dict:
    s = _lower(msg)
    routes = {
        "home": ("home", "dashboard"),
        "fields": ("field", "fields", "my fields"),
        "voice": ("voice", "assistant", "agent"),
        "suggestions": ("suggestion", "suggestions"),
        "profile": ("profile", "account", "settings"),
    }
    chosen = None
    for route, words in routes.items():
        if any(re.search(rf"\b{re.escape(w)}\b", s) for w in words):
            chosen = route
            break
    if not chosen:
        return _response(
            reply="Which screen should I open? You can say Home, My Fields, Voice AI, Suggestions or Profile.",
            intent="NAVIGATE_TO_SCREEN", context=_fresh_context(), extra=extra,
        )
    labels = {"home": "Home", "fields": "My Fields", "voice": "Voice AI", "suggestions": "Suggestions", "profile": "Profile"}
    return _response(
        reply=f"Opening {labels[chosen]}.",
        intent="NAVIGATE_TO_SCREEN",
        context=_fresh_context(),
        ui_commands=[{"type": "navigate", "route": chosen, "params": {}}],
        extra=extra,
    )


def _handle_view_fields(user: AuthUser, extra: dict) -> dict:
    fields = _get_user_fields(user)
    if not fields:
        reply = "You have no fields saved yet. Say 'add field' and I can create one with you."
    else:
        lines = [f"{i + 1}. {f.get('name') or 'Unnamed'} (ID {f.get('fieldid')})" + (f" - {f.get('area_ha')} ha" if f.get("area_ha") not in (None, "") else "") for i, f in enumerate(fields)]
        reply = f"You have {len(fields)} field(s): " + "; ".join(lines) + "."
    return _response(
        reply=reply, intent="VIEW_FIELDS", context=_fresh_context(),
        ui_commands=[{"type": "navigate", "route": "fields", "params": {}}],
        extra={**extra, "items": fields},
    )


def _handle_view_crops(user: AuthUser, msg: str, extra: dict) -> dict:
    fields = _get_user_fields(user)
    field = resolve_field(msg, fields)
    crops = _get_user_crops(user)
    if field:
        crops = [c for c in crops if str(c.get("field_id")) == str(field.get("fieldid"))]
    if not crops:
        reply = "You have no crops saved yet. Say 'add crop' and I will guide you one question at a time."
        params: dict = {"field_id": field.get("fieldid")} if field else {}
    else:
        lines = []
        for i, c in enumerate(crops[:10]):
            lines.append(
                f"{i + 1}. {c.get('crop_name')}"
                + (f" ({c.get('variety')})" if c.get("variety") else "")
                + f" in field {c.get('field_id')}, stage {c.get('growth_stage') or 'unknown'}"
            )
        reply = f"You have {len(crops)} crop(s): " + "; ".join(lines) + "."
        params = {"field_id": field.get("fieldid")} if field else {}
    return _response(
        reply=reply, intent="VIEW_CROPS", context=_fresh_context(),
        ui_commands=[{"type": "navigate", "route": "fields", "params": params}],
        extra={**extra, "items": crops},
    )


def _handle_view_suggestions(user: AuthUser, extra: dict) -> dict:
    try:
        res = DB().table("suggestions").select("*").eq("fid", user.fid).eq("status", "open").execute()
        rows = list(res.data or [])
    except Exception:
        return _response(
            reply="Suggestions are not available yet because the suggestions table is missing. Please run the database migration, then try again.",
            intent="VIEW_SUGGESTIONS", context=_fresh_context(),
            ui_commands=[{"type": "navigate", "route": "suggestions"}],
            extra=extra,
        )
    if not rows:
        reply = "You have no open suggestions right now. Open the Suggestions tab and tap Generate to create suggestions from your saved field and crop data."
    else:
        lines = [f"{i + 1}. {r.get('title')}" for i, r in enumerate(rows[:5])]
        reply = f"You have {len(rows)} open suggestion(s): " + "; ".join(lines) + "."
    return _response(
        reply=reply, intent="VIEW_SUGGESTIONS", context=_fresh_context(),
        ui_commands=[{"type": "navigate", "route": "suggestions"}],
        extra={**extra, "items": rows},
    )
