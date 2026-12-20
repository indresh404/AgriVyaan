"""Change detection between scans (pure functions).

Compares each zone with the previous scan of the same field.
Normalises by whole-field change so seasonal greening is ignored.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class ZoneChange:
    zone_id: str
    change_score: float  # 0-1, higher = got worse relative to field
    change_confidence: str  # low|medium|high
    direction: str  # worse|stable|better|unknown
    reason: str


def compute_change_scores(
    current: List[Dict],
    previous: List[Dict],
    *,
    worsen_threshold: float = 0.15,
    gps_spread_m: Optional[float] = None,
    lighting_diff: Optional[float] = None,
) -> List[ZoneChange]:
    """Compare current zone features to previous scan.

    current/previous: list of dicts with zone_id, exg_mean, vari_mean, yellow_pct, brown_pct.
    Normalizes by whole-field change so uniform seasonal change is ignored.
    """
    if not current:
        return []
    prev_by_id = {str(z["zone_id"]): z for z in previous if "zone_id" in z}
    if not prev_by_id:
        return [
            ZoneChange(
                zone_id=str(z.get("zone_id")),
                change_score=0.0,
                change_confidence="low",
                direction="unknown",
                reason="No previous scan for comparison",
            )
            for z in current
        ]

    # per-zone delta: positive = worsening (more yellow/brown, less exg/vari)
    deltas: Dict[str, float] = {}
    for z in current:
        zid = str(z.get("zone_id"))
        prev = prev_by_id.get(zid)
        if not prev:
            continue
        d_exg = float(prev.get("exg_mean", 0.0)) - float(z.get("exg_mean", 0.0))  # drop = worse
        d_vari = float(prev.get("vari_mean", 0.0)) - float(z.get("vari_mean", 0.0))
        d_yellow = float(z.get("yellow_pct", 0.0)) - float(prev.get("yellow_pct", 0.0))
        d_brown = float(z.get("brown_pct", 0.0)) - float(prev.get("brown_pct", 0.0))
        # normalize exg/vari deltas roughly to 0-1 scale
        deltas[zid] = (0.25 * _norm_delta(d_exg, 50.0)) + (0.25 * _norm_delta(d_vari, 0.5)) + (0.25 * max(0.0, d_yellow)) + (0.25 * max(0.0, d_brown))

    if not deltas:
        return [
            ZoneChange(zone_id=str(z.get("zone_id")), change_score=0.0, change_confidence="low", direction="unknown", reason="No matching zones from previous scan")
            for z in current
        ]

    # whole-field mean delta (seasonal shift)
    field_mean_delta = sum(deltas.values()) / len(deltas)

    # confidence
    confidence = "high"
    if gps_spread_m is not None and gps_spread_m > 15:
        confidence = "low"
    if lighting_diff is not None and lighting_diff > 0.25:
        confidence = "low" if confidence == "low" else "medium"

    results: List[ZoneChange] = []
    for z in current:
        zid = str(z.get("zone_id"))
        if zid not in deltas:
            results.append(ZoneChange(zone_id=zid, change_score=0.0, change_confidence="low", direction="unknown", reason="Zone not present in previous scan"))
            continue
        relative = deltas[zid] - field_mean_delta  # relative to field-wide change
        score = max(0.0, min(1.0, relative / 0.3))  # scale: 0.3 relative delta = max
        if relative > worsen_threshold:
            direction = "worse"
            reason = "Got worse relative to the rest of the field"
        elif relative < -worsen_threshold:
            direction = "better"
            reason = "Improved relative to the rest of the field"
        else:
            direction = "stable"
            reason = "Similar to previous scan after field-wide change"
        results.append(ZoneChange(zone_id=zid, change_score=round(score, 4), change_confidence=confidence, direction=direction, reason=reason))
    return results


def _norm_delta(delta: float, scale: float) -> float:
    if scale == 0:
        return 0.0
    return max(0.0, min(1.0, delta / scale))
