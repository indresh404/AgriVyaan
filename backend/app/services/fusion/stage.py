"""Growth stage lookup (pure)."""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Optional

DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "stage_rules.json"


def _load_rules() -> Dict[str, Any]:
    return json.loads(DATA_PATH.read_text(encoding="utf-8-sig"))


def get_growth_stage(planting_date: str | date | None, *, today: Optional[date] = None) -> Dict[str, Any]:
    """Return growth stage info from planting_date.

    planting_date: ISO date string or date.
    """
    rules = _load_rules()
    if planting_date is None:
        return {"stage": "unknown", "risk_factor": 0.5, "days_since_planting": None, "reviewed": rules.get("agronomist_reviewed", False)}
    if isinstance(planting_date, str):
        pd = datetime.fromisoformat(planting_date).date()
    else:
        pd = planting_date
    ref = today or date.today()
    days = (ref - pd).days
    if days < 0:
        days = 0
    for s in rules.get("stages", []):
        if s["min_day"] <= days <= s["max_day"]:
            return {
                "stage": s["name"],
                "risk_factor": float(s["risk_factor"]),
                "days_since_planting": days,
                "reviewed": bool(rules.get("agronomist_reviewed", False)),
            }
    return {"stage": "unknown", "risk_factor": 0.5, "days_since_planting": days, "reviewed": bool(rules.get("agronomist_reviewed", False))}
