"""Tests for measured-vs-entered field memory, 180-day expiry, colour normalisation, and flight matching."""
from __future__ import annotations

import numpy as np

from engine.core import memory as memory_mod
from engine.store import local_db


def test_measured_vs_entered_and_180_day_expiry(tmp_path):
    conn = local_db.connect(tmp_path / "local.db")
    try:
        cid = local_db.upsert_crop(conn, {"crop_key": "crop_a", "name": "Crop A"})
        # Entered scan must NOT count as measured
        local_db.record_scan(conn, {"scan_id": "hist_1", "crop_id": cid, "flown_at": "2026-12-10T09:00:00+00:00", "origin": "entered", "summary": {"green_pct": 30.0}}, [])
        local_db.record_scan(conn, {"scan_id": "cap_1", "crop_id": cid, "flown_at": "2026-12-20T09:00:00+00:00", "origin": "captured", "summary": {"green_pct": 40.0, "georef_mode": "corner_homography"}}, [])

        # previous_scan_for_change ignores entered scans
        prev = local_db.previous_scan_for_change(conn, cid, "cap_1", "2026-12-20T09:00:00+00:00")
        assert prev is None

        # Add 2nd measured scan
        local_db.record_scan(conn, {"scan_id": "cap_2", "crop_id": cid, "flown_at": "2026-12-27T09:00:00+00:00", "origin": "captured", "summary": {"green_pct": 45.0, "georef_mode": "corner_homography"}}, [])
        prev2 = local_db.previous_scan_for_change(conn, cid, "cap_2", "2026-12-27T09:00:00+00:00")
        assert prev2 is not None and prev2["scan_id"] == "cap_1"

        # Spot memory times_seen increments only from measured scans, and marks recovered
        memory_mod.update_spot_memory_from_measured_scan(conn, cid, scan_id="cap_1", flown_at="2026-12-20T09:00:00+00:00", flagged_zones=["B4", "A5"])
        r2 = memory_mod.update_spot_memory_from_measured_scan(conn, cid, scan_id="cap_2", flown_at="2026-12-27T09:00:00+00:00", flagged_zones=["B4"])
        assert r2["recovered_zones"] == ["A5"]
        b4 = conn.execute("SELECT times_seen FROM crop_memory WHERE crop_id=? AND zone_id='B4'", (cid,)).fetchone()
        assert int(b4["times_seen"]) == 2

        mv = memory_mod.build_memory_view(conn, cid, at="2026-12-27T09:00:00+00:00")
        assert mv["measured_scan_count"] == 2
        assert mv["can_show_trend"] is True

        # 180-day expiry purge
        purged = local_db.memory_purge(conn, at="2027-07-01T00:00:00+00:00")
        assert purged >= 2
    finally:
        conn.close()


def test_colour_normalisation_and_flight_matching():
    ref = np.full((80, 80, 3), (120, 125, 130), dtype=np.uint8)
    cur = np.full((80, 80, 3), (90, 95, 100), dtype=np.uint8)
    out, stats = memory_mod.normalise_brightness(cur, ref)
    assert stats["applied"] is True
    assert stats["residual_L"] < 2.0

    ok_cmp, _ = memory_mod.can_compare_flights("corner_homography", {"origin": "captured", "summary": {"georef_mode": "corner_homography"}}, stats)
    assert ok_cmp is True
    bad_cmp, msg = memory_mod.can_compare_flights("approximate_rectangle", {"origin": "captured", "summary": {"georef_mode": "corner_homography"}}, stats)
    assert bad_cmp is False
    assert "cannot be compared reliably" in msg
