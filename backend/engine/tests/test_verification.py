"""Tests for human verification statuses, role rules, checked gate, and export-labels."""
from __future__ import annotations

import csv
import json
import pytest

from engine.core import verification as ver_mod
from engine.store import local_db


def test_verification_statuses_and_role_enforcement(tmp_path):
    conn = local_db.connect(tmp_path / "local.db")
    try:
        # Operator cannot mark expert_confirmed
        with pytest.raises(PermissionError):
            ver_mod.record_decision(
                conn, scan_id="scan_1", target_type="spot", target_id="P1",
                status="expert_confirmed", actor_name="op1", actor_role="operator",
            )
        # Rejected requires valid reject_reason
        with pytest.raises(ValueError):
            ver_mod.record_decision(
                conn, scan_id="scan_1", target_type="spot", target_id="P1",
                status="rejected", reject_reason=None, actor_name="op1", actor_role="operator",
            )

        # Operator accepts P1, rejects P2 with shadow, asks expert for P3
        ver_mod.record_decision(
            conn, scan_id="scan_1", target_type="spot", target_id="P1",
            status="accepted_possible", actor_name="op1", actor_role="operator",
        )
        ver_mod.record_decision(
            conn, scan_id="scan_1", target_type="spot", target_id="P2",
            status="rejected", reject_reason="shadow", note="tree shade", actor_name="op1", actor_role="operator",
        )
        ver_mod.record_decision(
            conn, scan_id="scan_1", target_type="spot", target_id="P3",
            status="needs_expert", actor_name="op1", actor_role="operator",
        )
        # Expert confirms P3
        ver_mod.record_decision(
            conn, scan_id="scan_1", target_type="spot", target_id="P3",
            status="expert_confirmed", actor_name="dr_rao", actor_role="expert",
        )

        summary = ver_mod.verification_summary(conn, "scan_1", spot_ids=["P1", "P2", "P3", "P4"])
        assert summary["checked_spots"] == 2
        assert summary["total_spots"] == 4
        assert summary["banner"] == "Checked by a person: 2 of 4 spots"

        # Nothing calls a spot checked until accepted_possible or better
        assert ver_mod.is_spot_checked("pending") is False
        assert ver_mod.is_spot_checked("rejected") is False
        assert ver_mod.is_spot_checked("needs_expert") is False
        assert ver_mod.is_spot_checked("accepted_possible") is True
        assert ver_mod.is_spot_checked("expert_confirmed") is True

        active = ver_mod.filter_active_spots(
            [{"area_id": "P1"}, {"area_id": "P2"}, {"area_id": "P3"}],
            summary["items"],
        )
        assert [s["area_id"] for s in active] == ["P1", "P3"]
    finally:
        conn.close()


def test_export_labels_writes_images_and_csv(tmp_path, synthetic_cfg):
    cfg = synthetic_cfg
    run_dir = cfg.outputs_dir / "run_20261227_010000_abcd"
    (run_dir / "crops").mkdir(parents=True)
    img_path = run_dir / "crops" / "P1.png"
    img_path.write_bytes(b"\x89PNG\r\n\x1a\n")
    (run_dir / "run.json").write_text(json.dumps({"run_id": run_dir.name, "scan_id": f"scan_{run_dir.name}", "anchor_date": "2026-12-27"}), encoding="utf-8")
    (run_dir / "crops.json").write_text(json.dumps([{"area_id": "P1", "zone_id": "B4", "crop_image": "crops/P1.png"}]), encoding="utf-8")

    conn = local_db.connect(cfg.db_path)
    try:
        ver_mod.record_decision(
            conn, scan_id=f"scan_{run_dir.name}", target_type="spot", target_id="P1",
            status="rejected", reject_reason="soil", note="bare ridge", actor_name="op1", actor_role="operator",
        )
    finally:
        conn.close()

    res = ver_mod.export_labels(cfg)
    assert res["count"] == 1
    assert res["by_status"]["rejected"] == 1
    rows = list(csv.DictReader(open(res["csv_path"], encoding="utf-8")))
    assert len(rows) == 1
    assert rows[0]["operator_status"] == "rejected"
    assert rows[0]["reject_reason"] == "soil"
    assert (cfg.outputs_dir / "labels" / rows[0]["image_path"]).is_file()
