"""Possible-cause rules (data/cause_rules.json).

Rules are STARTING VALUES and are not reviewed by an agronomist. A cause is
always a possibility to check, never a diagnosis. The Unknown entry is always
kept so the list never implies certainty.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .util import load_data_json

_MISSING = object()


def resolve_signal(context: Dict[str, Any], dotted: str) -> Any:
    node: Any = context
    for part in str(dotted).split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list):
            try:
                node = node[int(part)]
            except (ValueError, IndexError):
                return _MISSING
        else:
            return _MISSING
    if node is None:
        return _MISSING
    return node


def _as_float(value: Any) -> Optional[float]:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def check_condition(cond: Dict[str, Any], context: Dict[str, Any]) -> Tuple[bool, str]:
    """Return (matched, human note). Missing signals never match."""
    signal = str(cond.get("signal", ""))
    value = resolve_signal(context, signal)
    if value is _MISSING:
        return False, f"{signal}: unknown"
    threshold = cond.get("value")
    if "in" in cond:
        options = cond.get("in") or []
        return (value in options), f"{value!r} in {options!r}"
    if "op" in cond:
        left = _as_float(value)
        right = _as_float(threshold)
        if left is None or right is None:
            return False, f"{signal}: not numeric"
        op = str(cond.get("op"))
        table = {
            ">=": left >= right, ">": left > right, "<=": left <= right, "<": left < right,
            "==": left == right, "!=": left != right,
        }
        if op not in table:
            return False, f"{signal}: unsupported op {op}"
        return bool(table[op]), f"{left:g} {op} {right:g}"
    return False, f"{signal}: condition has no test"


def evaluate_rules(cfg, context: Dict[str, Any], *, rules_name: str = "cause_rules.json") -> Dict[str, Any]:
    rules = load_data_json(cfg, rules_name) or {}
    reviewed = bool(rules.get("agronomist_reviewed", False))
    evaluated: List[Dict[str, Any]] = []
    causes: List[Dict[str, Any]] = []
    for rule in rules.get("rules", []):
        score = 0.0
        matched: List[Dict[str, Any]] = []
        missing: List[str] = []
        for cond in rule.get("conditions", []):
            ok, note = check_condition(cond, context)
            if note.endswith(": unknown"):
                missing.append(str(cond.get("signal")))
            if ok:
                w = float(cond.get("weight", 0.0))
                score += w
                if w > 0:
                    matched.append({"text": cond.get("text", ""), "weight": w, "signal": cond.get("signal")})
        score = round(min(1.0, score), 4)
        min_score = float(rule.get("min_score", 1.0))
        is_candidate = score >= min_score
        entry = {
            "id": rule.get("id"),
            "label": rule.get("label"),
            "score": score,
            "min_score": min_score,
            "matched": is_candidate,
            "matched_signals": matched,
            "missing_signals": sorted(set(missing)),
            "would_confirm": rule.get("would_confirm", ""),
            "source": rule.get("source", ""),
        }
        evaluated.append(entry)
        if is_candidate:
            causes.append({
                "id": rule.get("id"),
                "label": rule.get("label"),
                "score": score,
                "evidence": matched,
                "would_confirm": rule.get("would_confirm", ""),
                "source": rule.get("source", ""),
                "label_kind": "possible cause to check, not a diagnosis",
            })
    fallback = rules.get("fallback") or {
        "id": "unknown", "label": "Unknown (not enough evidence)",
        "would_confirm": "A field visit and a fresh soil test.",
    }
    unknown = {
        "id": fallback.get("id", "unknown"),
        "label": fallback.get("label", "Unknown (not enough evidence)"),
        "would_confirm": fallback.get("would_confirm", ""),
        "label_kind": "always listed because the rules cannot confirm any cause",
    }
    # Surface dryness evidence for water stress / waterlogging
    dryness = context.get("dryness") or {}
    dfusion = context.get("dryness_fusion") or {}
    if dryness.get("usable"):
        dom = dryness.get("dominant_state")
        if dom == "likely dry":
            causes.append({
                "id": "surface_dryness_stress",
                "label": "Possible surface dryness / water stress (uncalibrated)",
                "score": 0.55,
                "evidence": [{"text": f"Bare soil looks {dom} ({dryness.get('calibration_label', 'uncalibrated estimate')}).", "weight": 0.55, "signal": "dryness.dominant_state"}],
                "would_confirm": "Check soil 2-5 cm deep by hand or probe.",
                "source": "surface_dryness + water_rules.json (STARTING VALUES)",
                "label_kind": "possible cause to check, not a diagnosis",
            })
        elif dom == "possible standing water or shadow" or (dom == "likely wet" and dfusion.get("weather_condition") == "heavy_recent_rain"):
            causes.append({
                "id": "surface_waterlogging",
                "label": "Possible standing water or poor drainage (uncalibrated)",
                "score": 0.55,
                "evidence": [{"text": f"Bare soil state is {dom}.", "weight": 0.55, "signal": "dryness.dominant_state"}],
                "would_confirm": "Walk to the spot and check if water is standing or soil is saturated.",
                "source": "surface_dryness + water_rules.json (STARTING VALUES)",
                "label_kind": "possible cause to check, not a diagnosis",
            })
    return {
        "agronomist_reviewed": reviewed,
        "reviewed_label": "reviewed by an agronomist" if reviewed else "not reviewed by an agronomist (STARTING VALUES)",
        "rules_file": f"data/{rules_name}",
        "causes": causes,
        "unknown": unknown,
        "evaluated": evaluated,
        "note": "Causes are possibilities to check with an operator, agronomist or KVK. This is a possible pattern, not a lab test.",
        "signal_keys": sorted(context.keys()),
    }


def build_context(
    *,
    weather: Optional[Dict[str, Any]] = None,
    soil: Optional[Dict[str, Any]] = None,
    stage: Optional[Dict[str, Any]] = None,
    stage2: Optional[Dict[str, Any]] = None,
    stage1: Optional[Dict[str, Any]] = None,
    change: Optional[Dict[str, Any]] = None,
    dryness: Optional[Dict[str, Any]] = None,
    dryness_fusion: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Context dict whose dotted paths match data/cause_rules.json signals."""
    soil_values: Dict[str, Any] = {}
    if soil:
        for k, v in (soil.get("values") or {}).items():
            if isinstance(v, dict):
                soil_values[k] = {"value": v.get("value"), "unit": v.get("unit"), "rating": v.get("rating")}
    return {
        "weather": weather or {},
        "soil": {"values": soil_values, "status": (soil or {}).get("status"), "origin": (soil or {}).get("origin")},
        "stage": stage or {},
        "stage2": stage2 or {},
        "stage1": stage1 or {},
        "change": change or {},
        "dryness": dryness or {},
        "dryness_fusion": dryness_fusion or {},
    }
