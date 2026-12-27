"""Human verification workflow, role checks, and labelled data export."""
from __future__ import annotations

import csv
import shutil
import sqlite3
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import audit as audit_mod
from .util import ensure_dir, now_iso, read_json, write_json

STATUSES = ("pending", "accepted_possible", "rejected", "needs_expert", "expert_confirmed")
CHECKED_STATUSES = ("accepted_possible", "expert_confirmed")
REJECT_REASONS = ("shadow", "soil", "healthy leaf", "water", "path or object", "other")
ROLES = ("operator", "expert", "admin")


def record_decision(
    conn: sqlite3.Connection,
    *,
    scan_id: str,
    target_type: str,
    target_id: str,
    status: str,
    reject_reason: Optional[str] = None,
    note: str = "",
    actor_name: str = "local_operator",
    actor_role: str = "operator",
    finding_id: Optional[str] = None,
    zone_id: Optional[str] = None,
    crop_id: Optional[int] = None,
    photo_path: Optional[str] = None,
    position_m: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """Validate and record a human verification decision, audit event, and outbox row."""
    if status not in STATUSES:
        raise ValueError(f"invalid status {status!r}; expected one of {STATUSES}")
    if status == "expert_confirmed" and actor_role not in ("expert", "lab"):
        raise PermissionError("only an expert or lab role may mark a finding as expert_confirmed")
    if status == "rejected":
        if not reject_reason or reject_reason not in REJECT_REASONS:
            raise ValueError(f"rejected status requires reject_reason in {REJECT_REASONS}")
    else:
        reject_reason = None

    prev_row = conn.execute(
        "SELECT operator_status, reject_reason, note FROM verifications WHERE scan_id=? AND target_type=? AND target_id=? ORDER BY rowid DESC LIMIT 1",
        (scan_id, target_type, target_id),
    ).fetchone()
    old_status = prev_row["operator_status"] if prev_row else "pending"

    vid = str(uuid.uuid4())
    now = now_iso()
    conn.execute(
        """INSERT INTO verifications
           (verification_id, scan_id, finding_id, target_type, target_id,
            operator_status, reject_reason, note, actor_name, actor_role, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (vid, scan_id, finding_id, target_type, target_id, status, reject_reason,
         str(note or ""), str(actor_name or "local_operator"), str(actor_role or "operator"), now, now),
    )

    from ..store import local_db
    local_db.outbox_enqueue(
        conn,
        entity="verification",
        entity_id=vid,
        op="append",
        payload={
            "verification_id": vid,
            "scan_id": scan_id,
            "finding_id": finding_id,
            "target_type": target_type,
            "target_id": target_id,
            "operator_status": status,
            "reject_reason": reject_reason,
            "note": str(note or ""),
            "actor_name": str(actor_name or "local_operator"),
            "actor_role": str(actor_role or "operator"),
            "created_at": now,
        },
        version=1,
        commit=False,
    )

    # Side effects on crop_memory (only measured scans increment times_seen)
    if crop_id is not None:
        if status == "needs_expert":
            local_db.memory_add(
                conn,
                crop_id,
                "expert_task",
                {
                    "scan_id": scan_id,
                    "target_type": target_type,
                    "target_id": target_id,
                    "zone_id": zone_id,
                    "photo_path": photo_path,
                    "position_m": position_m,
                    "note": note,
                    "status": "open",
                },
                event_at=now,
                origin="captured",
            )
        elif status == "rejected":
            local_db.memory_add(
                conn,
                crop_id,
                "hard_negative",
                {
                    "scan_id": scan_id,
                    "target_type": target_type,
                    "target_id": target_id,
                    "zone_id": zone_id,
                    "reject_reason": reject_reason,
                    "photo_path": photo_path,
                    "note": note,
                },
                event_at=now,
                origin="captured",
            )

    audit_mod.append_event(
        conn,
        actor_name=actor_name,
        actor_role=actor_role,
        action="verify_finding",
        entity="verification",
        entity_id=f"{scan_id}:{target_type}:{target_id}",
        details={
            "verification_id": vid,
            "old_status": old_status,
            "new_status": status,
            "reject_reason": reject_reason,
            "note": str(note or ""),
        },
        ts=now,
    )
    conn.commit()
    return {
        "verification_id": vid,
        "scan_id": scan_id,
        "target_type": target_type,
        "target_id": target_id,
        "operator_status": status,
        "reject_reason": reject_reason,
        "note": str(note or ""),
        "actor_name": str(actor_name or "local_operator"),
        "actor_role": str(actor_role or "operator"),
        "created_at": now,
    }


def latest_decisions_for_scan(conn: sqlite3.Connection, scan_id: str) -> Dict[str, Dict[str, Any]]:
    """Return latest decision per 'target_type:target_id' for a scan."""
    rows = conn.execute(
        "SELECT * FROM verifications WHERE scan_id=? ORDER BY rowid ASC",
        (scan_id,),
    ).fetchall()
    latest: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        d = dict(r)
        key = f"{d['target_type']}:{d['target_id']}"
        # Conflict rule: expert_confirmed cannot be downgraded by a non-expert
        prev = latest.get(key)
        if prev and prev.get("operator_status") == "expert_confirmed" and d.get("actor_role") not in ("expert", "lab"):
            continue
        latest[key] = d
    return latest


def verification_summary(
    conn: sqlite3.Connection,
    scan_id: str,
    *,
    spot_ids: Optional[List[str]] = None,
    closeup_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    decisions = latest_decisions_for_scan(conn, scan_id)
    spot_ids = spot_ids or []
    closeup_ids = closeup_ids or []
    items: Dict[str, Dict[str, Any]] = {}
    checked_spots = 0
    for sid in spot_ids:
        key = f"spot:{sid}"
        d = decisions.get(key) or {"target_type": "spot", "target_id": sid, "operator_status": "pending", "reject_reason": None, "note": ""}
        items[key] = d
        if d.get("operator_status") in CHECKED_STATUSES:
            checked_spots += 1
    checked_closeups = 0
    for cid in closeup_ids:
        key = f"closeup:{cid}"
        d = decisions.get(key) or {"target_type": "closeup", "target_id": cid, "operator_status": "pending", "reject_reason": None, "note": ""}
        items[key] = d
        if d.get("operator_status") in CHECKED_STATUSES:
            checked_closeups += 1
    total_spots = len(spot_ids)
    return {
        "scan_id": scan_id,
        "checked_spots": checked_spots,
        "total_spots": total_spots,
        "checked_closeups": checked_closeups,
        "total_closeups": len(closeup_ids),
        "banner": f"Checked by a person: {checked_spots} of {total_spots} spots",
        "items": items,
        "identity_note": "Local operator and expert identities are self-declared until backend login exists.",
    }


def filter_active_spots(spots: List[Dict[str, Any]], decisions: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Exclude rejected spots from walk-through/inspection plans."""
    out = []
    for s in spots:
        sid = str(s.get("area_id") or s.get("spot_id") or "")
        d = decisions.get(f"spot:{sid}")
        if d and d.get("operator_status") == "rejected":
            continue
        out.append(s)
    return out


def is_spot_checked(status: Optional[str]) -> bool:
    """Nothing the farmer sees may call a spot checked until accepted_possible or better."""
    return str(status or "pending") in CHECKED_STATUSES


def export_labels(cfg, *, out_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Export verified image crops with decision and reason into outputs/labels/."""
    from ..store import local_db

    labels_dir = Path(out_dir) if out_dir else (cfg.outputs_dir / "labels")
    images_dir = ensure_dir(labels_dir / "images")
    csv_path = labels_dir / "labels.csv"

    conn = local_db.connect(cfg.db_path)
    try:
        rows = conn.execute("SELECT * FROM verifications ORDER BY rowid ASC").fetchall()
        latest_by_scan_target: Dict[tuple, Dict[str, Any]] = {}
        for r in rows:
            d = dict(r)
            latest_by_scan_target[(d["scan_id"], d["target_type"], d["target_id"])] = d

        exported: List[Dict[str, Any]] = []
        for run_dir in sorted(cfg.outputs_dir.glob("run_*")):
            if not run_dir.is_dir():
                continue
            run_json = read_json(run_dir / "run.json", {})
            run_id = run_json.get("run_id") or run_dir.name
            scan_id = run_json.get("scan_id") or f"scan_{run_id}"
            survey_date = str(run_json.get("anchor_date") or str(run_json.get("started_at") or "")[:10] or "unknown")

            # Area crops
            crops_idx = read_json(run_dir / "crops.json", [])
            if isinstance(crops_idx, list):
                for c in crops_idx:
                    aid = str(c.get("area_id") or "")
                    rel = c.get("crop_image")
                    if not aid or not rel:
                        continue
                    src = run_dir / rel
                    if not src.is_file():
                        continue
                    dec = latest_by_scan_target.get((scan_id, "spot", aid)) or {}
                    status = dec.get("operator_status") or "pending"
                    dst_sub = ensure_dir(images_dir / survey_date / run_id)
                    dst = dst_sub / f"spot_{aid}{src.suffix}"
                    shutil.copy2(src, dst)
                    exported.append({
                        "run_id": run_id,
                        "scan_id": scan_id,
                        "survey_date": survey_date,
                        "target_type": "spot",
                        "target_id": aid,
                        "zone_id": c.get("zone_id") or "",
                        "operator_status": status,
                        "reject_reason": dec.get("reject_reason") or "",
                        "note": dec.get("note") or "",
                        "actor_role": dec.get("actor_role") or "",
                        "image_path": str(dst.relative_to(labels_dir)).replace("\\", "/"),
                    })

            # Close-ups
            st2 = read_json(run_dir / "stage2.json", {})
            for cu in st2.get("closeups") or []:
                cid = str(cu.get("closeup_id") or "")
                rel = (cu.get("images") or {}).get("original")
                if not cid or not rel:
                    continue
                src = run_dir / rel
                if not src.is_file():
                    continue
                dec = latest_by_scan_target.get((scan_id, "closeup", cid)) or {}
                status = dec.get("operator_status") or "pending"
                dst_sub = ensure_dir(images_dir / survey_date / run_id)
                dst = dst_sub / f"closeup_{cid}{src.suffix}"
                shutil.copy2(src, dst)
                exported.append({
                    "run_id": run_id,
                    "scan_id": scan_id,
                    "survey_date": survey_date,
                    "target_type": "closeup",
                    "target_id": cid,
                    "zone_id": (cu.get("location") or {}).get("zone_id") or "",
                    "operator_status": status,
                    "reject_reason": dec.get("reject_reason") or "",
                    "note": dec.get("note") or "",
                    "actor_role": dec.get("actor_role") or "",
                    "image_path": str(dst.relative_to(labels_dir)).replace("\\", "/"),
                })

        fieldnames = [
            "run_id", "scan_id", "survey_date", "target_type", "target_id", "zone_id",
            "operator_status", "reject_reason", "note", "actor_role", "image_path",
        ]
        with csv_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(exported)

        return {
            "labels_dir": str(labels_dir),
            "csv_path": str(csv_path),
            "count": len(exported),
            "by_status": {s: sum(1 for r in exported if r["operator_status"] == s) for s in STATUSES},
        }
    finally:
        conn.close()
