from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user, require_operator_or_admin
from app.services.memory import write_memory

router = APIRouter(tags=["findings"])


@router.get("/scans/{scan_id}/findings")
def get_scan_findings(scan_id: str, user: AuthUser = Depends(get_current_user)):
    res = DB().table("scans").select("*").eq("scan_id", scan_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Scan not found"}})
    scan = rows[0]
    assert_farmer_owns_field(user, int(scan["fieldid"]))

    # findings stored as crop_memory events for this scan
    mem = DB().table("crop_memory").select("*").eq("fieldid", scan["fieldid"]).eq("event_type", "finding").execute()
    items = []
    for m in (mem.data or []):
        p = m.get("payload") or {}
        if str(p.get("scan_id")) == str(scan_id):
            items.append({**p, "finding_id": m.get("memory_id"), "event_at": m.get("event_at")})
    # if no explicit findings but scan has priorities, derive "needs review" items
    if not items:
        summary = scan.get("summary") or {}
        for z in (summary.get("zone_priorities") or []):
            if z.get("band") in ("escalate", "review"):
                items.append({
                    "finding_id": None,
                    "scan_id": scan_id,
                    "zone_id": z.get("zone_id"),
                    "label": "possible blight pattern",
                    "confidence_band": "needs_review" if z.get("band") == "review" else "escalate",
                    "priority": z.get("priority"),
                    "why": z.get("why"),
                    "status": "unverified",
                    "is_demo": False,
                })
    return {"scan_id": scan_id, "items": items, "total": len(items)}


@router.post("/findings/{finding_id}/verify")
def verify_finding(finding_id: str, payload: dict, user: AuthUser = Depends(require_operator_or_admin)):
    decision = payload.get("decision")
    reason = payload.get("reason")
    if decision not in ("accept", "reject", "expert"):
        raise HTTPException(status_code=400, detail={"error": {"code": "invalid_decision", "message": "decision must be accept, reject, or expert"}})

    # finding is stored as crop_memory row
    res = DB().table("crop_memory").select("*").eq("memory_id", finding_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Finding not found"}})
    finding = rows[0]
    p = finding.get("payload") or {}
    p.update({
        "verification": {
            "decision": decision,
            "reason": reason,
            "verified_by": user.fid,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        },
        "status": "verified",
    })
    DB().table("crop_memory").update({"payload": p}).eq("memory_id", finding_id).execute()

    # write verification event (audit trail)
    write_memory(
        fieldid=int(finding["fieldid"]),
        fid=str(finding["fid"]),
        event_type="verification",
        payload={
            "finding_id": finding_id,
            "scan_id": p.get("scan_id"),
            "zone_id": p.get("zone_id"),
            "decision": decision,
            "reason": reason,
            "verified_by": user.fid,
            "is_demo": bool(p.get("is_demo", False)),
        },
    )
    return {"finding_id": finding_id, "decision": decision, "status": "verified"}
