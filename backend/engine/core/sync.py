"""Offline-first sync queue, package export/import-check, and in-process test double."""
from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .util import ensure_dir, now_iso, now_utc, read_json, write_json
from ..store import local_db

SYNC_SCHEMA_VERSION = 1


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def pending_outbox_rows(conn: sqlite3.Connection, *, limit: int = 200) -> List[Dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM outbox WHERE status IN ('pending', 'failed') ORDER BY rowid ASC LIMIT ?",
        (int(limit),),
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["payload"] = json.loads(d.get("payload_json") or "{}")
        except (TypeError, json.JSONDecodeError):
            d["payload"] = {}
        out.append(d)
    return out


def build_sync_package(
    cfg,
    conn: sqlite3.Connection,
    *,
    export_files: bool = True,
    pkg_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Validate and optionally write outputs/sync/<timestamp>/manifest.json + files."""
    rows = pending_outbox_rows(conn)
    ts_slug = now_utc().strftime("%Y%m%d_%H%M%S")
    target_dir = Path(pkg_dir) if pkg_dir else (cfg.outputs_dir / "sync" / ts_slug)

    file_rows = conn.execute("SELECT * FROM file_map ORDER BY rowid ASC").fetchall()
    files_manifest: List[Dict[str, Any]] = []
    for fr in file_rows:
        fd = dict(fr)
        src = Path(fd["local_path"])
        if not src.is_absolute():
            src = (cfg.engine_dir / src).resolve()
        entry = {
            "bucket": fd["bucket"],
            "object_path": fd["object_path"],
            "sha256": fd["sha256"],
            "local_path": fd["local_path"],
            "exists": src.is_file(),
        }
        if export_files and src.is_file():
            dst = ensure_dir(target_dir / "files") / f"{fd['sha256'][:16]}_{src.name}"
            shutil.copy2(src, dst)
            entry["package_file"] = str(dst.relative_to(target_dir)).replace("\\", "/")
        files_manifest.append(entry)

    manifest = {
        "schema_version": SYNC_SCHEMA_VERSION,
        "created_at": now_iso(),
        "record_count": len(rows),
        "records": [
            {
                "outbox_id": r["outbox_id"],
                "entity": r["entity"],
                "entity_id": r["entity_id"],
                "op": r["op"],
                "idempotency_key": r["idempotency_key"],
                "payload_sha256": r["payload_sha256"],
                "payload": r["payload"],
            }
            for r in rows
        ],
        "files": files_manifest,
    }
    if export_files:
        ensure_dir(target_dir)
        write_json(target_dir / "manifest.json", manifest)
    return {"package_dir": str(target_dir), "manifest": manifest}


def validate_sync_package(pkg_dir: Path) -> Dict[str, Any]:
    """Validate an exported sync package (manifest.json + file SHA-256s)."""
    mpath = Path(pkg_dir) / "manifest.json"
    if not mpath.is_file():
        return {"valid": False, "error": f"manifest.json not found in {pkg_dir}"}
    manifest = read_json(mpath, {})
    if manifest.get("schema_version") != SYNC_SCHEMA_VERSION:
        return {"valid": False, "error": "unsupported schema_version"}
    for f in manifest.get("files") or []:
        rel = f.get("package_file")
        if rel:
            fp = Path(pkg_dir) / rel
            if not fp.is_file() or _sha256_file(fp) != f.get("sha256"):
                return {"valid": False, "error": f"file hash mismatch for {rel}"}
    return {
        "valid": True,
        "record_count": len(manifest.get("records") or []),
        "file_count": len(manifest.get("files") or []),
    }


class SyncTestDouble:
    """In-process test double implementing the proposed backend sync contract."""

    def __init__(self, *, fail_after: Optional[int] = None) -> None:
        self.seen_keys: set[str] = set()
        self.records: Dict[str, Dict[str, Any]] = {}
        self.verifications: Dict[str, Dict[str, Any]] = {}
        self.audit_events: List[Dict[str, Any]] = []
        self.fail_after = fail_after
        self._calls = 0

    def post_record(self, rec: Dict[str, Any]) -> Dict[str, Any]:
        self._calls += 1
        if self.fail_after is not None and self._calls > self.fail_after:
            return {"status_code": 503, "error": "simulated network interruption"}
        ikey = str(rec.get("idempotency_key") or "")
        if not ikey:
            return {"status_code": 400, "error": "missing idempotency_key"}
        if ikey in self.seen_keys:
            return {"status_code": 200, "duplicate": True, "inserted": 0}
        self.seen_keys.add(ikey)
        entity = rec.get("entity")
        eid = str(rec.get("entity_id"))
        payload = rec.get("payload") or {}
        if entity == "verification":
            tkey = f"{payload.get('scan_id')}:{payload.get('target_type')}:{payload.get('target_id')}"
            prev = self.verifications.get(tkey)
            # Conflict rule: expert_confirmed outranks operator decisions, never reverse
            if prev and prev.get("operator_status") == "expert_confirmed" and payload.get("actor_role") not in ("expert", "lab"):
                return {"status_code": 200, "duplicate": False, "inserted": 0, "ignored_lower_role": True}
            self.verifications[tkey] = payload
        elif entity == "audit_event":
            self.audit_events.append(payload)
        else:
            # Scans & findings are immutable once synced
            rkey = f"{entity}:{eid}"
            if rkey not in self.records:
                self.records[rkey] = payload
        return {"status_code": 201, "duplicate": False, "inserted": 1}


def sync_outbox(
    conn: sqlite3.Connection,
    *,
    sender: Callable[[Dict[str, Any]], Dict[str, Any]],
    now: Optional[datetime] = None,
    base_backoff_s: float = 30.0,
) -> Dict[str, Any]:
    """Send pending/due outbox rows with exponential backoff and resume on partial failure."""
    cur_dt = now or now_utc()
    cur_iso = cur_dt.replace(microsecond=0).isoformat()
    rows = conn.execute(
        "SELECT * FROM outbox WHERE status IN ('pending', 'failed') AND (next_try_at IS NULL OR next_try_at <= ?) ORDER BY rowid ASC",
        (cur_iso,),
    ).fetchall()

    sent = 0
    duplicates = 0
    failed = 0
    for r in rows:
        d = dict(r)
        rec = {
            "outbox_id": d["outbox_id"],
            "entity": d["entity"],
            "entity_id": d["entity_id"],
            "op": d["op"],
            "idempotency_key": d["idempotency_key"],
            "payload_sha256": d["payload_sha256"],
            "payload": json.loads(d["payload_json"] or "{}"),
        }
        resp = sender(rec)
        code = int(resp.get("status_code") or 500)
        if 200 <= code < 300:
            conn.execute(
                "UPDATE outbox SET status='sent', acked_at=?, error=NULL WHERE outbox_id=?",
                (cur_iso, d["outbox_id"]),
            )
            sent += 1
            if resp.get("duplicate"):
                duplicates += 1
        else:
            attempts = int(d.get("attempts") or 0) + 1
            delay = base_backoff_s * (2 ** min(attempts, 6))
            next_try = (cur_dt + timedelta(seconds=delay)).replace(microsecond=0).isoformat()
            conn.execute(
                "UPDATE outbox SET status='failed', attempts=?, next_try_at=?, error=? WHERE outbox_id=?",
                (attempts, next_try, str(resp.get("error") or f"HTTP {code}"), d["outbox_id"]),
            )
            failed += 1
            conn.commit()
            break  # stop on failure so next run resumes here
    conn.commit()
    local_db.sync_state_set(conn, "last_sync", {"ts": cur_iso, "sent": sent, "failed": failed})
    return {"sent": sent, "duplicates": duplicates, "failed": failed, "summary": local_db.outbox_summary(conn)}
