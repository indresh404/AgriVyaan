from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user, require_operator_or_admin
from app.services.memory import write_memory

router = APIRouter(prefix="/reports", tags=["reports"])


def _build_report_json(scan: Dict[str, Any], field: Dict[str, Any]) -> Dict[str, Any]:
    summary = scan.get("summary") or {}
    zones = summary.get("zone_priorities") or []
    cards = []
    for z in zones[:10]:
        if z.get("band") in ("escalate", "review"):
            cards.append({
                "zone_id": z.get("zone_id"),
                "label": "may have blight pattern",
                "strength": "Strong" if z.get("priority", 0) >= 0.8 else "Some" if z.get("priority", 0) >= 0.5 else "Weak",
                "area": "unknown (needs field check)",
                "priority": z.get("priority"),
                "why": z.get("why", []),
                "verification": "pending operator verification",
            })
    return {
        "report_version": "1.0",
        "field": {
            "fieldid": field.get("fieldid"),
            "name": field.get("name"),
            "crop_type": field.get("crop_type"),
            "variety": field.get("variety"),
            "area_ha": field.get("area_ha"),
        },
        "scan": {
            "scan_id": scan.get("scan_id"),
            "flown_at": scan.get("flown_at"),
            "created_at": scan.get("created_at"),
            "image_count": scan.get("image_count"),
            "rejected_blur_count": scan.get("rejected_blur_count"),
            "status": scan.get("status"),
        },
        "map": {
            "type": "FeatureCollection",
            "features": [],
            "note": "Zone polygons available when boundary/grid is provided.",
        },
        "zone_colors_legend": {"green": "monitor", "yellow": "needs review", "red": "escalate"},
        "problem_cards": cards,
        "next_steps": [
            "Operator will verify flagged zones.",
            "If verified, follow the advice shown in your report.",
            "Do not apply chemicals without local guidance.",
        ],
        "soil_summary": "See soil health section for latest verified soil card.",
        "growth_stage": None,
        "neighbour_note": "Nearby reports are anonymised.",
        "limitation": "This is a possible pattern checked by an operator, not a lab test.",
        "is_demo": bool(summary.get("is_demo", False)),
    }


@router.post("/generate/{scan_id}", status_code=201)
def generate_report(scan_id: str, user: AuthUser = Depends(require_operator_or_admin)):
    scan_res = DB().table("scans").select("*").eq("scan_id", scan_id).limit(1).execute()
    scans = scan_res.data or []
    if not scans:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Scan not found"}})
    scan = scans[0]
    field_res = DB().table("fields").select("*").eq("fieldid", scan["fieldid"]).limit(1).execute()
    field = (field_res.data or [{}])[0]

    report_json = _build_report_json(scan, field)
    row = {
        "fieldid": scan.get("fieldid"),
        "fid": scan.get("fid"),
        "booking_id": scan.get("booking_id"),
        "scan_id": scan_id,
        "status": "under_review",
        "summary": "Possible crop stress patterns detected. Awaiting operator verification.",
        "report_json": report_json,
        "language": (DB().table("users").select("language").eq("fid", scan.get("fid")).limit(1).execute().data or [{}])[0].get("language") or "en",
    }
    res = DB().table("reports").insert(row).execute()
    if not res.data:
        raise HTTPException(status_code=500, detail={"error": {"code": "db_error", "message": "Failed to create report"}})
    report = res.data[0]
    write_memory(fieldid=int(scan["fieldid"]), fid=str(scan.get("fid")), event_type="advice",
                 payload={"report_id": report.get("report_id"), "scan_id": scan_id, "status": "under_review"})
    return report


@router.post("/{report_id}/approve")
def approve_report(report_id: str, user: AuthUser = Depends(require_operator_or_admin)):
    res = DB().table("reports").select("*").eq("report_id", report_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Report not found"}})
    report = rows[0]
    now = datetime.now(timezone.utc).isoformat()
    update = {
        "status": "verified",
        "verified_by": user.fid,
        "verified_at": now,
    }
    out = DB().table("reports").update(update).eq("report_id", report_id).execute()
    return (out.data or [report])[0]


@router.get("")
def list_reports(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    db = DB()
    q = db.table("reports").select("*", count="exact")
    if user.role == "farmer":
        q = q.eq("fid", user.fid).in_("status", ["verified", "delivered"])
    # operator/admin see all
    res = q.order("created_at", desc=True).range(offset, offset + limit - 1).execute()
    return {"items": res.data or [], "total": res.count or 0, "limit": limit, "offset": offset}


@router.get("/{report_id}")
def get_report(report_id: str, user: AuthUser = Depends(get_current_user)):
    res = DB().table("reports").select("*").eq("report_id", report_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Report not found"}})
    report = rows[0]
    if user.role == "farmer":
        if str(report.get("fid")) != user.fid:
            raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Not your report"}})
        if report.get("status") not in ("verified", "delivered"):
            raise HTTPException(status_code=403, detail={"error": {"code": "not_ready", "message": "Report not yet verified"}})
    return report


@router.get("/{report_id}/audio")
def get_report_audio(report_id: str, user: AuthUser = Depends(get_current_user)):
    res = DB().table("reports").select("*").eq("report_id", report_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Report not found"}})
    report = rows[0]
    if user.role == "farmer" and str(report.get("fid")) != user.fid:
        raise HTTPException(status_code=403, detail={"error": {"code": "forbidden", "message": "Not your report"}})
    audio_path = report.get("audio_path")
    if not audio_path:
        return {"status": "unavailable", "message": "Audio not generated yet."}
    # would return signed URL from storage; placeholder
    return {"status": "ok", "audio_path": audio_path, "note": "Use signed URL from storage in production."}
