"""Fusion priority scoring (pure, deterministic).

Weights are STARTING VALUES, UNVALIDATED - must be shown to the user.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class ZonePriority:
    zone_id: str
    priority: float  # 0-1
    band: str  # escalate|review|monitor
    why: List[str]
    components: Dict[str, float]


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def compute_zone_priority(
    *,
    zone_id: str,
    anomaly: float,
    change: float,
    weather_risk: float,
    stage_risk: float,
    neighbour_alert: float,
    days_since_checked: float,
    max_days: float = 14.0,
    weights: Dict[str, float] | None = None,
    escalate_at: float = 0.70,
    review_at: float = 0.40,
) -> ZonePriority:
    w = weights or {
        "anomaly": 0.25,
        "change": 0.20,
        "weather": 0.15,
        "stage": 0.15,
        "neighbour": 0.15,
        "recency": 0.10,
    }
    days_norm = clamp01(days_since_checked / max_days) if max_days > 0 else 0.0
    components = {
        "anomaly": clamp01(anomaly),
        "change": clamp01(change),
        "weather_risk": clamp01(weather_risk),
        "stage_risk": clamp01(stage_risk),
        "neighbour_alert": clamp01(neighbour_alert),
        "days_since_checked_norm": days_norm,
    }
    priority = (
        w.get("anomaly", 0.25) * components["anomaly"]
        + w.get("change", 0.20) * components["change"]
        + w.get("weather", 0.15) * components["weather_risk"]
        + w.get("stage", 0.15) * components["stage_risk"]
        + w.get("neighbour", 0.15) * components["neighbour_alert"]
        + w.get("recency", 0.10) * components["days_since_checked_norm"]
    )
    priority = round(clamp01(priority), 4)

    # why: top 3 contributing inputs
    contribs = {
        "unusual crop signal": w.get("anomaly", 0.25) * components["anomaly"],
        "got worse since last scan": w.get("change", 0.20) * components["change"],
        "weather risk": w.get("weather", 0.15) * components["weather_risk"],
        "crop stage sensitivity": w.get("stage", 0.15) * components["stage_risk"],
        "nearby verified reports": w.get("neighbour", 0.15) * components["neighbour_alert"],
        "not checked recently": w.get("recency", 0.10) * components["days_since_checked_norm"],
    }
    why = [k for k, _ in sorted(contribs.items(), key=lambda kv: kv[1], reverse=True)[:3]]

    if priority >= escalate_at:
        band = "escalate"
    elif priority >= review_at:
        band = "review"
    else:
        band = "monitor"

    return ZonePriority(zone_id=zone_id, priority=priority, band=band, why=why, components=components)


def fuse_zones(
    zones: List[Dict[str, Any]],
    *,
    weather_risk: float,
    stage_risk: float,
    neighbour_alert: float,
    weights: Dict[str, float] | None = None,
    escalate_at: float = 0.70,
    review_at: float = 0.40,
) -> List[Dict[str, Any]]:
    """Fuse per-zone signals into ranked priorities."""
    out = []
    for z in zones:
        p = compute_zone_priority(
            zone_id=str(z.get("zone_id")),
            anomaly=float(z.get("anomaly_score", 0.0)),
            change=float(z.get("change_score", 0.0)),
            weather_risk=weather_risk,
            stage_risk=stage_risk,
            neighbour_alert=neighbour_alert,
            days_since_checked=float(z.get("days_since_checked", 14.0)),
            weights=weights,
            escalate_at=escalate_at,
            review_at=review_at,
        )
        out.append({
            "zone_id": p.zone_id,
            "priority": p.priority,
            "band": p.band,
            "why": p.why,
            "components": p.components,
        })
    out.sort(key=lambda x: x["priority"], reverse=True)
    return out
