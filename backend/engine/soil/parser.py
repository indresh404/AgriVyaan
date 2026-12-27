"""Deterministic Soil Health Card text parser.

The same parser runs on Sarvam Document AI markdown, local Tesseract text and
typed manual text. It never sends or logs anything. Personal fields (name,
address, phone, account ...) are removed from the redacted text that is kept.

Supported wording comes from ``data/soil_synonyms.json`` (English, Hindi,
Marathi). Devanagari digits are normalised and common OCR confusions in
numbers are fixed (O/o -> 0, l/I/| -> 1, decimal comma -> point).
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

from ..core.util import read_json

PARAMS_ORDER = ["N", "P", "K", "S", "Zn", "Fe", "Cu", "Mn", "B", "pH", "EC", "OC"]

DIGIT_MAP = {
    **{chr(0x0966 + i): str(i) for i in range(10)},  # Devanagari
    **{chr(0x09E6 + i): str(i) for i in range(10)},  # Bengali
    **{chr(0x0A66 + i): str(i) for i in range(10)},  # Gurmukhi
    **{chr(0x0AE6 + i): str(i) for i in range(10)},  # Gujarati
    **{chr(0x0BE6 + i): str(i) for i in range(10)},  # Tamil
    **{chr(0x0C66 + i): str(i) for i in range(10)},  # Telugu
    **{chr(0x0CE6 + i): str(i) for i in range(10)},  # Kannada
    **{chr(0x0D66 + i): str(i) for i in range(10)},  # Malayalam
}

RATING_PRETTY = {
    "low": "Low", "medium": "Medium", "high": "High", "acidic": "Acidic",
    "slightly acidic": "Slightly acidic", "neutral": "Neutral", "slightly alkaline": "Slightly alkaline",
    "alkaline": "Alkaline", "normal": "Normal", "critical": "Critical", "injurious": "Injurious",
}

UNIT_PRETTY = {"kg/ha": "kg/ha", "ppm": "ppm", "dS/m": "dS/m", "%": "%"}

PERSONAL_LATIN = [
    "name", "father", "husband", "address", "mobile", "phone", "aadhaar", "aadhar", "account",
    "bank", "village", "farmer", "beneficiary", "beneficiary name", "account number", "survey number",
]
PERSONAL_INDIC = ["नाम", "पिता", "पति", "पता", "मोबाइल", "फोन", "आधार", "खाता", "बैंक", "गाँव", "गांव", "किसान", "लाभार्थी", "जिला", "तहसील", "गट क्रमांक", "सर्वे"]

_NUM_TOKEN = re.compile(r"[0-9OoIl|]+(?:[.,][0-9OoIl|]+)*")
_DECIMAL = re.compile(r"-?\d+(?:\.\d+)?")


def to_ascii_digits(text: str) -> str:
    return "".join(DIGIT_MAP.get(ch, ch) for ch in str(text))


def _fix_number_token(tok: str) -> str:
    if not any(ch.isdigit() for ch in tok):
        return tok
    out = tok.replace(",", ".")
    out = out.replace("O", "0").replace("o", "0").replace("I", "1").replace("l", "1").replace("|", "1")
    return out


def fix_ocr_artifacts(text: str) -> str:
    return _NUM_TOKEN.sub(lambda m: _fix_number_token(m.group(0)), text)


def normalize_text(text: str) -> str:
    t = to_ascii_digits(str(text or ""))
    t = t.replace("\u2013", "-").replace("\u2014", "-").replace("\u2212", "-")
    t = fix_ocr_artifacts(t)
    t = re.sub(r"[ \t]+", " ", t)
    return t


def load_synonyms(cfg) -> Dict[str, Any]:
    data = read_json(cfg.data_dir / "soil_synonyms.json", None)
    if isinstance(data, dict):
        return data
    data = read_json(cfg.app_data_dir / "soil_synonyms.json", None)
    return data if isinstance(data, dict) else {}


def _is_latin(alias: str) -> bool:
    return all(ord(ch) < 128 for ch in alias)


def _alias_positions(line: str, alias: str) -> List[Tuple[int, int]]:
    out: List[Tuple[int, int]] = []
    if not alias:
        return out
    if _is_latin(alias):
        pat = re.compile(r"(?<![A-Za-z0-9])" + re.escape(alias) + r"(?![A-Za-z0-9])", re.IGNORECASE)
        for m in pat.finditer(line):
            out.append((m.start(), m.end()))
    else:
        low = line.lower()
        al = alias.lower()
        start = 0
        while True:
            i = low.find(al, start)
            if i < 0:
                break
            out.append((i, i + len(al)))
            start = i + max(1, len(al))
    return out


def _find_param(line: str, synonyms: Dict[str, Any]) -> Optional[Tuple[str, str, int, int]]:
    """Longest alias match on the line -> (param, alias, start, end)."""
    best: Optional[Tuple[str, str, int, int]] = None
    for param, langs in (synonyms.get("parameters") or {}).items():
        aliases = []
        for lang_aliases in (langs or {}).values():
            aliases.extend(lang_aliases or [])
        for alias in aliases:
            for s, e in _alias_positions(line, alias):
                cand = (param, alias, s, e)
                if best is None or (e - s) > (best[3] - best[2]) or ((e - s) == (best[3] - best[2]) and s < best[2]):
                    best = cand
    return best


def _find_unit(text: str, synonyms: Dict[str, Any]) -> Optional[str]:
    low = text.lower()
    best: Optional[Tuple[int, str]] = None
    for canonical, aliases in (synonyms.get("unit_map") or {}).items():
        for alias in aliases or []:
            al = alias.lower()
            if _is_latin(al):
                if al == "%":
                    found = "%" in low
                else:
                    found = re.search(r"(?<![a-z0-9])" + re.escape(al) + r"(?![a-z0-9])", low) is not None
            else:
                found = al in low
            if found and (best is None or len(al) > best[0]):
                best = (len(al), canonical)
    return best[1] if best else None


def _find_rating(text: str, synonyms: Dict[str, Any]) -> Optional[str]:
    rating_syn = synonyms.get("rating_synonyms") or {}
    candidates: List[Tuple[int, str]] = []
    for canonical, aliases in rating_syn.items():
        for alias in aliases or []:
            for _s, _e in _alias_positions(text, alias):
                candidates.append((len(alias), canonical))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return RATING_PRETTY.get(candidates[0][1], candidates[0][1])


def _find_metadata(lines: List[str], synonyms: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    meta_syn = synonyms.get("metadata_synonyms") or {}
    for key, aliases in meta_syn.items():
        for line in lines:
            hit = None
            for alias in sorted(aliases or [], key=len, reverse=True):
                pos = _alias_positions(line, alias)
                if pos:
                    hit = (alias, pos[0][1])
                    break
            if hit is None:
                continue
            alias, end = hit
            value = line[end:].strip(" :;=-|।,\t")
            value = re.sub(r"\s+", " ", value).strip()
            if value:
                out[key] = {"value": value, "alias": alias, "confidence": "high" if _is_latin(alias) else "medium"}
                break
    return out


def is_personal_line(line: str) -> bool:
    low = line.lower()
    for word in PERSONAL_LATIN:
        if re.search(r"(?<![a-z])" + re.escape(word) + r"(?![a-z])", low):
            return True
    for word in PERSONAL_INDIC:
        if word in line:
            return True
    return False


def redact(text: str) -> Tuple[str, int]:
    kept: List[str] = []
    removed = 0
    for line in str(text or "").splitlines():
        if line.strip() and is_personal_line(line):
            removed += 1
            continue
        kept.append(line)
    return "\n".join(kept), removed


def _empty_row() -> Dict[str, Any]:
    return {"value": None, "unit": None, "rating": None, "raw": None, "confidence": "low", "source_alias": None}


def parse_text(cfg, text: str) -> Dict[str, Any]:
    """Parse card text into the 12 Soil Health Card parameters + metadata."""
    synonyms = load_synonyms(cfg)
    norm = normalize_text(text)
    lines = [ln.strip() for ln in norm.splitlines() if ln.strip()]
    values: Dict[str, Dict[str, Any]] = {p: _empty_row() for p in PARAMS_ORDER}
    used_lines: Dict[str, int] = {}
    for idx, line in enumerate(lines):
        hit = _find_param(line, synonyms)
        if hit is None:
            continue
        param, alias, _s, end = hit
        if used_lines.get(param) is not None:
            continue
        remainder = line[end:]
        num_m = _DECIMAL.search(remainder)
        if num_m is None:
            continue
        try:
            value = float(num_m.group(0))
        except ValueError:
            continue
        after = remainder[num_m.end():]
        unit = _find_unit(after, synonyms)
        rating = _find_rating(after, synonyms)
        if rating is None:
            rating = _find_rating(remainder[:num_m.start()], synonyms)
        row = {
            "value": value,
            "unit": UNIT_PRETTY.get(unit, unit) if unit else None,
            "rating": rating,
            "raw": line,
            "confidence": "high",
            "source_alias": alias,
        }
        if rating is None:
            row["confidence"] = "low"
        elif unit is None:
            row["confidence"] = "medium"
        values[param] = row
        used_lines[param] = idx
    meta_raw = _find_metadata(lines, synonyms)
    metadata = {k: meta_raw.get(k, {}).get("value", "unknown") for k in ("card_number", "reference_id", "test_date", "lab_name")}
    redacted_text, removed = redact(norm)
    missing = [p for p in PARAMS_ORDER if values[p]["value"] is None]
    return {
        "parser_version": 1,
        "normalisation": "Indic digits to ASCII; OCR O/o to 0 and l/I/| to 1 inside numeric tokens; decimal comma to point; alias and rating synonyms from data/soil_synonyms.json",
        "metadata": metadata,
        "metadata_detail": meta_raw,
        "values": values,
        "missing": missing,
        "text_redacted": redacted_text,
        "lines_used": used_lines,
        "personal_lines_removed": removed,
        "recognised_count": len(PARAMS_ORDER) - len(missing),
    }


def parsed_from_manual_json(cfg, data: Dict[str, Any]) -> Dict[str, Any]:
    """Build the same parsed structure from typed JSON (manual entry path)."""
    synonyms = load_synonyms(cfg)
    raw_values = data.get("values") if isinstance(data.get("values"), dict) else data
    values: Dict[str, Dict[str, Any]] = {p: _empty_row() for p in PARAMS_ORDER}
    for param in PARAMS_ORDER:
        if param not in raw_values:
            continue
        item = raw_values[param]
        if isinstance(item, dict):
            val, unit, rating = item.get("value"), item.get("unit"), item.get("rating")
        else:
            val, unit, rating = item, None, None
        try:
            value = None if val in (None, "", "unknown") else float(val)
        except (TypeError, ValueError):
            value = None
        unit_c = _find_unit(str(unit), synonyms) if unit else None
        unit_final = UNIT_PRETTY.get(unit_c, unit_c) if unit_c else (str(unit) if unit else None)
        rating_final = _find_rating(str(rating), synonyms) if rating else None
        if rating_final is None and rating and str(rating).strip().lower() in RATING_PRETTY:
            rating_final = RATING_PRETTY[str(rating).strip().lower()]
        row = _empty_row()
        row.update({"value": value, "unit": unit_final, "rating": rating_final, "raw": "manual entry", "source_alias": "manual"})
        if value is not None:
            row["confidence"] = "high" if (rating_final is not None and (unit_final is not None)) else "medium"
            if rating_final is None:
                row["confidence"] = "low"
        values[param] = row
    meta_in = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
    metadata = {k: str(meta_in.get(k, "unknown") or "unknown") for k in ("card_number", "reference_id", "test_date", "lab_name")}
    missing = [p for p in PARAMS_ORDER if values[p]["value"] is None]
    return {
        "parser_version": 1,
        "normalisation": "manual JSON entry; units and ratings normalised with data/soil_synonyms.json",
        "metadata": metadata,
        "metadata_detail": {},
        "values": values,
        "missing": missing,
        "text_redacted": "",
        "lines_used": {},
        "personal_lines_removed": 0,
        "recognised_count": len(PARAMS_ORDER) - len(missing),
    }
