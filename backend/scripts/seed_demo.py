"""Seed demo data for AgriVyaan.

Creates 3 demo fields, scans, a verified finding and a neighbour alert.
All records are flagged is_demo=true.

Usage:
  cd backend
  python scripts/seed_demo.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.db import DB  # noqa: E402
from app.security import hash_pin  # noqa: E402


def main():
    db = DB()
    # Demo farmer
    farmer = {
        "name": "Demo Farmer",
        "phone_no": "9999900001",
        "pin_hash": hash_pin("1234"),
        "role": "farmer",
        "language": "mr",
        "village": "Demo Village",
        "district": "Pune",
        "state": "Maharashtra",
    }
    # upsert-like: check existing
    existing = db.table("users").select("fid").eq("phone_no", farmer["phone_no"]).limit(1).execute()
    if existing.data:
        fid = existing.data[0]["fid"]
        print("Demo farmer exists:", fid)
    else:
        res = db.table("users").insert(farmer).execute()
        fid = res.data[0]["fid"]
        print("Created demo farmer:", fid)

    fields = [
        {"fid": fid, "name": "Demo Field A", "lat": 18.5204, "long": 73.8567, "area_ha": 0.8, "crop_type": "potato", "variety": "Kufri Jyoti", "planting_date": "2026-11-01", "h3_index": "882836c2d1fffff"},
        {"fid": fid, "name": "Demo Field B", "lat": 18.5304, "long": 73.8667, "area_ha": 1.2, "crop_type": "potato", "variety": "Kufri Pukhraj", "planting_date": "2026-11-10", "h3_index": "882836c2d3fffff"},
        {"fid": fid, "name": "Demo Field C", "lat": 18.5404, "long": 73.8767, "area_ha": 0.5, "crop_type": "potato", "variety": "Kufri Jyoti", "planting_date": "2026-11-15", "h3_index": "882836c2d5fffff"},
    ]
    field_ids = []
    for f in fields:
        res = db.table("fields").insert(f).execute()
        field_ids.append(res.data[0]["fieldid"])
        print("Created field:", res.data[0]["fieldid"], f["name"])

    # Demo scan for field A
    scan = {
        "fieldid": field_ids[0],
        "fid": fid,
        "stage": 1,
        "status": "processed",
        "image_count": 12,
        "rejected_blur_count": 1,
        "summary": {
            "is_demo": True,
            "accepted_images": 11,
            "rejected_blur_count": 1,
            "missing_gps_count": 0,
            "zone_priorities": [
                {"zone_id": "r1_c2", "priority": 0.78, "band": "escalate", "why": ["unusual crop signal", "got worse since last scan", "weather risk"], "components": {"anomaly": 0.82, "change": 0.6, "weather_risk": 0.7, "stage_risk": 0.8, "neighbour_alert": 0.4, "days_since_checked_norm": 0.5}},
                {"zone_id": "r1_c3", "priority": 0.42, "band": "review", "why": ["unusual crop signal", "crop stage sensitivity", "not checked recently"], "components": {"anomaly": 0.45, "change": 0.1, "weather_risk": 0.7, "stage_risk": 0.8, "neighbour_alert": 0.4, "days_since_checked_norm": 0.5}},
            ],
            "note": "DEMO DATA - not from a real scan."
        },
        "model_version": "demo",
    }
    scan_res = db.table("scans").insert(scan).execute()
    scan_id = scan_res.data[0]["scan_id"]
    print("Created demo scan:", scan_id)

    # Verified finding (stored as crop_memory)
    finding = {
        "fieldid": field_ids[0],
        "fid": fid,
        "event_type": "finding",
        "payload": {
            "is_demo": True,
            "scan_id": str(scan_id),
            "zone_id": "r1_c2",
            "label": "possible blight pattern",
            "status": "verified",
            "verification": {"decision": "accept", "reason": "demo verification", "verified_by": "demo-operator", "verified_at": "2026-12-20T00:00:00Z"},
        },
    }
    db.table("crop_memory").insert(finding).execute()
    print("Created demo verified finding")

    # Neighbour alert (anonymised verification in nearby field)
    neighbour = {
        "fieldid": field_ids[1],
        "fid": fid,
        "event_type": "verification",
        "payload": {"is_demo": True, "decision": "accept", "note": "Anonymised nearby verified report (demo)"},
    }
    db.table("crop_memory").insert(neighbour).execute()
    print("Created demo neighbour alert")

    print("Seed complete. All demo records marked is_demo=true where applicable.")


if __name__ == "__main__":
    main()
