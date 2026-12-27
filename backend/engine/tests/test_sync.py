"""Tests for offline sync queue, package export/import-check, idempotency, and resume."""
from __future__ import annotations

from datetime import timedelta

from engine.core import sync as sync_mod
from engine.core.util import now_utc
from engine.store import local_db


def test_sync_idempotency_and_partial_resume(tmp_path, synthetic_cfg):
    cfg = synthetic_cfg
    conn = local_db.connect(cfg.db_path)
    try:
        local_db.outbox_enqueue(conn, entity="scan", entity_id="s1", op="upsert", payload={"scan_id": "s1"})
        local_db.outbox_enqueue(conn, entity="finding", entity_id="f1", op="upsert", payload={"finding_id": "f1"})
        local_db.outbox_enqueue(
            conn, entity="verification", entity_id="v1", op="append",
            payload={"scan_id": "s1", "target_type": "spot", "target_id": "P1", "operator_status": "expert_confirmed", "actor_role": "expert"},
        )

        # Export & validate package
        pkg = sync_mod.build_sync_package(cfg, conn, export_files=True, pkg_dir=tmp_path / "pkg")
        assert pkg["manifest"]["record_count"] == 3
        chk = sync_mod.validate_sync_package(tmp_path / "pkg")
        assert chk["valid"] is True

        # Partial failure after 1 record
        td = sync_mod.SyncTestDouble(fail_after=1)
        t0 = now_utc()
        r1 = sync_mod.sync_outbox(conn, sender=td.post_record, now=t0)
        assert r1["sent"] == 1
        assert r1["failed"] == 1

        # Resume after backoff (fail_after cleared)
        td.fail_after = None
        r2 = sync_mod.sync_outbox(conn, sender=td.post_record, now=t0 + timedelta(minutes=5))
        assert r2["sent"] == 2
        assert r2["failed"] == 0
        assert r2["summary"]["pending"] == 0

        # Re-importing the same records into the test double creates zero new rows
        for rec in pkg["manifest"]["records"]:
            resp = td.post_record(rec)
            assert resp["duplicate"] is True
            assert resp["inserted"] == 0
    finally:
        conn.close()
