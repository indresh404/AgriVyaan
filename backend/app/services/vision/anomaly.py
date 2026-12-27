"""Anomaly scoring (pure functions).

Anomaly means "looks unusual", not "diseased".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np


@dataclass
class ZoneAnomaly:
    zone_id: str
    anomaly_score: float  # 0-1
    z_exg: float
    z_vari: float
    yellow_pct: float
    brown_pct: float
    reason: str


def _z_scores(values: List[float]) -> List[float]:
    arr = np.array(values, dtype=np.float32)
    mean = float(np.mean(arr))
    std = float(np.std(arr))
    if std < 1e-6:
        return [0.0 for _ in values]
    return [float((v - mean) / std) for v in values]


def score_zone_anomalies(
    zone_features: List[Dict],
    *,
    w_z_exg: float = 0.4,
    w_z_vari: float = 0.3,
    w_yellow: float = 0.15,
    w_brown: float = 0.15,
) -> List[ZoneAnomaly]:
    """Compute anomaly scores for zones.

    zone_features: list of dicts with keys: zone_id, exg_mean, vari_mean, yellow_pct, brown_pct
    Returns scores 0-1. Higher = more unusual vs field baseline.
    """
    if not zone_features:
        return []

    exg_vals = [float(z.get("exg_mean", 0.0)) for z in zone_features]
    vari_vals = [float(z.get("vari_mean", 0.0)) for z in zone_features]
    z_exg = _z_scores(exg_vals)
    z_vari = _z_scores(vari_vals)

    raw_scores: List[float] = []
    for i, z in enumerate(zone_features):
        yellow = float(z.get("yellow_pct", 0.0))
        brown = float(z.get("brown_pct", 0.0))
        # anomaly: lower ExG/VARI than baseline is suspicious, so use negative z (inverted)
        # but also allow absolute deviation; spec says |z_exg| - follow spec literally.
        raw = (w_z_exg * abs(z_exg[i])) + (w_z_vari * abs(z_vari[i])) + (w_yellow * yellow) + (w_brown * brown)
        raw_scores.append(raw)

    # normalize to 0-1 by field max (keeps it relative, deterministic)
    max_raw = max(raw_scores) if raw_scores else 1.0
    if max_raw < 1e-6:
        max_raw = 1.0

    results: List[ZoneAnomaly] = []
    for i, z in enumerate(zone_features):
        score = min(1.0, max(0.0, raw_scores[i] / max_raw))
        # build reason
        reasons = []
        if abs(z_exg[i]) >= 1.0:
            reasons.append("unusual greenness vs field" if z_exg[i] > 0 else "lower greenness than field")
        if abs(z_vari[i]) >= 1.0:
            reasons.append("unusual vegetation index vs field")
        yellow = float(z.get("yellow_pct", 0.0))
        brown = float(z.get("brown_pct", 0.0))
        if yellow > 0.15:
            reasons.append("more yellow than usual")
        if brown > 0.10:
            reasons.append("more brown than usual")
        if not reasons:
            reasons.append("close to field baseline")
        results.append(ZoneAnomaly(
            zone_id=str(z.get("zone_id")),
            anomaly_score=round(score, 4),
            z_exg=round(z_exg[i], 4),
            z_vari=round(z_vari[i], 4),
            yellow_pct=round(yellow, 4),
            brown_pct=round(brown, 4),
            reason="; ".join(reasons[:3]),
        ))
    return results
