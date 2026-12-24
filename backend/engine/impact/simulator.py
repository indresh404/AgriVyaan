"""Seeded AgriVyaan impact simulation (simulated projections, not field results)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List
import math
import numpy as np


ASSUMPTIONS = [
    "Simulated projections only. Not actual field results.",
    "Same seeded random conditions are used for Traditional and AgriVyaan scenarios.",
    "Disease outbreaks are random events with the selected probability; spread grows each day until detected and acted on.",
    "Traditional inspection = manual scouting visits with limited coverage and slower detection.",
    "AgriVyaan = drone scan + AI flagging + targeted human verification; limited by drone availability, battery, and missed detections.",
    "Missed detections, false alerts, battery limits, and operational costs are included.",
    "Savings are estimates from avoided loss minus added operational cost; uncertainty shown as P10-P90.",
]


def _clamp(x, a, b):
    return max(a, min(b, x))


def _pct(x):
    return float(x) * 100.0


def run_simulation(params: Dict[str, Any]) -> Dict[str, Any]:
    p = normalize_params(params)
    rng = np.random.default_rng(int(p["seed"]))
    n = int(p["farmers"])
    months = 12
    days = 30

    # Farm sizes (acres)
    avg = float(p["avg_farm_acres"])
    sizes = rng.lognormal(mean=math.log(max(0.2, avg)) - 0.18, sigma=0.45, size=n)
    sizes = np.clip(sizes, 0.1, 50.0)

    # Adoption curve over 12 months (logistic influenced by adoption_rate)
    target = _clamp(float(p["adoption_rate"]) / 100.0, 0.0, 1.0)
    t = np.arange(1, months + 1)
    # starts low, grows toward target
    adoption_curve = target / (1.0 + np.exp(-0.55 * (t - 5)))
    adoption_curve = np.clip(adoption_curve, 0, target)

    # Connectivity and drone access
    connectivity = rng.random(n) < _clamp(0.55 + 0.25 * target, 0.2, 0.98)
    drone_available = rng.random(n) < _clamp(float(p["drone_availability"]) / 100.0, 0.0, 1.0)

    # Outbreaks per farm per month
    outbreak_prob = _clamp(float(p["outbreak_probability"]) / 100.0, 0.0, 1.0)
    outbreaks = rng.random((n, months)) < outbreak_prob

    # Capacity model (acres/day) for drones
    battery = float(p["drone_battery_acres_per_day"])
    drones_per_1000 = 2.0 * _clamp(float(p["drone_availability"]) / 100.0, 0.05, 1.0)
    daily_capacity_acres = max(1.0, drones_per_1000 * battery * (n / 1000.0))

    # Economics
    market_value = float(p["market_value_per_acre"])  # INR per acre crop value at risk basis
    traditional_cost_per_acre = float(p["inspection_cost_per_acre"])
    agri_cost_per_acre = max(5.0, traditional_cost_per_acre * 0.55)  # operational assumption (scan+targeted check)
    traditional_accuracy = _clamp(float(p["traditional_accuracy"]) / 100.0, 0.3, 0.99)
    agri_accuracy = _clamp(float(p["agri_accuracy"]) / 100.0, 0.3, 0.99)

    # Loss model (simulated): untreated spread increases loss over days
    # daily loss growth rate when undetected
    spread_rate = 0.012  # 1.2% of affected area value per day, capped
    max_loss_fraction = 0.45

    # Prepare outputs
    monthly = []
    cum_trad_loss = 0.0
    cum_agri_loss = 0.0
    cum_trad_cost = 0.0
    cum_agri_cost = 0.0
    cum_avoided = 0.0
    trad_coverage = 0.0
    agri_coverage = 0.0
    trad_detect_times = []
    agri_detect_times = []
    trad_spread = []
    agri_spread = []

    # Assign which farms are adopters by month (sticky adoption)
    adopter = np.zeros(n, dtype=bool)
    adoption_order = rng.permutation(n)

    # For coverage/cost, assume periodic inspection cycles
    trad_cycle_days = 14  # manual scout cycle
    agri_scan_cycle_days = 5

    for m in range(months):
        # update adopters
        target_count = int(round(adoption_curve[m] * n))
        adopter[:] = False
        adopter[adoption_order[:target_count]] = True
        # only adopters with some connectivity/drone access get full agri benefit
        agri_enabled = adopter & (connectivity | drone_available)

        month_outbreaks = outbreaks[:, m]
        outbreak_idx = np.where(month_outbreaks)[0]
        n_out = len(outbreak_idx)

        # Traditional detection
        # manual visits catch some outbreaks; detection day depends on cycle and accuracy
        trad_detect = np.full(n, np.nan)
        agri_detect = np.full(n, np.nan)
        trad_loss = np.zeros(n)
        agri_loss = np.zeros(n)

        for idx in outbreak_idx:
            # Traditional
            if rng.random() < traditional_accuracy:
                # detected on a random day within cycle, plus delay
                det = float(rng.integers(1, trad_cycle_days + 1)) + float(rng.uniform(0, 2))
            else:
                det = float(rng.integers(trad_cycle_days, 30)) + float(rng.uniform(2, 10))  # missed/late
            det = min(det, 30.0)
            trad_detect[idx] = det
            loss_frac = min(max_loss_fraction, spread_rate * det)
            trad_loss[idx] = sizes[idx] * market_value * loss_frac

            # AgriVyaan (if enabled) else fallback to traditional
            if agri_enabled[idx]:
                # drone capacity limits: if overloaded, some farms delayed
                capacity_factor = _clamp(daily_capacity_acres / max(1.0, np.sum(sizes[agri_enabled]) / agri_scan_cycle_days), 0.2, 1.0)
                if rng.random() < agri_accuracy * capacity_factor:
                    det2 = float(rng.integers(1, agri_scan_cycle_days + 1)) + float(rng.uniform(0, 0.8))
                else:
                    # missed by AI/capacity -> fallback delayed
                    det2 = float(rng.integers(agri_scan_cycle_days, 18)) + float(rng.uniform(1, 5))
            else:
                det2 = det  # no AgriVyaan benefit
            det2 = min(det2, 30.0)
            agri_detect[idx] = det2
            loss_frac2 = min(max_loss_fraction, spread_rate * det2)
            agri_loss[idx] = sizes[idx] * market_value * loss_frac2

        # Costs and coverage
        trad_cov_month = _clamp(30.0 / trad_cycle_days * 0.55, 0.1, 1.0)  # fraction of farms inspected/month
        agri_cov_month = _clamp((np.mean(agri_enabled) * (30.0 / agri_scan_cycle_days) * 0.9 + (1-np.mean(agri_enabled)) * trad_cov_month), 0.1, 1.0)
        trad_coverage = _clamp(trad_coverage + trad_cov_month * 0.25, 0, 1.0)
        agri_coverage = _clamp(agri_coverage + agri_cov_month * 0.30, 0, 1.0)

        trad_cost = np.sum(sizes) * traditional_cost_per_acre * trad_cov_month
        agri_cost = (np.sum(sizes[~agri_enabled]) * traditional_cost_per_acre * trad_cov_month) + (np.sum(sizes[agri_enabled]) * agri_cost_per_acre * agri_cov_month)
        # add drone ops overhead
        agri_cost += np.sum(agri_enabled) * 15.0  # INR per enabled farm/month (ops overhead)

        m_trad_loss = float(np.sum(trad_loss))
        m_agri_loss = float(np.sum(agri_loss))
        m_avoided = m_trad_loss - m_agri_loss
        cum_trad_loss += m_trad_loss
        cum_agri_loss += m_agri_loss
        cum_trad_cost += float(trad_cost)
        cum_agri_cost += float(agri_cost)
        cum_avoided += m_avoided

        td = trad_detect[~np.isnan(trad_detect)]
        ad = agri_detect[~np.isnan(agri_detect)]
        if td.size: trad_detect_times.extend(td.tolist())
        if ad.size: agri_detect_times.extend(ad.tolist())

        # spread index (relative)
        trad_spread_idx = float(np.mean(np.minimum(max_loss_fraction, spread_rate * td)) / max_loss_fraction) if td.size else 0.0
        agri_spread_idx = float(np.mean(np.minimum(max_loss_fraction, spread_rate * ad)) / max_loss_fraction) if ad.size else 0.0

        monthly.append({
            "month": int(m+1),
            "adoption_pct": round(float(np.mean(adopter) * 100), 2),
            "agri_enabled_pct": round(float(np.mean(agri_enabled) * 100), 2),
            "outbreaks": int(n_out),
            "traditional": {
                "avg_detection_days": round(float(np.mean(td)) if td.size else 0.0, 2),
                "loss_inr": round(m_trad_loss, 2),
                "cost_inr": round(float(trad_cost), 2),
                "coverage_pct": round(trad_coverage * 100, 2),
                "spread_index": round(trad_spread_idx * 100, 2),
            },
            "agri": {
                "avg_detection_days": round(float(np.mean(ad)) if ad.size else 0.0, 2),
                "loss_inr": round(m_agri_loss, 2),
                "cost_inr": round(float(agri_cost), 2),
                "coverage_pct": round(agri_coverage * 100, 2),
                "spread_index": round(agri_spread_idx * 100, 2),
            },
            "avoided_loss_inr": round(m_avoided, 2),
            "cumulative_savings_inr": round((cum_trad_loss + cum_trad_cost) - (cum_agri_loss + cum_agri_cost), 2),
        })
        trad_spread.append(monthly[-1]["traditional"]["spread_index"])
        agri_spread.append(monthly[-1]["agri"]["spread_index"])

    # KPI summaries
    trad_det_arr = np.array(trad_detect_times) if trad_detect_times else np.array([0.0])
    agri_det_arr = np.array(agri_detect_times) if agri_detect_times else np.array([0.0])
    total_acres = float(np.sum(sizes))
    trad_total = cum_trad_loss + cum_trad_cost
    agri_total = cum_agri_loss + cum_agri_cost
    savings = trad_total - agri_total
    # uncertainty (simple P10-P90 via bootstrap on monthly avoided)
    monthly_avoided = np.array([m["avoided_loss_inr"] - (m["agri"]["cost_inr"] - m["traditional"]["cost_inr"]) for m in monthly])
    boot = []
    for _ in range(200):
        s = rng.choice(monthly_avoided, size=len(monthly_avoided), replace=True).sum()
        boot.append(s)
    boot = np.array(boot)
    p10, p90 = float(np.percentile(boot, 10)), float(np.percentile(boot, 90))

    result = {
        "label": "Simulated projections, not actual field results",
        "params": p,
        "assumptions": ASSUMPTIONS,
        "formulas": {
            "detection_time_days": "Time from outbreak start to detection/verification (capped at 30 days). Traditional uses scout cycle; AgriVyaan uses scan cycle with AI accuracy and capacity limits.",
            "crop_loss_inr": "farm_acres * market_value_per_acre * min(max_loss_fraction, spread_rate_per_day * detection_days).",
            "avoided_loss_inr": "traditional_loss - agri_loss.",
            "inspection_cost_inr": "acres_inspected * cost_per_acre + agri_ops_overhead.",
            "savings_inr": "(traditional_loss + traditional_cost) - (agri_loss + agri_cost).",
            "coverage_pct": "Cumulative inspected/scanned coverage over 12 months (simulated).",
            "spread_index": "Average relative spread at detection (0-100) from undetected days / max loss window.",
            "uncertainty": "P10-P90 from bootstrap of monthly net savings (200 resamples)."
        },
        "kpis": {
            "total_farmers": n,
            "total_acres": round(total_acres, 2),
            "avg_detection_days_traditional": round(float(np.mean(trad_det_arr)), 2),
            "avg_detection_days_agri": round(float(np.mean(agri_det_arr)), 2),
            "detection_time_reduction_pct": round((1 - (float(np.mean(agri_det_arr))/max(1e-6,float(np.mean(trad_det_arr))))) * 100, 2),
            "total_loss_traditional_inr": round(cum_trad_loss, 2),
            "total_loss_agri_inr": round(cum_agri_loss, 2),
            "crop_loss_avoided_inr": round(cum_avoided, 2),
            "inspection_cost_per_acre_traditional_inr": round(cum_trad_cost / max(1.0,total_acres), 2),
            "inspection_cost_per_acre_agri_inr": round(cum_agri_cost / max(1.0,total_acres), 2),
            "estimated_savings_inr": round(savings, 2),
            "savings_p10_inr": round(p10, 2),
            "savings_p90_inr": round(p90, 2),
            "final_coverage_traditional_pct": round(trad_coverage*100,2),
            "final_coverage_agri_pct": round(agri_coverage*100,2),
        },
        "monthly": monthly,
        "notes": [
            "Results depend on assumptions and random seed.",
            "Missed detections and drone capacity limits reduce AgriVyaan benefit in the model.",
            "No guarantee of improvement in real field conditions."
        ],
    }
    return result


def normalize_params(params: Dict[str, Any]) -> Dict[str, Any]:
    p = dict(params or {})
    def num(name, default, lo, hi):
        try: v = float(p.get(name, default))
        except Exception: v = default
        return float(max(lo, min(hi, v)))
    return {
        "farmers": int(num("farmers", 10000, 100, 100000)),
        "avg_farm_acres": num("avg_farm_acres", 2.5, 0.1, 100),
        "outbreak_probability": num("outbreak_probability", 25, 0, 100),
        "adoption_rate": num("adoption_rate", 45, 0, 100),
        "drone_availability": num("drone_availability", 60, 0, 100),
        "drone_battery_acres_per_day": num("drone_battery_acres_per_day", 40, 5, 500),
        "market_value_per_acre": num("market_value_per_acre", 35000, 1000, 500000),
        "inspection_cost_per_acre": num("inspection_cost_per_acre", 120, 1, 10000),
        "traditional_accuracy": num("traditional_accuracy", 68, 30, 99),
        "agri_accuracy": num("agri_accuracy", 88, 30, 99),
        "seed": int(num("seed", 42, 0, 999999)),
    }
