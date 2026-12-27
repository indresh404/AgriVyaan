"""Tamper-evident hash-chained audit trail for the AgriVyaan standalone engine.

Every event is written to ``audit_events`` with a SHA-256 hash linking to the
previous event's hash (``prev_hash``), and enqueued into ``outbox`` in the same
database transaction.

Note on identity: local ``actor_name`` and ``actor_role`` are self-declared via
``--operator`` / ``--role`` until cloud backend authentication binds events to
real user IDs.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from .util import now_iso, write_json

GENESIS_HASH = "0" * 64


def compute_event_hash(
    *,
    event_id: str,
    ts: str,
    actor_name: str,
    actor_role: str,
    action: str,
    entity: str,
    entity_id: str,
    details_json: str,
    prev_hash: str,
) -> str:
    payload = json.dumps(
        {
            "event_id": event_id,
            "ts": ts,
            "actor_name": actor_name,
            "actor_role": actor_role,
            "action": action,
            "entity": entity,
            "entity_id": entity_id,
            "details_json": details_json,
            "prev_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def append_event(
    conn: sqlite3.Connection,
    *,
    actor_name: str = "local_operator",
    actor_role: str = "operator",
    action: str,
    entity: str,
    entity_id: str,
    details: Optional[Dict[str, Any]] = None,
    ts: Optional[str] = None,
    enqueue_outbox: bool = True,
) -> Dict[str, Any]:
    """Append one hash-chained audit event (and outbox row) in one transaction."""
    from ..store import local_db

    event_id = str(uuid.uuid4())
    ts_val = ts or now_iso()
    details_obj = details or {}
    details_json = json.dumps(details_obj, sort_keys=True, ensure_ascii=False, default=str)

    row = conn.execute("SELECT hash FROM audit_events ORDER BY rowid DESC LIMIT 1").fetchone()
    prev_hash = str(row["hash"]) if row else GENESIS_HASH

    ev_hash = compute_event_hash(
        event_id=event_id,
        ts=ts_val,
        actor_name=str(actor_name or "local_operator"),
        actor_role=str(actor_role or "operator"),
        action=str(action),
        entity=str(entity),
        entity_id=str(entity_id),
        details_json=details_json,
        prev_hash=prev_hash,
    )
    conn.execute(
        """INSERT INTO audit_events
           (event_id, ts, actor_name, actor_role, action, entity, entity_id, details_json, prev_hash, hash)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (event_id, ts_val, str(actor_name), str(actor_role), str(action), str(entity), str(entity_id), details_json, prev_hash, ev_hash),
    )
    if enqueue_outbox:
        local_db.outbox_enqueue(
            conn,
            entity="audit_event",
            entity_id=event_id,
            op="append",
            payload={
                "event_id": event_id,
                "ts": ts_val,
                "actor_name": str(actor_name),
                "actor_role": str(actor_role),
                "action": str(action),
                "entity": str(entity),
                "entity_id": str(entity_id),
                "details": details_obj,
                "prev_hash": prev_hash,
                "hash": ev_hash,
            },
            version=1,
            commit=False,
        )
    conn.commit()
    return {
        "event_id": event_id,
        "ts": ts_val,
        "actor_name": str(actor_name),
        "actor_role": str(actor_role),
        "action": str(action),
        "entity": str(entity),
        "entity_id": str(entity_id),
        "details": details_obj,
        "prev_hash": prev_hash,
        "hash": ev_hash,
    }


def list_events(conn: sqlite3.Connection, *, entity_id: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
    if entity_id:
        rows = conn.execute(
            "SELECT rowid AS seq, * FROM audit_events WHERE entity_id=? ORDER BY rowid ASC LIMIT ?",
            (entity_id, int(limit)),
        ).fetchall()
    else:
        rows = conn.execute("SELECT rowid AS seq, * FROM audit_events ORDER BY rowid ASC LIMIT ?", (int(limit),)).fetchall()
    out: List[Dict[str, Any]] = []
    for r in rows:
        d = dict(r)
        try:
            d["details"] = json.loads(d.get("details_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            d["details"] = {}
        out.append(d)
    return out


def verify_chain(conn: sqlite3.Connection) -> Dict[str, Any]:
    """Verify the entire audit_events hash chain from genesis."""
    rows = conn.execute("SELECT rowid AS seq, * FROM audit_events ORDER BY rowid ASC").fetchall()
    expected_prev = GENESIS_HASH
    for idx, r in enumerate(rows, start=1):
        if str(r["prev_hash"]) != expected_prev:
            return {
                "intact": False,
                "total_events": len(rows),
                "broken_at": idx,
                "broken_event_id": r["event_id"],
                "status_label": f"broken at event {idx}",
                "reason": f"prev_hash mismatch at event {idx} ({r['event_id']})",
            }
        recomputed = compute_event_hash(
            event_id=str(r["event_id"]),
            ts=str(r["ts"]),
            actor_name=str(r["actor_name"]),
            actor_role=str(r["actor_role"]),
            action=str(r["action"]),
            entity=str(r["entity"]),
            entity_id=str(r["entity_id"]),
            details_json=str(r["details_json"]),
            prev_hash=str(r["prev_hash"]),
        )
        if recomputed != str(r["hash"]):
            return {
                "intact": False,
                "total_events": len(rows),
                "broken_at": idx,
                "broken_event_id": r["event_id"],
                "status_label": f"broken at event {idx}",
                "reason": f"hash mismatch at event {idx} ({r['event_id']})",
            }
        expected_prev = str(r["hash"])
    return {
        "intact": True,
        "total_events": len(rows),
        "broken_at": None,
        "broken_event_id": None,
        "status_label": "chain intact",
        "reason": f"all {len(rows)} event(s) verified",
    }


def export_audit_json(conn: sqlite3.Connection, out_path: Path, *, limit: int = 500) -> Dict[str, Any]:
    chain = verify_chain(conn)
    events = list_events(conn, limit=limit)
    payload = {
        "chain": chain,
        "identity_note": "Local actor_name and actor_role are self-declared until cloud backend login binds events to real user IDs.",
        "events": events,
    }
    write_json(out_path, payload)
    return payload
