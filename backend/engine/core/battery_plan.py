"""Lightweight rule-based smart battery flight planner (estimate only).

Never controls a drone. Flight time per battery is an ESTIMATE until measured
with the real payload. Exports JSON, CSV, and QGC WPL 110 .waypoints (marked
not flown or tested).
"""
from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .util import rnd, write_json


def _dist_m(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(float(a[0]) - float(b[0]), float(a[1]) - float(b[1]))


def plan_battery_flights(
    cfg,
    spots: List[Dict[str, Any]],
    *,
    start_xy: Tuple[float, float] = (0.0, 0.0),
    origin_lonlat: Optional[Tuple[float, float]] = None,
    num_batteries: Optional[int] = None,
) -> Dict[str, Any]:
    """Greedy priority-per-time-cost planner with nearest-neighbour routing per battery."""
    bcfg = cfg.section("battery_plan")
    usable_min = float(bcfg.get("usable_flight_minutes", 4.5))
    cruise_mps = max(0.5, float(bcfg.get("cruise_speed_mps", 4.0)))
    hover_s = float(bcfg.get("hover_seconds_per_spot", 18.0))
    grid_extra_s = float(bcfg.get("closeup_grid_extra_seconds", 12.0))
    reserve_pct = min(0.8, max(0.05, float(bcfg.get("return_reserve_pct", 0.30))))
    batteries = int(num_batteries if num_batteries is not None else bcfg.get("num_batteries", 2))
    alt_m = float(bcfg.get("altitude_m", 12.0))

    total_s = usable_min * 60.0
    budget_s = total_s * (1.0 - reserve_pct)

    remaining = [dict(s) for s in spots]
    flights: List[Dict[str, Any]] = []

    for b_idx in range(1, max(1, batteries) + 1):
        if not remaining:
            break
        cur_xy = (float(start_xy[0]), float(start_xy[1]))
        used_s = 0.0
        travel_m = 0.0
        order: List[Dict[str, Any]] = []

        while remaining:
            best_idx = None
            best_score = -1.0
            best_cost_s = 0.0
            best_step_m = 0.0

            for idx, sp in enumerate(remaining):
                sx = float(sp.get("x_m") or 0.0)
                sy = float(sp.get("y_m") or 0.0)
                step_m = _dist_m(cur_xy, (sx, sy))
                ret_m = _dist_m((sx, sy), start_xy)
                area_m2 = float(sp.get("area_m2") or 4.0)
                pos_err = float(sp.get("position_error_m") or 0.0)
                spot_r = math.sqrt(max(0.1, area_m2) / math.pi)
                extra = grid_extra_s if pos_err > spot_r else 0.0

                spot_time_s = (step_m / cruise_mps) + hover_s + extra
                return_time_s = ret_m / cruise_mps
                if used_s + spot_time_s + return_time_s > budget_s:
                    continue
                prio = max(0.01, float(sp.get("priority") or 0.1))
                efficiency = prio / max(1.0, spot_time_s)
                if efficiency > best_score:
                    best_score = efficiency
                    best_idx = idx
                    best_cost_s = spot_time_s
                    best_step_m = step_m

            if best_idx is None:
                break
            chosen = remaining.pop(best_idx)
            sx = float(chosen.get("x_m") or 0.0)
            sy = float(chosen.get("y_m") or 0.0)
            used_s += best_cost_s
            travel_m += best_step_m
            cur_xy = (sx, sy)
            order.append({
                "area_id": chosen.get("area_id"),
                "zone_id": chosen.get("zone_id"),
                "x_m": rnd(sx, 2),
                "y_m": rnd(sy, 2),
                "lonlat": chosen.get("centroid_lonlat"),
                "priority": chosen.get("priority"),
                "step_distance_m": rnd(best_step_m, 2),
                "step_time_s": rnd(best_cost_s, 1),
            })

        if order:
            ret_m = _dist_m(cur_xy, start_xy)
            travel_m += ret_m
            used_s += ret_m / cruise_mps
        margin_s = max(0.0, budget_s - used_s)
        flights.append({
            "battery": b_idx,
            "spots": order,
            "spot_count": len(order),
            "travel_distance_m": rnd(travel_m, 2),
            "estimated_time_s": rnd(used_s, 1),
            "budget_s": rnd(budget_s, 1),
            "margin_s": rnd(margin_s, 1),
        })

    pending = [
        {"area_id": sp.get("area_id"), "zone_id": sp.get("zone_id"), "priority": sp.get("priority")}
        for sp in remaining
    ]
    return {
        "status": "estimate",
        "warning": "ESTIMATE: usable flight time (4.5 min) is unmeasured with the real payload; plan is not flown or tested.",
        "assumptions": {
            "usable_flight_minutes": usable_min,
            "usable_flight_minutes_label": "ESTIMATE until measured with the real payload",
            "cruise_speed_mps": cruise_mps,
            "hover_seconds_per_spot": hover_s,
            "closeup_grid_extra_seconds": grid_extra_s,
            "return_reserve_pct": reserve_pct,
            "num_batteries": batteries,
            "altitude_m": alt_m,
        },
        "flights": flights,
        "pending_spots": pending,
        "pending_count": len(pending),
        "origin_lonlat": list(origin_lonlat) if origin_lonlat else None,
    }


def export_battery_files(plan: Dict[str, Any], run_dir: Path) -> Dict[str, str]:
    """Write flight_plan.json, flight_plan.csv, and Mission Planner .waypoints (not flown or tested)."""
    write_json(run_dir / "flight_plan.json", plan)

    csv_path = run_dir / "flight_plan.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["battery", "order", "area_id", "zone_id", "x_m", "y_m", "step_distance_m", "step_time_s", "priority"])
        for fl in plan.get("flights") or []:
            for idx, sp in enumerate(fl.get("spots") or [], start=1):
                w.writerow([fl["battery"], idx, sp.get("area_id"), sp.get("zone_id"), sp.get("x_m"), sp.get("y_m"),
                            sp.get("step_distance_m"), sp.get("step_time_s"), sp.get("priority")])

    # QGC WPL 110 Mission Planner waypoints (marked not flown or tested)
    wp_path = run_dir / "flight_plan.waypoints"
    alt = float((plan.get("assumptions") or {}).get("altitude_m", 12.0))
    orig = plan.get("origin_lonlat") or [0.0, 0.0]
    lines = ["QGC WPL 110", f"# AgriVyaan estimate only — NOT FLOWN OR TESTED"]
    seq = 0
    lines.append(f"{seq}\t1\t0\t16\t0\t0\t0\t0\t{orig[1]:.7f}\t{orig[0]:.7f}\t{alt:.1f}\t1")
    for fl in plan.get("flights") or []:
        for sp in fl.get("spots") or []:
            ll = sp.get("lonlat") or orig
            seq += 1
            lines.append(f"{seq}\t0\t3\t16\t{float((plan.get('assumptions') or {}).get('hover_seconds_per_spot', 18.0)):.1f}\t0\t0\t0\t{ll[1]:.7f}\t{ll[0]:.7f}\t{alt:.1f}\t1")
    wp_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "json": "flight_plan.json",
        "csv": "flight_plan.csv",
        "waypoints": "flight_plan.waypoints",
    }
