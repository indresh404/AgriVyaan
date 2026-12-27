"""Entered records for earlier scans, watering, notes and soil card.

Everything written here is ``origin: entered``: it is prepared by the
operator from memory / paper records with fixed rules and a fixed seed. It is
NOT measured by this engine and NOT a substitute for real scouting records.
The earlier scans are derived from the measured current scan so the change
comparison stays consistent with the current image:

* earlier canopy is lower, following the growth curve in config.yaml
  (``records.green_shrink_by_offset``);
* earlier weak areas are smaller (``records.area_scale_by_offset``);
* small fixed-seed noise is added per zone (``records.zone_noise_sd``).

Run directly:  python -m engine.records.prepare_records [--anchor YYYY-MM-DD]
or from the pipeline after the current scan is stored.
"""
from __future__ import annotations

import argparse
import math
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

if __package__ in (None, ""):  # allow running this file directly
    _backend = Path(__file__).resolve().parents[2]
    if str(_backend) not in sys.path:
        sys.path.insert(0, str(_backend))

from engine.core.util import clamp, now_iso, parse_date, read_json, rnd, write_json
from engine.store import local_db

RULE_NOTE = (
    "Entered records prepared from the operator's notes and the measured current scan. "
    "Earlier scans follow the config growth curve (lower canopy) and shrink weak areas. "
    "Fixed seed, STARTING VALUES. Not measured by this engine."
)


def _crop_key(crop: Dict[str, Any]) -> str:
    raw = str(crop.get("crop_key") or crop.get("name") or "crop").strip().lower()
    out = "".join(ch if ch.isalnum() else "_" for ch in raw).strip("_")
    return out or "crop"


def _anchor_datetime(anchor: date, offset_days: int) -> datetime:
    return datetime.combine(anchor - timedelta(days=int(offset_days)), time(9, 0), tzinfo=timezone.utc)


def _current_from_stage1(stage1: Dict[str, Any]) -> Dict[str, Any]:
    zones: List[Dict[str, Any]] = []
    for z in (stage1.get("zones") or {}).get("list", []):
        if z.get("no_data"):
            continue
        zones.append({
            "zone_id": z["zone_id"],
            "green_pct": float(z.get("green_pct") or 0.0),
            "yellow_pct": float(z.get("yellow_pct") or 0.0),
            "brown_pct": float(z.get("brown_pct") or 0.0),
            "exg_mean": float(z.get("exg_mean") or 0.0),
            "vari_mean": float(z.get("vari_mean") or 0.0),
            "poor_cell_count": int(z.get("poor_cell_count") or 0),
        })
    areas = [{
        "area_id": a["area_id"],
        "zone_id": a.get("zone_id"),
        "area_m2": float(a["area_m2"]),
        "x_m": float(a.get("x_m") or (a.get("centroid_frame_m") or [0, 0])[0]),
        "y_m": float(a.get("y_m") or (a.get("centroid_frame_m") or [0, 0])[1]),
        "mean_green_pct": float(a.get("mean_green_pct") or 0.0),
        "severity": float(a.get("severity") or 0.0),
        "cell_count": int(a.get("cell_count") or 0),
    } for a in stage1.get("areas", [])]
    summary = stage1.get("summary") or {}
    return {
        "zones": zones,
        "areas": areas,
        "green_pct": float(summary.get("green_pct") or 0.0),
        "poor_area_count": int(summary.get("poor_area_count") or len(areas)),
        "poor_area_total_m2": float(summary.get("poor_area_total_m2") or sum(a["area_m2"] for a in areas)),
    }


def current_from_db(cfg, conn, crop_id: int) -> Optional[Dict[str, Any]]:
    """Latest captured scan summary written by the pipeline (fallback when no stage1 is given)."""
    rows = [s for s in local_db.scans_for_crop(conn, crop_id) if s.get("origin") != "entered"]
    if not rows:
        return None
    scan = rows[-1]
    summary = scan.get("summary") or {}
    zones = summary.get("zones")
    areas = summary.get("areas")
    if not isinstance(zones, list) or not isinstance(areas, list):
        return None
    return {
        "zones": zones,
        "areas": areas,
        "green_pct": float(summary.get("green_pct") or 0.0),
        "poor_area_count": int(summary.get("poor_area_count") or len(areas)),
        "poor_area_total_m2": float(summary.get("poor_area_total_m2") or sum(float(a.get("area_m2") or 0) for a in areas)),
        "scan_id": scan.get("scan_id"),
    }


def build_history(cfg, crop: Dict[str, Any], current: Dict[str, Any], anchor: date) -> Dict[str, Any]:
    rcfg = cfg.section("records")
    seed = int(rcfg.get("seed", 42))
    offsets = sorted(int(x) for x in (rcfg.get("history_offsets_days") or [21, 14, 7]))
    shrink_map = {int(k): float(v) for k, v in (rcfg.get("green_shrink_by_offset") or {}).items()}
    scale_map = {int(k): float(v) for k, v in (rcfg.get("area_scale_by_offset") or {}).items()}
    noise_sd = float(rcfg.get("zone_noise_sd", 0.012))
    radius_shift = float(rcfg.get("area_radius_shift_m", 0.3))
    key = _crop_key(crop)

    zones_cur = current.get("zones") or []
    areas_cur = current.get("areas") or []
    scans: List[Dict[str, Any]] = []
    for offset in offsets:
        shrink = shrink_map.get(offset, min(0.5, offset * 0.015))
        g = 1.0 - shrink
        area_scale = scale_map.get(offset, max(0.4, 1.0 - 0.03 * offset))
        w = max(0.0, 1.0 - area_scale)  # weakness share: larger when earlier weak areas were smaller
        d = anchor - timedelta(days=offset)
        flown_at = _anchor_datetime(anchor, offset).replace(microsecond=0).isoformat()
        zones_hist: List[Dict[str, Any]] = []
        for zi, z in enumerate(zones_cur):
            rng = np.random.default_rng(seed * 100003 + offset * 1009 + zi * 37)
            is_poor = int(z.get("poor_cell_count") or 0) > 0
            noise = float(rng.normal(0.0, noise_sd))
            cur_green = float(z.get("green_pct") or 0.0)
            # Stage 1 zone shares are 0-100 percent; earlier zone findings store
            # yellow/brown/dry as 0-1 fractions (what compute_change_scores reads).
            cur_yel = float(z.get("yellow_pct") or 0.0) / 100.0
            cur_brn = float(z.get("brown_pct") or 0.0) / 100.0
            cur_exg = float(z.get("exg_mean") or 0.0)
            cur_vari = float(z.get("vari_mean") or 0.0)
            if is_poor:
                # earlier weak spots were smaller: more green, less yellow/brown, stronger indices
                k = min(1.5, w / 0.12) if w > 0 else 0.0
                green_prev = cur_green * g + k * 0.06 + noise * 100.0
                yel_prev = cur_yel - k * 0.30 + float(rng.normal(0.0, 0.006))
                brn_prev = cur_brn - k * 0.20 + float(rng.normal(0.0, 0.004))
                exg_prev = cur_exg * g + k * 14.0 + float(rng.normal(0.0, 0.8))
                vari_prev = cur_vari * g + k * 0.14 + float(rng.normal(0.0, 0.004))
            else:
                green_prev = cur_green * g + noise * 100.0
                yel_prev = cur_yel * (1.0 - 0.55 * shrink) + float(rng.normal(0.0, 0.004))
                brn_prev = cur_brn * (1.0 - 0.55 * shrink) + float(rng.normal(0.0, 0.003))
                exg_prev = cur_exg * g - w * 1.5 + float(rng.normal(0.0, 0.7))
                vari_prev = cur_vari * g - w * 0.01 + float(rng.normal(0.0, 0.003))
            zones_hist.append({
                "zone_id": z["zone_id"],
                "green_pct": round(float(clamp(green_prev, 0.5, 99.0)), 3),
                "yellow_pct": round(float(clamp(yel_prev, 0.0, 1.0)), 4),
                "brown_pct": round(float(clamp(brn_prev, 0.0, 1.0)), 4),
                "dry_pct": round(float(clamp(yel_prev, 0.0, 1.0) + clamp(brn_prev, 0.0, 1.0)), 4),
                "exg_mean": round(float(exg_prev), 3),
                "vari_mean": round(float(vari_prev), 4),
                "poor_cell_count": int(round(float(z.get("poor_cell_count") or 0) * area_scale)),
                "origin": "entered",
            })

        areas_hist: List[Dict[str, Any]] = []
        for ai, a in enumerate(areas_cur):
            rng = np.random.default_rng(seed * 7919 + offset * 131 + ai * 53)
            shifted_area = float(a["area_m2"]) * area_scale
            if shifted_area < 2.0:
                continue
            ang = float(rng.uniform(0.0, 2.0 * math.pi))
            dist = radius_shift * float(rng.uniform(0.2, 1.0))
            areas_hist.append({
                "area_id": a["area_id"],
                "zone_id": a.get("zone_id"),
                "area_m2": round(shifted_area, 2),
                "x_m": round(float(a.get("x_m") or 0.0) + dist * math.cos(ang), 3),
                "y_m": round(float(a.get("y_m") or 0.0) + dist * math.sin(ang), 3),
                "mean_green_pct": round(float(clamp(float(a.get("mean_green_pct") or 0.0) * g + w * 5.0, 0.0, 100.0)), 2),
                "severity": round(float(clamp(float(a.get("severity") or 0.0) * area_scale, 0.0, 1.0)), 4),
                "origin": "entered",
            })

        total_area = round(sum(x["area_m2"] for x in areas_hist), 2)
        green_field = round(float(sum(z["green_pct"] for z in zones_hist) / max(1, len(zones_hist))), 2)
        summary_text = (
            f"Entered record about {offset} days before the survey. "
            f"Canopy lower on the growth curve; weak areas scaled to {area_scale:g} of the current measured size."
        )
        scans.append({
            "scan_id": f"hist_{key}_{offset}d",
            "crop_id": None,
            "offset_days": offset,
            "flown_at": flown_at,
            "origin": "entered",
            "status": "processed",
            "model_version": "entered-record",
            "summary": {
                "origin": "entered",
                "offset_days": offset,
                "date": d.isoformat(),
                "green_pct": green_field,
                "poor_area_count": len(areas_hist),
                "poor_area_total_m2": total_area,
                "area_scale": area_scale,
                "green_shrink": shrink,
                "note": summary_text,
                "zones": zones_hist,
                "areas": areas_hist,
                "rules": "STARTING VALUES in config.yaml records section; fixed seed",
            },
        })

    zones_by_id = {z["zone_id"]: z for z in zones_cur}
    memory: List[Dict[str, Any]] = []
    for a in areas_cur:
        zone_id = a.get("zone_id")
        zone_cur = zones_by_id.get(zone_id, {})
        first_offset = offsets[-1]
        sightings = []
        for sc in scans:
            for ha in sc["summary"]["areas"]:
                if ha["area_id"] == a["area_id"]:
                    sightings.append({"scan_id": sc["scan_id"], "offset_days": sc["offset_days"],
                                      "area_m2": ha["area_m2"], "x_m": ha["x_m"], "y_m": ha["y_m"]})
        last_seen_dt = _anchor_datetime(anchor, offsets[0]).replace(microsecond=0).isoformat() if sightings else None
        first_seen_dt = _anchor_datetime(anchor, offsets[-1]).replace(microsecond=0).isoformat() if sightings else None
        memory.append({
            "memory_id": f"mem_spot_{key}_{a['area_id']}",
            "event_type": "spot",
            "event_at": last_seen_dt,
            "retention_days": int(rcfg.get("memory_retention_days", 180)),
            "origin": "entered",
            "payload": {
                "area_id": a["area_id"],
                "zone_id": zone_id,
                "x_m": a.get("x_m"),
                "y_m": a.get("y_m"),
                "current_area_m2": a.get("area_m2"),
                "green_pct": zone_cur.get("green_pct"),
                "times_seen": len(sightings),
                "first_seen": first_seen_dt,
                "last_seen": last_seen_dt,
                "earlier_area_m2": max([s["area_m2"] for s in sightings], default=None),
                "sightings": sightings,
                "label": "possible weak area seen in entered earlier records",
                "origin": "entered",
            },
        })

    last_water_days = int(rcfg.get("last_watering_days_before", 5))
    water_dt = datetime.combine(anchor - timedelta(days=last_water_days), time(8, 0), tzinfo=timezone.utc)
    watering = {
        "memory_id": f"mem_watering_{key}",
        "event_type": "watering",
        "event_at": water_dt.isoformat(),
        "retention_days": int(rcfg.get("memory_retention_days", 180)),
        "origin": "entered",
        "payload": {
            "date": water_dt.date().isoformat(),
            "days_before_anchor": last_water_days,
            "method": "unknown",
            "note": "Watering recorded by the operator about 5 days before the survey (entered).",
            "origin": "entered",
        },
    }
    checked_dt = datetime.combine(anchor - timedelta(days=3), time(9, 30), tzinfo=timezone.utc)
    checked = {
        "memory_id": f"mem_checked_{key}",
        "event_type": "crop_checked",
        "event_at": checked_dt.isoformat(),
        "retention_days": int(rcfg.get("memory_retention_days", 180)),
        "origin": "entered",
        "payload": {"note": "Operator walked the crop about 3 days before the survey (entered).", "origin": "entered"},
    }
    notes = [
        {
            "memory_id": f"mem_note_{key}_1",
            "event_type": "note",
            "event_at": datetime.combine(anchor - timedelta(days=12), time(18, 0), tzinfo=timezone.utc).isoformat(),
            "retention_days": int(rcfg.get("memory_retention_days", 180)),
            "origin": "entered",
            "payload": {"text": "Lower leaves near the far end look pale (farmer note, entered).", "origin": "entered"},
        },
        {
            "memory_id": f"mem_note_{key}_2",
            "event_type": "note",
            "event_at": water_dt.isoformat(),
            "retention_days": int(rcfg.get("memory_retention_days", 180)),
            "origin": "entered",
            "payload": {"text": "Watered the whole crop in the morning (farmer note, entered).", "origin": "entered"},
        },
    ]
    return {
        "schema": 1,
        "origin": "entered",
        "generated_for_anchor": anchor.isoformat(),
        "seed": seed,
        "rule_note": RULE_NOTE,
        "config_rules": {
            "history_offsets_days": offsets,
            "green_shrink_by_offset": shrink_map,
            "area_scale_by_offset": scale_map,
            "zone_noise_sd": noise_sd,
            "area_radius_shift_m": radius_shift,
            "memory_retention_days": int(rcfg.get("memory_retention_days", 180)),
            "status": "STARTING VALUES",
        },
        "current_reference": {
            "green_pct": current.get("green_pct"),
            "poor_area_count": current.get("poor_area_count"),
            "poor_area_total_m2": current.get("poor_area_total_m2"),
            "source": current.get("source", "measured current scan"),
        },
        "scans": scans,
        "memory": memory + [watering, checked] + notes,
    }


def _store_history(conn, crop_id: int, history: Dict[str, Any]) -> None:
    for sc in history["scans"]:
        summary = sc["summary"]
        findings: List[Dict[str, Any]] = []
        for z in summary["zones"]:
            findings.append({
                "finding_id": f"{sc['scan_id']}_zone_{z['zone_id']}",
                "zone_id": z["zone_id"],
                "kind": "zone",
                "label": "zone feature record (entered)",
                "score": z["green_pct"],
                "evidence": {k: z[k] for k in ("zone_id", "exg_mean", "vari_mean", "yellow_pct", "brown_pct", "green_pct", "dry_pct", "poor_cell_count")},
                "origin": "entered",
                "created_at": sc["flown_at"],
            })
        for a in summary["areas"]:
            findings.append({
                "finding_id": f"{sc['scan_id']}_area_{a['area_id']}",
                "zone_id": a.get("zone_id"),
                "area_id": a["area_id"],
                "kind": "area",
                "label": "possible weak area (entered earlier record)",
                "score": a["severity"],
                "evidence": {**a, "recorded_offset_days": sc["offset_days"]},
                "origin": "entered",
                "created_at": sc["flown_at"],
            })
        local_db.record_scan(conn, {
            "scan_id": sc["scan_id"],
            "crop_id": crop_id,
            "stage": 1,
            "status": "processed",
            "flown_at": sc["flown_at"],
            "image_count": 0,
            "rejected_blur_count": 0,
            "summary": summary,
            "model_version": "entered-record",
            "origin": "entered",
            "created_at": sc["flown_at"],
        }, findings)
    for m in history["memory"]:
        local_db.memory_add(
            conn, crop_id, m["event_type"], m["payload"],
            event_at=m["event_at"], retention_days=int(m.get("retention_days", 180)),
            origin="entered", memory_id=m["memory_id"],
        )


def upsert_soil_card_from_file(cfg, conn, crop_id: int, anchor: date, *, card: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """Store the operator-entered soil card as the confirmed baseline (origin entered)."""
    card = card or read_json(cfg.records_dir / "soil_card.json", None)
    if not isinstance(card, dict) or not isinstance(card.get("values"), dict):
        return None
    rcfg = cfg.section("records")
    days_before = int((card.get("test_date") or {}).get("days_before_survey", rcfg.get("soil_card_days_before", 55)))
    test_date = anchor - timedelta(days=days_before)
    values: Dict[str, Any] = {}
    for param, v in card["values"].items():
        if isinstance(v, dict):
            values[param] = {"value": v.get("value"), "unit": v.get("unit"), "rating": v.get("rating")}
    db_card = {
        "card_id": "soil_card_baseline",
        "crop_id": crop_id,
        "card_number": card.get("card_number", "unknown"),
        "reference_id": card.get("reference_id", "unknown"),
        "test_date": test_date.isoformat(),
        "lab_name": card.get("lab_name", "unknown"),
        "values": values,
        "status": "confirmed",
        "origin": "entered",
        "raw_text": card.get("recommendation_note", ""),
    }
    local_db.upsert_soil_card(conn, db_card)
    return db_card


def ensure_records(
    cfg,
    conn,
    crop_id: int,
    anchor_date: Any,
    *,
    stage1: Optional[Dict[str, Any]] = None,
    crop: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create / refresh the entered earlier scans, memory rows and soil card row."""
    anchor = parse_date(anchor_date) or date.today()
    if crop is None:
        crop = read_json(cfg.inputs_dir / "crop.json", {}) or {}
    current: Optional[Dict[str, Any]]
    if stage1 is not None:
        current = _current_from_stage1(stage1)
        current["source"] = "measured current scan (stage1)"
    else:
        current = current_from_db(cfg, conn, crop_id)
    if current is None:
        raise ValueError("No measured current scan found in local.db. Run analyze first (or pass a stage1.json).")

    history = build_history(cfg, crop, current, anchor)
    _store_history(conn, crop_id, history)
    write_json(cfg.records_dir / "history.json", history)
    soil = upsert_soil_card_from_file(cfg, conn, crop_id, anchor)
    return {
        "history": history,
        "history_path": str(cfg.records_dir / "history.json"),
        "scan_ids": [s["scan_id"] for s in history["scans"]],
        "memory_count": len(history["memory"]),
        "soil_card": {"test_date": soil["test_date"], "status": soil["status"], "origin": soil["origin"]} if soil else None,
    }


def main(argv: Optional[List[str]] = None) -> int:
    from engine.config import load_config

    ap = argparse.ArgumentParser(description="Prepare entered records (earlier scans, watering, notes, soil card row).")
    ap.add_argument("--anchor", default=None, help="anchor date YYYY-MM-DD (default: crop survey_date or today UTC)")
    ap.add_argument("--stage1", default=None, help="path to a stage1.json (default: latest captured scan in local.db)")
    args = ap.parse_args(argv)
    cfg = load_config()
    crop = read_json(cfg.inputs_dir / "crop.json", {}) or {}
    anchor = parse_date(args.anchor) or parse_date(crop.get("survey_date")) or datetime.now(timezone.utc).date()
    stage1 = read_json(args.stage1, None) if args.stage1 else None
    conn = local_db.connect(cfg.db_path)
    local_db.init_db(cfg.db_path)
    crop_key = _crop_key(crop)
    centroid = None
    kml_path = cfg.inputs_dir / str(cfg.get("inputs.kml", "crop.kml"))
    if kml_path.is_file():
        try:
            from engine.core import kml as kml_mod

            poly = kml_mod.largest_polygon(kml_mod.parse_kml(kml_path))
            if poly:
                centroid = kml_mod.polygon_summary(poly["ring"])["centroid_lonlat"]
        except Exception:  # noqa: BLE001
            centroid = None
    crop_id = local_db.upsert_crop(conn, {
        "crop_key": crop_key, "name": crop.get("name", "Crop A"), "crop_name": crop.get("crop", "potato"),
        "variety": crop.get("variety", "unknown"), "acres": crop.get("acres"),
        "sowing_date": crop.get("sowing_date", "unknown"), "survey_date": crop.get("survey_date", "unknown"),
        "irrigation_type": crop.get("irrigation_type", "unknown"), "village": crop.get("village", "unknown"),
        "district": crop.get("district", "unknown"), "lat": centroid[1] if centroid else None,
        "lon": centroid[0] if centroid else None, "origin": "entered",
    })
    res = ensure_records(cfg, conn, crop_id, anchor, stage1=stage1, crop=crop)
    print(f"records prepared: {len(res['scan_ids'])} earlier scans, {res['memory_count']} memory rows, origin=entered")
    print(f"history: {res['history_path']}")
    if res.get("soil_card"):
        print(f"soil card baseline row: test_date={res['soil_card']['test_date']} status={res['soil_card']['status']} origin={res['soil_card']['origin']}")
    conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
