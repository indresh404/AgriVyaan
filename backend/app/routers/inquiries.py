"""FastAPI router for the AgriVyaan Field Inquiry Engine."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile

from app.db import DB
from app.deps import AuthUser, assert_field_access, get_current_user, require_role
from app.schemas.inquiries import (
    AssignInquiryRequest,
    GenerateInquiryRequest,
    ReassessInquiryRequest,
    SubmitResponsesRequest,
    UpdateStatusRequest,
)
from app.services.inquiry_engine import (
    OPEN_STATUSES,
    VALID_TRANSITIONS,
    build_evidence_records,
    build_reasoning_trace,
    calculate_inquiry_priority,
    compute_response_comparison,
    count_measured_zone_anomalies,
    evaluate_inquiry_trigger,
    generate_questions_for_inquiry,
    reassess_inquiry_evidence,
    record_audit_event,
)
from app.services.memory import write_memory

router = APIRouter(prefix="/field-inquiries", tags=["field-inquiries"])


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _request_id(request: Request) -> Optional[str]:
    return getattr(request.state, "request_id", None)


def _load_field_or_404(field_id: int) -> Dict[str, Any]:
    res = DB().table("fields").select("*").eq("fieldid", field_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Field not found"}})
    return rows[0]


def _load_inquiry_and_check_access(inquiry_id: str, user: AuthUser) -> tuple[Dict[str, Any], Dict[str, Any]]:
    res = DB().table("field_inquiries").select("*").eq("id", inquiry_id).limit(1).execute()
    rows = res.data or []
    if not rows:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Inquiry not found"}})
    inquiry = rows[0]
    field_row = _load_field_or_404(int(inquiry["field_id"]))
    if user.role == "operator" and str(inquiry.get("assigned_to") or "") == user.fid:
        return inquiry, field_row
    assert_field_access(user, field_row)
    return inquiry, field_row


def _list_accessible_field_ids(user: AuthUser) -> List[int]:
    if user.role == "admin":
        res = DB().table("fields").select("fieldid").execute()
        return [int(r["fieldid"]) for r in (res.data or [])]
    if user.role == "farmer":
        res = DB().table("fields").select("fieldid").eq("fid", user.fid).execute()
        return [int(r["fieldid"]) for r in (res.data or [])]
    if user.role == "operator":
        bookings = DB().table("bookings").select("fieldid").eq("assigned_operator", user.fid).execute()
        return sorted({int(r["fieldid"]) for r in (bookings.data or []) if r.get("fieldid") is not None})
    return []


def _enrich_inquiry_summary(inquiry: Dict[str, Any], field_map: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    fid = int(inquiry["field_id"])
    f = field_map.get(fid, {})
    return {
        **inquiry,
        "field_name": f.get("name") or f"Field {fid}",
        "crop_name": f.get("crop_type") or "Crop",
        "has_location": inquiry.get("latitude") is not None and inquiry.get("longitude") is not None,
        "human_inspection_required": inquiry.get("status") in OPEN_STATUSES,
    }


@router.post("/generate")
def generate_inquiry(
    body: GenerateInquiryRequest,
    request: Request,
    user: AuthUser = Depends(get_current_user),
):
    """Evaluate structured AI/contextual evidence and create or update a Field Inquiry."""
    field_row = _load_field_or_404(body.field_id)
    assert_field_access(user, field_row)
    req_id = _request_id(request)

    aerial = dict(body.aerial_analysis or {})
    closeup = dict(body.closeup_analysis or {})
    soil = dict(body.soil_data or {})
    weather = dict(body.weather_data or {})
    historical = list(body.historical_scans or [])

    should_trigger, inq_type, trigger_reason, indicators = evaluate_inquiry_trigger(
        field_id=body.field_id,
        zone_id=body.zone_id,
        aerial=aerial,
        closeup=closeup,
        soil=soil,
        weather=weather,
        historical_scans=historical,
        requested_type=body.inquiry_type,
        force_human_request=body.force_human_request,
        reason_override=body.reason_override,
        is_demo=body.is_demo,
    )

    if not should_trigger or not inq_type:
        return {
            "triggered": False,
            "reason": trigger_reason,
            "indicators": indicators,
            "inquiry": None,
        }

    # Prevent duplicate open inquiries for same field + zone + inquiry_type + is_demo
    existing_res = (
        DB()
        .table("field_inquiries")
        .select("*")
        .eq("field_id", body.field_id)
        .eq("zone_id", body.zone_id)
        .eq("inquiry_type", inq_type)
        .eq("is_demo", body.is_demo)
        .execute()
    )
    open_existing = [r for r in (existing_res.data or []) if r.get("status") in OPEN_STATUSES]
    if open_existing:
        existing = open_existing[0]
        inq_id = str(existing["id"])
        ev_rows, _ = build_evidence_records(
            inquiry_id=inq_id,
            scan_id=body.scan_id,
            aerial=aerial,
            closeup=closeup,
            soil=soil,
            weather=weather,
            historical_scans=historical,
        )
        if ev_rows:
            DB().table("field_inquiry_evidence").insert(ev_rows).execute()
        record_audit_event(
            inquiry_id=inq_id,
            actor_id=user.fid,
            actor_role=user.role,
            action_type="evidence_appended",
            event_source="ai" if not body.force_human_request else user.role,
            new_value={"added_evidence_count": len(ev_rows), "indicators": indicators},
            reason="Duplicate open inquiry prevented; new evidence attached to existing inquiry.",
            request_id=req_id,
        )
        return {
            "triggered": True,
            "deduplicated": True,
            "inquiry": existing,
            "indicators": indicators,
        }

    inq_id = str(uuid.uuid4())
    ev_rows, missing_fields = build_evidence_records(
        inquiry_id=inq_id,
        scan_id=body.scan_id,
        aerial=aerial,
        closeup=closeup,
        soil=soil,
        weather=weather,
        historical_scans=historical,
    )
    recurrence_count = count_measured_zone_anomalies(body.field_id, body.zone_id, is_demo=body.is_demo)
    priority, priority_expl = calculate_inquiry_priority(
        anomaly_score=aerial.get("anomaly_score"),
        model_score=closeup.get("model_score"),
        change_score=aerial.get("change_score"),
        recurrence_count=recurrence_count,
        missing_fields=missing_fields,
        inquiry_type=inq_type,
    )
    trace = build_reasoning_trace(
        zone_id=body.zone_id,
        aerial=aerial,
        closeup=closeup,
        soil=soil,
        weather=weather,
        historical_scans=historical,
        trigger_reason=trigger_reason,
    )
    questions = generate_questions_for_inquiry(
        inquiry_id=inq_id,
        zone_id=body.zone_id,
        inquiry_type=inq_type,
        trigger_reason=trigger_reason,
        aerial=aerial,
        closeup=closeup,
        soil=soil,
        weather=weather,
        missing_fields=missing_fields,
        use_llm=body.use_llm_simplification,
    )

    title_map = {
        "low_model_confidence": f"Uncertain AI result in Zone {body.zone_id}",
        "conflicting_evidence": f"Conflicting crop & soil signals in Zone {body.zone_id}",
        "unexplained_growth_change": f"Unexplained growth decline in Zone {body.zone_id}",
        "recurring_anomaly": f"Recurring anomaly in Zone {body.zone_id}",
        "human_verification_request": f"Inspection requested for Zone {body.zone_id}",
    }

    now = _now_iso()
    inquiry_row = {
        "id": inq_id,
        "field_id": body.field_id,
        "crop_id": body.crop_id,
        "zone_id": body.zone_id,
        "scan_id": body.scan_id,
        "inquiry_type": inq_type,
        "title": title_map.get(inq_type, f"Field inquiry for Zone {body.zone_id}"),
        "description": trigger_reason,
        "trigger_reason": trigger_reason,
        "priority": priority,
        "priority_explanation": priority_expl,
        "status": "pending",
        "latitude": body.latitude,
        "longitude": body.longitude,
        "location_accuracy": body.location_accuracy,
        "location_source": body.location_source or ("unavailable" if body.latitude is None else "scan_gps"),
        "location_captured_at": body.location_captured_at,
        "reasoning_trace": trace,
        "is_demo": body.is_demo,
        "created_by": user.fid,
        "created_at": now,
        "updated_at": now,
    }

    DB().table("field_inquiries").insert(inquiry_row).execute()
    if ev_rows:
        DB().table("field_inquiry_evidence").insert(ev_rows).execute()
    if questions:
        DB().table("field_inquiry_questions").insert(questions).execute()

    # Persist initial image references as attachments if provided
    for img in (body.image_references or []):
        if isinstance(img, dict) and img.get("storage_path"):
            DB().table("field_inquiry_attachments").insert({
                "id": str(uuid.uuid4()),
                "inquiry_id": inq_id,
                "uploaded_by": user.fid,
                "storage_bucket": img.get("storage_bucket") or "scan-images",
                "storage_path": str(img["storage_path"]),
                "file_type": img.get("file_type") or "image",
                "caption": img.get("caption") or "Scan evidence image",
                "metadata": img.get("metadata") or {},
                "created_at": now,
            }).execute()

    source = user.role if body.force_human_request else "ai"
    record_audit_event(
        inquiry_id=inq_id,
        actor_id=user.fid,
        actor_role=user.role,
        action_type="inquiry_created",
        event_source=source,
        new_value={"inquiry_type": inq_type, "priority": priority, "status": "pending", "is_demo": body.is_demo},
        reason=trigger_reason,
        request_id=req_id,
    )
    record_audit_event(
        inquiry_id=inq_id,
        actor_id=user.fid,
        actor_role=user.role,
        action_type="checklist_generated",
        event_source="system",
        new_value={"question_count": len(questions)},
        request_id=req_id,
    )

    return {
        "triggered": True,
        "deduplicated": False,
        "inquiry": inquiry_row,
        "evidence": ev_rows,
        "questions": questions,
        "indicators": indicators,
    }


@router.get("")
def list_inquiries(
    status: Optional[str] = Query(default=None),
    priority: Optional[str] = Query(default=None),
    field_id: Optional[int] = Query(default=None),
    include_demo: bool = Query(default=True),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: AuthUser = Depends(get_current_user),
):
    """List inquiries accessible to the current user with summary counts."""
    field_ids = _list_accessible_field_ids(user)
    if field_id is not None:
        field_row = _load_field_or_404(field_id)
        assert_field_access(user, field_row)
        field_ids = [field_id]

    fields_res = DB().table("fields").select("fieldid,name,crop_type").execute()
    field_map = {int(f["fieldid"]): f for f in (fields_res.data or [])}

    all_rows = DB().table("field_inquiries").select("*").order("created_at", desc=True).execute().data or []
    accessible = [
        r for r in all_rows
        if (
            int(r["field_id"]) in field_ids
            or (user.role == "operator" and str(r.get("assigned_to") or "") == user.fid)
            or user.role == "admin"
        )
        and (include_demo or not r.get("is_demo", False))
    ]

    summary = {
        "total": len(accessible),
        "pending": sum(1 for r in accessible if r.get("status") == "pending"),
        "assigned": sum(1 for r in accessible if r.get("status") == "assigned"),
        "in_progress": sum(1 for r in accessible if r.get("status") == "in_progress"),
        "awaiting_verification": sum(1 for r in accessible if r.get("status") == "awaiting_verification"),
        "high_priority": sum(1 for r in accessible if r.get("priority") in ("high", "critical")),
        "inspected": sum(1 for r in accessible if r.get("status") in ("in_progress", "awaiting_verification", "verified")),
        "resolved": sum(1 for r in accessible if r.get("status") in ("verified", "resolved")),
        "archived": sum(1 for r in accessible if r.get("status") == "archived"),
    }

    filtered = accessible
    if status and status != "all":
        filtered = [r for r in filtered if r.get("status") == status]
    if priority:
        filtered = [r for r in filtered if r.get("priority") == priority]

    page = [_enrich_inquiry_summary(r, field_map) for r in filtered[offset: offset + limit]]
    return {"items": page, "total": len(filtered), "summary": summary}


@router.get("/{inquiry_id}")
def get_inquiry_detail(inquiry_id: str, user: AuthUser = Depends(get_current_user)):
    """Return complete inquiry investigation: overview, evidence, questions, responses, conflicts, attachments, timeline."""
    inquiry, field_row = _load_inquiry_and_check_access(inquiry_id, user)

    evidence = (
        DB().table("field_inquiry_evidence").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    )
    questions = (
        DB()
        .table("field_inquiry_questions")
        .select("*")
        .eq("inquiry_id", inquiry_id)
        .order("question_order")
        .execute()
        .data
        or []
    )
    responses = (
        DB().table("field_inquiry_responses").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    )
    attachments = (
        DB().table("field_inquiry_attachments").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    )
    audit_logs = (
        DB()
        .table("field_inquiry_audit_logs")
        .select("*")
        .eq("inquiry_id", inquiry_id)
        .order("created_at")
        .execute()
        .data
        or []
    )
    comparisons, conflicts = compute_response_comparison(questions, responses)

    return {
        "inquiry": {
            **inquiry,
            "field_name": field_row.get("name"),
            "crop_name": field_row.get("crop_type"),
            "field_boundary": field_row.get("boundary_geojson"),
            "field_lat": field_row.get("lat"),
            "field_long": field_row.get("long"),
        },
        "evidence": evidence,
        "questions": questions,
        "responses": responses,
        "response_comparison": comparisons,
        "conflicts": conflicts,
        "attachments": attachments,
        "timeline": audit_logs,
    }


@router.get("/{inquiry_id}/questions")
def get_inquiry_questions(inquiry_id: str, user: AuthUser = Depends(get_current_user)):
    _load_inquiry_and_check_access(inquiry_id, user)
    questions = (
        DB()
        .table("field_inquiry_questions")
        .select("*")
        .eq("inquiry_id", inquiry_id)
        .order("question_order")
        .execute()
        .data
        or []
    )
    return {"inquiry_id": inquiry_id, "items": questions}


@router.post("/{inquiry_id}/responses")
def submit_inquiry_responses(
    inquiry_id: str,
    body: SubmitResponsesRequest,
    request: Request,
    user: AuthUser = Depends(get_current_user),
):
    """Submit farmer or operator checklist responses without overwriting other users' answers."""
    inquiry, _ = _load_inquiry_and_check_access(inquiry_id, user)
    if inquiry.get("status") in ("rejected", "cancelled", "archived"):
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "inquiry_closed", "message": f"Cannot submit responses when status is '{inquiry.get('status')}'."}},
        )

    questions = (
        DB().table("field_inquiry_questions").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    )
    valid_qids = {str(q["id"]) for q in questions}
    existing_responses = (
        DB().table("field_inquiry_responses").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    )

    req_id = _request_id(request)
    saved: List[Dict[str, Any]] = []
    now = _now_iso()

    for item in body.responses:
        if item.question_id not in valid_qids:
            raise HTTPException(
                status_code=400,
                detail={"error": {"code": "invalid_question", "message": f"Question {item.question_id} does not belong to inquiry."}},
            )

        prior_user_rows = [
            r for r in existing_responses
            if str(r.get("question_id")) == item.question_id
            and str(r.get("submitted_by")) == user.fid
            and r.get("is_latest", True)
        ]
        next_version = 1
        old_val = None
        if prior_user_rows:
            prev = prior_user_rows[-1]
            next_version = int(prev.get("version", 1)) + 1
            old_val = {"selected_answer": prev.get("selected_answer"), "additional_notes": prev.get("additional_notes")}
            DB().table("field_inquiry_responses").update({"is_latest": False}).eq("id", prev["id"]).execute()

        row = {
            "id": str(uuid.uuid4()),
            "inquiry_id": inquiry_id,
            "question_id": item.question_id,
            "submitted_by": user.fid,
            "submitted_by_role": user.role,
            "selected_answer": item.selected_answer,
            "additional_notes": item.additional_notes,
            "inspection_latitude": item.inspection_latitude,
            "inspection_longitude": item.inspection_longitude,
            "device_metadata": item.device_metadata or {},
            "version": next_version,
            "is_latest": True,
            "submitted_at": body.client_submitted_at or now,
        }
        DB().table("field_inquiry_responses").insert(row).execute()
        saved.append(row)

        action_type = "response_edited" if prior_user_rows else (
            "operator_response_submitted" if user.role == "operator" else "farmer_response_submitted"
        )
        record_audit_event(
            inquiry_id=inquiry_id,
            actor_id=user.fid,
            actor_role=user.role,
            action_type=action_type,
            event_source=user.role,
            old_value=old_val,
            new_value={"question_id": item.question_id, "selected_answer": item.selected_answer, "version": next_version},
            related_entity_id=row["id"],
            request_id=req_id,
        )

    all_responses = DB().table("field_inquiry_responses").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    comparisons, conflicts = compute_response_comparison(questions, all_responses)
    if conflicts:
        record_audit_event(
            inquiry_id=inquiry_id,
            actor_id=user.fid,
            actor_role=user.role,
            action_type="conflict_detected",
            event_source="system",
            new_value={"conflict_count": len(conflicts), "conflicts": conflicts},
            reason="Farmer and operator responses differ on one or more checklist questions.",
            request_id=req_id,
        )

    # Advance status from pending/assigned -> in_progress
    if inquiry.get("status") in ("pending", "assigned"):
        DB().table("field_inquiries").update({"status": "in_progress", "updated_at": now}).eq("id", inquiry_id).execute()
        record_audit_event(
            inquiry_id=inquiry_id,
            actor_id=user.fid,
            actor_role=user.role,
            action_type="status_changed",
            event_source="system",
            old_value={"status": inquiry.get("status")},
            new_value={"status": "in_progress"},
            reason="Automatically moved to in_progress after checklist response submission.",
            request_id=req_id,
        )

    return {
        "inquiry_id": inquiry_id,
        "saved_count": len(saved),
        "responses": saved,
        "conflicts": conflicts,
        "response_comparison": comparisons,
    }


@router.post("/{inquiry_id}/attachments")
async def upload_inquiry_attachment(
    inquiry_id: str,
    request: Request,
    file: UploadFile = File(...),
    response_id: Optional[str] = Form(default=None),
    caption: Optional[str] = Form(default=None),
    user: AuthUser = Depends(get_current_user),
):
    """Upload inspection photo/attachment reference for an inquiry."""
    _load_inquiry_and_check_access(inquiry_id, user)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail={"error": {"code": "empty_file", "message": "Uploaded file is empty."}})

    ext = (file.filename or "photo.jpg").rsplit(".", 1)[-1].lower()
    storage_path = f"inquiries/{inquiry_id}/{uuid.uuid4()}.{ext}"
    bucket = "inquiry-attachments"
    try:
        DB().storage().from_(bucket).upload(storage_path, content)
    except Exception:
        # In test/offline environments without live Supabase storage, keep path reference
        pass

    att = {
        "id": str(uuid.uuid4()),
        "inquiry_id": inquiry_id,
        "response_id": response_id,
        "uploaded_by": user.fid,
        "storage_bucket": bucket,
        "storage_path": storage_path,
        "file_type": file.content_type or "image/jpeg",
        "caption": caption,
        "metadata": {"filename": file.filename, "size_bytes": len(content)},
        "created_at": _now_iso(),
    }
    DB().table("field_inquiry_attachments").insert(att).execute()
    record_audit_event(
        inquiry_id=inquiry_id,
        actor_id=user.fid,
        actor_role=user.role,
        action_type="image_uploaded",
        event_source=user.role,
        new_value={"attachment_id": att["id"], "storage_path": storage_path},
        related_entity_id=att["id"],
        request_id=_request_id(request),
    )
    return {"attachment": att}


@router.patch("/{inquiry_id}/status")
def update_inquiry_status(
    inquiry_id: str,
    body: UpdateStatusRequest,
    request: Request,
    user: AuthUser = Depends(get_current_user),
):
    """Validate and apply inquiry status lifecycle transitions with immutable audit logging."""
    inquiry, _ = _load_inquiry_and_check_access(inquiry_id, user)
    current = str(inquiry.get("status") or "pending")
    target = body.status

    if target == current:
        return {"inquiry": inquiry}
    if target not in VALID_TRANSITIONS.get(current, set()):
        raise HTTPException(
            status_code=400,
            detail={"error": {"code": "invalid_transition", "message": f"Cannot transition from '{current}' to '{target}'."}},
        )

    # Role-based permission checks for privileged transitions
    if target in ("verified", "resolved", "rejected") and user.role not in ("operator", "admin"):
        raise HTTPException(
            status_code=403,
            detail={"error": {"code": "forbidden", "message": "Only operators or admins can verify, resolve, or reject inquiries."}},
        )

    now = _now_iso()
    patch: Dict[str, Any] = {"status": target, "updated_at": now}
    if target == "resolved":
        patch["resolved_at"] = now
    if target == "archived":
        patch["archived_at"] = now

    DB().table("field_inquiries").update(patch).eq("id", inquiry_id).execute()

    action_type = {
        "verified": "inquiry_verified",
        "resolved": "inquiry_resolved",
        "archived": "inquiry_archived",
    }.get(target, "status_changed")

    record_audit_event(
        inquiry_id=inquiry_id,
        actor_id=user.fid,
        actor_role=user.role,
        action_type=action_type,
        event_source=user.role,
        old_value={"status": current},
        new_value={"status": target},
        reason=body.reason or body.resolution_notes,
        request_id=_request_id(request),
    )

    if target in ("verified", "resolved"):
        write_memory(
            fieldid=int(inquiry["field_id"]),
            fid=str(inquiry.get("created_by") or user.fid),
            event_type="verification",
            payload={
                "inquiry_id": inquiry_id,
                "scan_id": inquiry.get("scan_id"),
                "zone_id": inquiry.get("zone_id"),
                "inquiry_type": inquiry.get("inquiry_type"),
                "status": target,
                "verification_source": f"{user.role}_verified",
                "verified_by": user.fid,
                "notes": body.resolution_notes or body.reason,
                "is_demo": bool(inquiry.get("is_demo", False)),
            },
        )

    updated = {**inquiry, **patch}
    return {"inquiry": updated}


@router.patch("/{inquiry_id}/assign")
def assign_inquiry(
    inquiry_id: str,
    body: AssignInquiryRequest,
    request: Request,
    user: AuthUser = Depends(require_role("operator", "admin")),
):
    """Assign an inquiry to an operator."""
    inquiry, _ = _load_inquiry_and_check_access(inquiry_id, user)
    now = _now_iso()
    old_assigned = inquiry.get("assigned_to")
    old_status = inquiry.get("status")

    DB().table("field_inquiry_assignments").insert({
        "id": str(uuid.uuid4()),
        "inquiry_id": inquiry_id,
        "assigned_user_id": body.assigned_to,
        "assigned_by": user.fid,
        "assigned_at": now,
        "assignment_status": "active",
    }).execute()

    new_status = "assigned" if old_status == "pending" else old_status
    DB().table("field_inquiries").update({
        "assigned_to": body.assigned_to,
        "status": new_status,
        "updated_at": now,
    }).eq("id", inquiry_id).execute()

    record_audit_event(
        inquiry_id=inquiry_id,
        actor_id=user.fid,
        actor_role=user.role,
        action_type="inquiry_assigned",
        event_source=user.role,
        old_value={"assigned_to": old_assigned, "status": old_status},
        new_value={"assigned_to": body.assigned_to, "status": new_status},
        reason=body.reason,
        request_id=_request_id(request),
    )
    return {"inquiry_id": inquiry_id, "assigned_to": body.assigned_to, "status": new_status}


@router.post("/{inquiry_id}/reassess")
def reassess_inquiry(
    inquiry_id: str,
    body: ReassessInquiryRequest,
    request: Request,
    user: AuthUser = Depends(get_current_user),
):
    """Re-evaluate AI + human observations, preserve original AI, and update Field Memory."""
    inquiry, _ = _load_inquiry_and_check_access(inquiry_id, user)
    evidence = DB().table("field_inquiry_evidence").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    questions = DB().table("field_inquiry_questions").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    responses = DB().table("field_inquiry_responses").select("*").eq("inquiry_id", inquiry_id).execute().data or []
    attachments = DB().table("field_inquiry_attachments").select("*").eq("inquiry_id", inquiry_id).execute().data or []

    summary = reassess_inquiry_evidence(
        inquiry=inquiry,
        evidence_rows=evidence,
        questions=questions,
        responses=responses,
        attachments=attachments,
        notes=body.notes,
    )

    now = _now_iso()
    new_status = inquiry.get("status")
    if summary["conflict_count"] > 0:
        new_status = "awaiting_verification"
    elif body.mark_verified and user.role in ("operator", "admin"):
        new_status = "verified"

    DB().table("field_inquiries").update({
        "reassessment_summary": summary,
        "status": new_status,
        "updated_at": now,
    }).eq("id", inquiry_id).execute()

    record_audit_event(
        inquiry_id=inquiry_id,
        actor_id=user.fid,
        actor_role=user.role,
        action_type="ai_reassessment_executed",
        event_source="ai",
        new_value={"conflict_count": summary["conflict_count"], "status": new_status},
        reason=summary["updated_explanation"],
        request_id=_request_id(request),
    )

    # Update Field Memory immediately with human observation (never claiming ML retraining)
    write_memory(
        fieldid=int(inquiry["field_id"]),
        fid=str(inquiry.get("created_by") or user.fid),
        event_type="finding",
        payload={
            "inquiry_id": inquiry_id,
            "scan_id": inquiry.get("scan_id"),
            "zone_id": inquiry.get("zone_id"),
            "source": "human_observation_reassessment",
            "origin": "measured" if inquiry.get("scan_id") else "human_observation",
            "farmer_indicators": summary["farmer_reported_indicators"],
            "operator_indicators": summary["operator_observed_indicators"],
            "status": new_status,
            "is_demo": bool(inquiry.get("is_demo", False)),
        },
    )

    return {"inquiry_id": inquiry_id, "status": new_status, "reassessment": summary}


@router.get("/{inquiry_id}/timeline")
@router.get("/{inquiry_id}/audit-logs")
def get_inquiry_timeline(inquiry_id: str, user: AuthUser = Depends(get_current_user)):
    _load_inquiry_and_check_access(inquiry_id, user)
    logs = (
        DB()
        .table("field_inquiry_audit_logs")
        .select("*")
        .eq("inquiry_id", inquiry_id)
        .order("created_at")
        .execute()
        .data
        or []
    )
    return {"inquiry_id": inquiry_id, "items": logs, "total": len(logs)}


@router.post("/demo/seed")
def seed_demo_inquiry(
    request: Request,
    field_id: Optional[int] = Query(default=None),
    simulate_recurring: bool = Query(default=False),
    user: AuthUser = Depends(get_current_user),
):
    """Create a clearly labelled DEMO inquiry using the real backend engine."""
    target_field_id = field_id
    if target_field_id is None:
        fields = DB().table("fields").select("*").eq("fid", user.fid).limit(1).execute().data or []
        if fields:
            target_field_id = int(fields[0]["fieldid"])
        else:
            ins = DB().table("fields").insert({
                "fid": user.fid,
                "name": "North Potato Plot",
                "lat": 25.9512,
                "long": 82.1844,
                "area_ha": 1.6,
                "crop_type": "Potato",
                "variety": "Kufri Jyoti",
            }).execute()
            target_field_id = int((ins.data or [{"fieldid": 1}])[0]["fieldid"])

    if simulate_recurring:
        write_memory(
            fieldid=target_field_id,
            fid=user.fid,
            event_type="zone_scores",
            payload={
                "zone_priorities": [{"zone_id": "B5", "priority": 0.62, "band": "review"}],
                "origin": "captured",
                "is_demo": True,
            },
        )
        write_memory(
            fieldid=target_field_id,
            fid=user.fid,
            event_type="zone_scores",
            payload={
                "zone_priorities": [{"zone_id": "B5", "priority": 0.68, "band": "review"}],
                "origin": "captured",
                "is_demo": True,
            },
        )

    req_body = GenerateInquiryRequest(
        field_id=target_field_id,
        zone_id="B5",
        inquiry_type="recurring_anomaly" if simulate_recurring else "conflicting_evidence",
        latitude=25.95142,
        longitude=82.18465,
        location_accuracy=4.5,
        location_source="drone_gps",
        location_captured_at=_now_iso(),
        aerial_analysis={
            "anomaly_score": 0.72,
            "canopy_cover": 0.54,
            "previous_canopy_cover": 0.74,
            "change_score": 0.24,
            "exg_mean": 58.2,
            "vari_mean": 0.09,
            "source": "stage1_aerial",
            "captured_at": _now_iso(),
        },
        closeup_analysis={
            "model_id": "ixrbhii/potato-disease-convnext",
            "predicted_class": "Early Blight",
            "model_score": 0.41,
            "inference_status": "uncertain",
            "class_scores": [
                {"label": "Early Blight", "score": 0.41},
                {"label": "Healthy", "score": 0.34},
                {"label": "Late Blight", "score": 0.25},
            ],
            "image_quality": {"passed": True, "blur_score": 145.0},
            "capture_timestamp": _now_iso(),
        },
        soil_data={
            "ph": 6.4,
            "nitrogen": 210,
            "phosphorus": 28,
            "potassium": 195,
            "moisture_pct": 42.0,
            "source": "soil_health_card",
            "observed_at": _now_iso(),
        },
        weather_data={
            "rainfall_mm": 4.2,
            "humidity_pct": 64.0,
            "temperature_c": 26.5,
            "weather_risk": 0.22,
            "source": "open_meteo",
            "observed_at": _now_iso(),
        },
        historical_scans=[{"canopy_cover": 0.74, "anomaly_score": 0.18, "captured_at": _now_iso()}],
        is_demo=True,
        use_llm_simplification=False,
    )
    return generate_inquiry(req_body, request, user)


@router.post("/demo/reset")
def reset_demo_inquiries(user: AuthUser = Depends(get_current_user)):
    """Delete all DEMO inquiries belonging to the current user's fields."""
    field_ids = _list_accessible_field_ids(user)
    rows = DB().table("field_inquiries").select("id,field_id,is_demo").eq("is_demo", True).execute().data or []
    deleted = 0
    for r in rows:
        if int(r["field_id"]) in field_ids or user.role == "admin":
            DB().table("field_inquiries").delete().eq("id", r["id"]).execute()
            deleted += 1
    return {"reset": True, "deleted_demo_inquiries": deleted}
