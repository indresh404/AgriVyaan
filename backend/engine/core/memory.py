"""Digital field memory (measured vs entered), colour normalisation, and flight matching."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from .util import now_iso, rnd
from ..store import local_db


def normalise_brightness(
    cur_bgr: np.ndarray,
    ref_bgr: np.ndarray,
    *,
    ref_mask: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, Dict[str, Any]]:
    """Normalise LAB L brightness of cur_bgr to match ref_bgr using a reference region.

    If ref_mask is None, uses bright neutral pixels (L > 100, low saturation) as
    an approximate road/grey-card reference. Reports the residual difference.
    """
    cur_lab = cv2.cvtColor(cur_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    ref_lab = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

    if ref_mask is not None and int(np.count_nonzero(ref_mask)) >= 50:
        cur_m = float(np.median(cur_lab[..., 0][ref_mask]))
        ref_m = float(np.median(ref_lab[..., 0][ref_mask]))
        source = "explicit reference region"
    else:
        cur_hsv = cv2.cvtColor(cur_bgr, cv2.COLOR_BGR2HSV)
        ref_hsv = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2HSV)
        cm = (cur_hsv[..., 1] < 45) & (cur_hsv[..., 2] > 90)
        rm = (ref_hsv[..., 1] < 45) & (ref_hsv[..., 2] > 90)
        cur_m = float(np.median(cur_lab[..., 0][cm])) if np.count_nonzero(cm) >= 50 else float(np.median(cur_lab[..., 0]))
        ref_m = float(np.median(ref_lab[..., 0][rm])) if np.count_nonzero(rm) >= 50 else float(np.median(ref_lab[..., 0]))
        source = "low-saturation neutral pixels"

    shift = ref_m - cur_m
    norm_lab = cur_lab.copy()
    norm_lab[..., 0] = np.clip(norm_lab[..., 0] + shift, 0.0, 255.0)
    out_bgr = cv2.cvtColor(norm_lab.astype(np.uint8), cv2.COLOR_LAB2BGR)
    after_m = float(np.median(norm_lab[..., 0][ref_mask])) if (ref_mask is not None and int(np.count_nonzero(ref_mask)) >= 50) else float(np.median(norm_lab[..., 0]))
    residual = abs(ref_m - after_m)
    return out_bgr, {
        "applied": True,
        "source": source,
        "before_median_L": rnd(cur_m, 2),
        "target_median_L": rnd(ref_m, 2),
        "shift_L": rnd(shift, 2),
        "residual_L": rnd(residual, 2),
    }


def can_compare_flights(cur_georef_mode: str, prev_scan: Optional[Dict[str, Any]], colour_norm: Optional[Dict[str, Any]]) -> Tuple[bool, str]:
    """Flight matching rule: compare two measured scans only with accepted corners and colour normalisation."""
    if prev_scan is None or prev_scan.get("origin") != "captured":
        return False, "Fly the same crop again to see change (fewer than two measured scans)."
    if cur_georef_mode != "corner_homography":
        return False, "Scans cannot be compared reliably: corner matching (corners.json) is not accepted on the current scan."
    prev_summary = prev_scan.get("summary") or {}
    if prev_summary.get("georef_mode") and prev_summary.get("georef_mode") != "corner_homography":
        return False, "Scans cannot be compared reliably: corner matching was not accepted on the previous scan."
    if not (colour_norm or {}).get("applied"):
        return False, "Scans cannot be compared reliably: colour normalisation did not run."
    return True, "Measured scans matched by corner homography and brightness normalisation."


def update_spot_memory_from_measured_scan(
    conn: sqlite3.Connection,
    crop_id: int,
    *,
    scan_id: str,
    flown_at: str,
    flagged_zones: List[str],
    retention_days: int = 180,
) -> Dict[str, Any]:
    """Increment times_seen only from measured (origin: captured) scans; mark recovered spots."""
    existing = [
        m for m in local_db.memory_list(conn, crop_id, event_type="zone_spot", at=flown_at)
        if m.get("origin") == "captured"
    ]
    by_zone = {str(m.get("zone_id") or (m.get("payload") or {}).get("zone_id")): m for m in existing}
    flagged_set = set(flagged_zones)
    recovered: List[str] = []

    for zid in flagged_set:
        prev = by_zone.get(zid)
        if prev:
            times = int(prev.get("times_seen") or 1) + 1
            first_at = prev.get("first_seen_at") or prev.get("event_at") or flown_at
            conn.execute(
                """UPDATE crop_memory SET times_seen=?, last_seen_at=?, resolved_at=NULL, event_at=?,
                   payload=? WHERE memory_id=?""",
                (times, flown_at, flown_at, f'{{"zone_id":"{zid}","scan_id":"{scan_id}"}}', prev["memory_id"]),
            )
        else:
            mid = local_db.memory_add(
                conn, crop_id, "zone_spot", {"zone_id": zid, "scan_id": scan_id},
                event_at=flown_at, retention_days=retention_days, origin="captured",
            )
            conn.execute(
                "UPDATE crop_memory SET memory_type='zone_spot', zone_id=?, label='weak_zone', times_seen=1, first_seen_at=?, last_seen_at=?, source='engine' WHERE memory_id=?",
                (zid, flown_at, flown_at, mid),
            )

    for zid, prev in by_zone.items():
        if zid and zid not in flagged_set and not prev.get("resolved_at"):
            conn.execute("UPDATE crop_memory SET resolved_at=? WHERE memory_id=?", (flown_at, prev["memory_id"]))
            recovered.append(zid)

    conn.commit()
    return {"flagged_zones": sorted(flagged_set), "recovered_zones": sorted(recovered)}


def build_memory_view(conn: sqlite3.Connection, crop_id: int, *, at: Optional[str] = None) -> Dict[str, Any]:
    """Build measured-vs-entered memory summary and green-cover series across measured scans."""
    scans = local_db.scans_for_crop(conn, crop_id)
    measured_scans = [s for s in scans if s.get("origin") == "captured"]
    entered_scans = [s for s in scans if s.get("origin") == "entered"]

    mem_rows = local_db.memory_list(conn, crop_id, at=at)
    measured_mem = [m for m in mem_rows if m.get("origin") == "captured"]
    entered_mem = [m for m in mem_rows if m.get("origin") != "captured"]

    green_series = [
        {
            "scan_id": s.get("scan_id"),
            "flown_at": str(s.get("flown_at") or "")[:10],
            "green_pct": (s.get("summary") or {}).get("green_pct"),
            "poor_area_total_m2": (s.get("summary") or {}).get("poor_area_total_m2"),
        }
        for s in measured_scans
    ]

    return {
        "measured_scan_count": len(measured_scans),
        "entered_scan_count": len(entered_scans),
        "can_show_trend": len(measured_scans) >= 2,
        "message": "Measured scan history available." if len(measured_scans) >= 2 else "Fly the same crop again to see change",
        "green_series": green_series,
        "measured_memory": measured_mem,
        "entered_memory": entered_mem,
        "entered_scans": entered_scans,
    }
