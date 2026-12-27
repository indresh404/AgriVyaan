"""Tests for audit hash chain, tamper detection, and outbox idempotency."""
from __future__ import annotations

from engine.core import audit as audit_mod
from engine.store import local_db


def test_audit_hash_chain_and_tamper_detection(tmp_path):
    db_path = tmp_path / "local.db"
    conn = local_db.connect(db_path)
    try:
        ev1 = audit_mod.append_event(
            conn, actor_name="alice", actor_role="operator",
            action="run_start", entity="scan", entity_id="scan_1", details={"a": 1},
        )
        ev2 = audit_mod.append_event(
            conn, actor_name="bob", actor_role="expert",
            action="verify", entity="finding", entity_id="spot_1", details={"status": "expert_confirmed"},
        )
        assert ev2["prev_hash"] == ev1["hash"]
        res = audit_mod.verify_chain(conn)
        assert res["intact"] is True
        assert res["total_events"] == 2
        assert res["status_label"] == "chain intact"

        # Tamper with event 1 details
        conn.execute("UPDATE audit_events SET details_json='{\"a\":999}' WHERE event_id=?", (ev1["event_id"],))
        conn.commit()
        broken = audit_mod.verify_chain(conn)
        assert broken["intact"] is False
        assert broken["broken_at"] == 1
        assert "broken at event 1" in broken["status_label"]
    finally:
        conn.close()


def test_outbox_idempotency_key_deduplicates(tmp_path):
    db_path = tmp_path / "local.db"
    conn = local_db.connect(db_path)
    try:
        k1 = local_db.outbox_enqueue(conn, entity="scan", entity_id="s1", op="upsert", payload={"x": 1}, version=1)
        k2 = local_db.outbox_enqueue(conn, entity="scan", entity_id="s1", op="upsert", payload={"x": 1}, version=1)
        assert k1 == k2
        summary = local_db.outbox_summary(conn)
        assert summary["pending"] == 1
        assert summary["total"] == 1
    finally:
        conn.close()
