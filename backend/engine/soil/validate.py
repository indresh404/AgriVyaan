"""Validate parsed Soil Health Card values against data/soil_ranges.json.

Every flag forces operator review. A value is only saved as confirmed after
all flags are acknowledged in the review page (or with the explicit command
line check). Ranges and rating bands are STARTING VALUES to verify against
the printed card and local norms.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from ..core.util import read_json
from .parser import PARAMS_ORDER, RATING_PRETTY, load_synonyms


def load_ranges(cfg) -> Dict[str, Any]:
    data = read_json(cfg.data_dir / "soil_ranges.json", None)
    if isinstance(data, dict):
        return data
    data = read_json(cfg.app_data_dir / "soil_ranges.json", None)
    return data if isinstance(data, dict) else {}


def _expected_ratings(spec: Dict[str, Any], value: float) -> List[str]:
    """Ratings the printed card can plausibly show for this value (adjacent bands allowed)."""
    if isinstance(spec.get("rating_lookup"), list):
        labels: List[str] = []
        prev = None
        for band in spec["rating_lookup"]:
            mx = band.get("max")
            if mx is None or value <= float(mx):
                labels.append(str(band.get("rating")))
                if prev is not None:
                    labels.append(prev)
                break
            prev = str(band.get("rating"))
        return labels
    bands = spec.get("rating_bands") or []
    labels = []
    for i, band in enumerate(bands):
        mx = band.get("max")
        if mx is None or value <= float(mx):
            labels.append(str(band.get("rating")))
            if i > 0:
                labels.append(str(bands[i - 1].get("rating")))
            if i + 1 < len(bands):
                labels.append(str(bands[i + 1].get("rating")))
            break
    return labels


def derive_rating(spec: Dict[str, Any], value: Optional[float]) -> Optional[str]:
    if value is None:
        return None
    lookup = spec.get("rating_lookup") or spec.get("rating_bands") or []
    for band in lookup:
        mx = band.get("max")
        if mx is None or float(value) <= float(mx):
            return str(band.get("rating"))
    return None


def _canonical_rating(text: Any) -> Optional[str]:
    if text is None:
        return None
    s = str(text).strip().lower()
    if not s or s == "unknown":
        return None
    for key, pretty in RATING_PRETTY.items():
        if s == key or s == pretty.lower():
            return pretty
    return None


def validate_parsed(cfg, parsed: Dict[str, Any]) -> Dict[str, Any]:
    ranges = load_ranges(cfg)
    params = ranges.get("parameters") or {}
    synonyms = load_synonyms(cfg)
    parsed_values = parsed.get("values") or {}
    rows: List[Dict[str, Any]] = []
    flags: List[Dict[str, Any]] = []

    def add_flag(param: str, code: str, message: str) -> None:
        flags.append({"id": f"{param}:{code}", "param": param, "code": code, "message": message})

    for param in PARAMS_ORDER:
        spec = params.get(param) or {}
        src = parsed_values.get(param) or {}
        value = src.get("value")
        try:
            value = None if value is None else float(value)
        except (TypeError, ValueError):
            value = None
        unit = src.get("unit")
        rating = _canonical_rating(src.get("rating"))
        row_flags: List[str] = []
        before = len(flags)

        if value is None:
            add_flag(param, "missing", f"{param}: value is missing")
        else:
            lo, hi = spec.get("min"), spec.get("max")
            if lo is not None and hi is not None and not (float(lo) <= value <= float(hi)):
                add_flag(param, "out_of_range", f"{param}: {value:g} is outside the plausible range {lo} to {hi}")
            allowed = [str(u).lower() for u in (spec.get("allowed_units") or [])]
            unit_optional = bool(spec.get("unit_optional", False))
            unit_text = str(unit).strip().lower() if unit else None
            if unit_text is None:
                if not unit_optional:
                    add_flag(param, "unit_missing", f"{param}: unit is missing (expected {spec.get('unit')})")
            else:
                if unit_text not in allowed:
                    # accept any allowed unit synonym canonicalised by the parser
                    add_flag(param, "unit_mismatch", f"{param}: unit '{unit}' is not one of {spec.get('allowed_units')}")
            expected = _expected_ratings(spec, value) if (spec and (spec.get("rating_bands") or spec.get("rating_lookup"))) else []
            if rating is None:
                add_flag(param, "rating_missing", f"{param}: printed rating was not read")
            elif expected and rating not in expected:
                add_flag(param, "rating_inconsistent", f"{param}: printed rating '{rating}' does not fit the value {value:g} on the rating scale (expected one of {sorted(set(expected))})")
            elif not expected and spec and not spec.get("rating_bands") and not spec.get("rating_lookup"):
                add_flag(param, "rating_unchecked", f"{param}: no rating scale in soil_ranges.json")

        # confidence: high only when value, unit (unless optional) and a consistent rating are present
        confidence = "high"
        if value is None:
            confidence = "low"
        elif any(f["param"] == param and f["code"] in {"rating_missing", "rating_inconsistent", "rating_unchecked"} for f in flags[before:]):
            confidence = "low"
        elif any(f["param"] == param and f["code"] in {"unit_missing", "unit_mismatch"} for f in flags[before:]):
            confidence = "medium"
        if value is not None and confidence == "high" and src.get("confidence") == "low":
            confidence = "low"
            add_flag(param, "low_confidence_parse", f"{param}: parser confidence is low for this line")

        row_flags = [f["id"] for f in flags[before:]]
        rows.append({
            "param": param,
            "name": spec.get("name", param),
            "value": value,
            "unit": unit,
            "expected_unit": spec.get("unit"),
            "rating": rating,
            "derived_rating": derive_rating(spec, value),
            "confidence": confidence,
            "raw": src.get("raw"),
            "source_alias": src.get("source_alias"),
            "flags": row_flags,
            "range": {"min": spec.get("min"), "max": spec.get("max")},
        })

    present = [p for p in PARAMS_ORDER if any(r["param"] == p and r["value"] is not None for r in rows)]
    return {
        "rows": rows,
        "flags": flags,
        "flag_ids": [f["id"] for f in flags],
        "all_present": len(present) == len(PARAMS_ORDER),
        "present_count": len(present),
        "missing": [p for p in PARAMS_ORDER if p not in present],
        "flags_count": len(flags),
        "review_required": len(flags) > 0,
        "ranges_status": "STARTING VALUES from data/soil_ranges.json; TO VERIFY against the printed card and local norms",
        "rule": "All 12 values must be present, inside plausible ranges, with a matching unit and a rating consistent with the rating scale. Every flag must be acknowledged before confirm.",
        "metadata": parsed.get("metadata") or {},
    }


def validation_from_rows(cfg, rows: List[Dict[str, Any]], metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Re-validate edited rows from the review page by rebuilding the parsed shape."""
    values: Dict[str, Any] = {}
    for r in rows:
        values[r["param"]] = {
            "value": r.get("value"), "unit": r.get("unit"), "rating": r.get("rating"),
            "raw": r.get("raw", "edited in review"), "confidence": r.get("confidence", "high"),
            "source_alias": "review edit",
        }
    parsed = {
        "parser_version": 1,
        "metadata": metadata or {},
        "values": {p: values.get(p, {"value": None, "unit": None, "rating": None, "confidence": "low"}) for p in PARAMS_ORDER},
    }
    return validate_parsed(cfg, parsed)
