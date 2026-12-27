"""Growth stage lookup (reuses the existing backend stage rules).

Growth stage is only known when a sowing date was entered. Otherwise the
stage is ``unknown`` and a STARTING VALUE risk factor is used.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from .util import app_import, parse_date, to_iso


def growth_stage(cfg, sowing_date: Any, anchor_date: Any) -> Dict[str, Any]:
    day = parse_date(anchor_date)
    sow = parse_date(sowing_date)
    if sow is None:
        return {
            "stage": "unknown",
            "risk_factor": float(cfg.get("health.risk_factor_when_stage_unknown", 0.5)),
            "days_since_planting": None,
            "reviewed": False,
            "source": "sowing_date unknown; STARTING VALUE risk factor used",
        }
    mod = app_import("app.services.fusion.stage")
    try:
        res = mod.get_growth_stage(sow, today=day)
    except Exception as exc:  # noqa: BLE001
        return {"stage": "unknown", "risk_factor": float(cfg.get("health.risk_factor_when_stage_unknown", 0.5)),
                "days_since_planting": None, "reviewed": False, "source": f"stage lookup failed: {type(exc).__name__}"}
    return {
        "stage": res.get("stage", "unknown"),
        "risk_factor": float(res.get("risk_factor", 0.5)),
        "days_since_planting": res.get("days_since_planting"),
        "reviewed": bool(res.get("reviewed", False)),
        "source": "stage_rules.json (STARTING VALUES, not reviewed by an agronomist)",
        "sowing_date": to_iso(sow)[:10] if to_iso(sow) else None,
    }
