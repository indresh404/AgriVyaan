"""AgriVyaan Field Inquiry Engine — deterministic trigger, explanation, checklist & reassessment."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.config import get_settings
from app.db import DB
from app.services.disease_kb import map_model_label
from app.services.memory import write_memory

OPEN_STATUSES = ("pending", "assigned", "in_progress", "awaiting_verification")

VALID_TRANSITIONS: Dict[str, set[str]] = {
    "pending": {"assigned", "in_progress", "awaiting_verification", "rejected", "cancelled", "archived"},
    "assigned": {"in_progress", "awaiting_verification", "rejected", "cancelled", "archived"},
    "in_progress": {"awaiting_verification", "verified", "rejected", "cancelled", "archived"},
    "awaiting_verification": {"in_progress", "verified", "rejected", "resolved", "archived"},
    "verified": {"resolved", "in_progress", "archived"},
    "resolved": {"in_progress", "archived"},
    "rejected": {"in_progress", "archived"},
    "cancelled": {"archived"},
    "archived": set(),
}

ANSWER_OPTIONS = ["Yes", "No", "Not sure", "Not applicable"]


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def record_audit_event(
    *,
    inquiry_id: str,
    actor_id: Optional[str],
    actor_role: str,
    action_type: str,
    event_source: str,
    old_value: Optional[Dict[str, Any]] = None,
    new_value: Optional[Dict[str, Any]] = None,
    related_entity_id: Optional[str] = None,
    reason: Optional[str] = None,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    row = {
        "id": str(uuid.uuid4()),
        "inquiry_id": inquiry_id,
        "actor_id": actor_id,
        "actor_role": actor_role,
        "action_type": action_type,
        "old_value": old_value,
        "new_value": new_value,
        "event_source": event_source,
        "related_entity_id": related_entity_id,
        "reason": reason,
        "request_id": request_id,
        "created_at": _now_iso(),
    }
    res = DB().table("field_inquiry_audit_logs").insert(row).execute()
    return (res.data or [row])[0]


def count_measured_zone_anomalies(field_id: int, zone_id: str, *, is_demo: bool = False) -> int:
    """Count actual measured scans in crop_memory where zone_id showed an anomaly.

    Excludes manually entered historical notes (`origin == 'entered'`).
    """
    res = (
        DB()
        .table("crop_memory")
        .select("*")
        .eq("fieldid", field_id)
        .in_("event_type", ["zone_scores", "finding"])
        .execute()
    )
    count = 0
    for row in res.data or []:
        payload = row.get("payload") or {}
        if bool(payload.get("is_demo", False)) != bool(is_demo):
            continue
        if payload.get("origin") == "entered":
            continue
        if row.get("event_type") == "zone_scores":
            for zp in payload.get("zone_priorities") or []:
                if str(zp.get("zone_id")) == str(zone_id) and float(zp.get("priority", 0.0)) >= 0.40:
                    count += 1
        elif row.get("event_type") == "finding":
            if str(payload.get("zone_id")) == str(zone_id) and payload.get("status") != "rejected":
                count += 1
    return count


def evaluate_inquiry_trigger(
    *,
    field_id: int,
    zone_id: str,
    aerial: Dict[str, Any],
    closeup: Dict[str, Any],
    soil: Dict[str, Any],
    weather: Dict[str, Any],
    historical_scans: List[Dict[str, Any]],
    requested_type: Optional[str] = None,
    force_human_request: bool = False,
    reason_override: Optional[str] = None,
    is_demo: bool = False,
) -> Tuple[bool, Optional[str], str, List[str]]:
    """Evaluate deterministic trigger rules.

    Returns: (should_trigger, inquiry_type, human_readable_reason, triggered_indicators)
    """
    settings = get_settings()
    indicators: List[str] = []

    anomaly_score = _to_float(aerial.get("anomaly_score"))
    canopy_cover = _to_float(aerial.get("canopy_cover"))
    change_score = _to_float(aerial.get("change_score"))
    model_score = _to_float(closeup.get("model_score"))
    inference_status = str(closeup.get("inference_status") or "not_performed")
    predicted_class = closeup.get("predicted_class")
    class_scores = closeup.get("class_scores") or []
    quality_passed = (closeup.get("image_quality") or {}).get("passed")

    # Check top-2 probability margin for ambiguity
    ambiguous_margin = False
    if isinstance(class_scores, list) and len(class_scores) >= 2:
        sorted_scores = sorted(
            [float(c.get("score", 0.0)) for c in class_scores if isinstance(c, dict)],
            reverse=True,
        )
        if len(sorted_scores) >= 2 and (sorted_scores[0] - sorted_scores[1]) < 0.15:
            ambiguous_margin = True

    soil_suitable = _is_soil_suitable(soil)
    weather_risk = _to_float(weather.get("weather_risk"))
    weather_explains = weather_risk is not None and weather_risk >= 0.55

    memory_recurrence = count_measured_zone_anomalies(field_id, zone_id, is_demo=is_demo)
    hist_anomalies = sum(
        1 for h in historical_scans
        if h.get("origin") != "entered" and (_to_float(h.get("anomaly_score")) or 0.0) >= 0.40
    )
    recurrence_count = max(memory_recurrence, hist_anomalies)

    if force_human_request or requested_type == "human_verification_request":
        indicators.append("manual_verification_request")
        reason = reason_override or (
            f"An operator or agronomist requested a direct ground verification for Zone {zone_id}."
        )
        return True, "human_verification_request", reason, indicators

    # Trigger B: Conflicting evidence
    has_veg_decline = (
        (anomaly_score is not None and anomaly_score >= 0.45)
        or (change_score is not None and change_score >= settings.change_worsen_threshold)
    )
    closeup_healthy_conflict = (
        predicted_class and str(predicted_class).lower() == "healthy"
        and anomaly_score is not None and anomaly_score >= 0.50
    )
    if (has_veg_decline and soil_suitable and not weather_explains) or closeup_healthy_conflict:
        if has_veg_decline:
            indicators.append("vegetation_decline_detected")
        if soil_suitable:
            indicators.append("soil_within_normal_range")
        if not weather_explains:
            indicators.append("weather_does_not_explain_change")
        if closeup_healthy_conflict:
            indicators.append("aerial_vs_closeup_conflict")
        reason = reason_override or (
            f"AgriVyaan noticed declining or weak vegetation in Zone {zone_id}, "
            "but available soil and weather information does not fully explain the change."
        )
        if requested_type is None or requested_type == "conflicting_evidence":
            return True, "conflicting_evidence", reason, indicators

    # Trigger C: Unexplained growth change across scans
    if (change_score is not None and change_score >= settings.change_worsen_threshold) or (
        len(historical_scans) >= 1 and canopy_cover is not None and _canopy_dropped(canopy_cover, historical_scans)
    ):
        if inference_status in ("not_performed", "uncertain", "model_unavailable") or not predicted_class:
            indicators.append("multi_scan_vegetation_drop")
            indicators.append("no_confirmed_cause")
            reason = reason_override or (
                f"Vegetation coverage in Zone {zone_id} has decreased compared to earlier scans, "
                "and current evidence does not identify a clear cause."
            )
            if requested_type is None or requested_type == "unexplained_growth_change":
                return True, "unexplained_growth_change", reason, indicators

    # Trigger D: Recurring anomaly across measured scans
    if recurrence_count >= 2 and (anomaly_score is None or anomaly_score >= 0.35):
        indicators.append(f"recurring_measured_anomaly_count_{recurrence_count}")
        reason = reason_override or (
            f"Zone {zone_id} has shown unusual crop conditions across {recurrence_count} measured scans. "
            "Ground inspection is needed to confirm the underlying cause."
        )
        if requested_type is None or requested_type == "recurring_anomaly":
            return True, "recurring_anomaly", reason, indicators

    # Trigger A: Low model confidence (only when corroborated by aerial signal, quality issue, or ambiguity)
    low_conf = (
        inference_status == "uncertain"
        or (model_score is not None and model_score < settings.disease_confidence_threshold)
        or ambiguous_margin
        or quality_passed is False
    )
    corroborated = (
        (anomaly_score is not None and anomaly_score >= 0.35)
        or ambiguous_margin
        or quality_passed is False
        or not soil
    )
    if low_conf and corroborated:
        indicators.append("low_closeup_model_confidence")
        if ambiguous_margin:
            indicators.append("ambiguous_class_scores")
        if quality_passed is False:
            indicators.append("insufficient_image_quality")
        reason = reason_override or (
            f"The close-up crop analysis for Zone {zone_id} did not reach high confidence "
            f"({round(model_score * 100) if model_score is not None else 'N/A'}%). "
            "A closer check is needed before drawing any conclusion."
        )
        return True, "low_model_confidence", reason, indicators

    return False, None, "Evidence thresholds for generating a field inquiry were not met.", indicators


def calculate_inquiry_priority(
    *,
    anomaly_score: Optional[float],
    model_score: Optional[float],
    change_score: Optional[float],
    recurrence_count: int,
    missing_fields: List[str],
    inquiry_type: str,
) -> Tuple[str, Dict[str, Any]]:
    """Calculate inquiry priority from multiple factors (never model confidence alone)."""
    anom = _clamp01(anomaly_score if anomaly_score is not None else 0.40)
    uncertainty = _clamp01(1.0 - model_score) if model_score is not None else 0.50
    recurrence = _clamp01(recurrence_count / 3.0)
    change = _clamp01(change_score if change_score is not None else 0.25)
    evidence_gap = _clamp01(len(missing_fields) / 4.0)

    score = round(
        0.30 * anom
        + 0.20 * uncertainty
        + 0.20 * recurrence
        + 0.15 * change
        + 0.15 * evidence_gap,
        4,
    )
    if score >= 0.80:
        level = "critical"
    elif score >= 0.60:
        level = "high"
    elif score >= 0.35:
        level = "normal"
    else:
        level = "low"

    explanation = {
        "score": score,
        "level": level,
        "factors": {
            "aerial_anomaly": anom,
            "model_uncertainty": uncertainty,
            "recurrence_norm": recurrence,
            "growth_change": change,
            "evidence_gap": evidence_gap,
        },
        "summary": (
            f"Priority '{level}' (score {score}) based on anomaly severity ({anom:.2f}), "
            f"uncertainty ({uncertainty:.2f}), recurrence ({recurrence_count} scan(s)), "
            f"and {len(missing_fields)} missing evidence field(s)."
        ),
    }
    return level, explanation


def build_reasoning_trace(
    *,
    zone_id: str,
    aerial: Dict[str, Any],
    closeup: Dict[str, Any],
    soil: Dict[str, Any],
    weather: Dict[str, Any],
    historical_scans: List[Dict[str, Any]],
    trigger_reason: str,
) -> List[Dict[str, Any]]:
    """Build step-by-step reasoning trace strictly from performed analyses."""
    trace: List[Dict[str, Any]] = []
    step_no = 1

    if aerial:
        anom = aerial.get("anomaly_score")
        cov = aerial.get("canopy_cover")
        trace.append({
            "step": step_no,
            "stage": "Aerial analysis",
            "status": "completed",
            "detail": (
                f"Zone {zone_id} screened"
                + (f" with anomaly score {anom}" if anom is not None else "")
                + (f" and canopy cover {cov}" if cov is not None else "")
                + "."
            ),
            "source": aerial.get("source") or "stage1_aerial_pipeline",
            "timestamp": aerial.get("captured_at") or aerial.get("timestamp"),
        })
        step_no += 1

    if closeup:
        pred = closeup.get("predicted_class") or "No prediction"
        conf = closeup.get("model_score")
        conf_str = f"{round(float(conf) * 100, 1)}%" if conf is not None else "Not available"
        trace.append({
            "step": step_no,
            "stage": "Close-up analysis",
            "status": str(closeup.get("inference_status") or "completed"),
            "detail": f"Model '{closeup.get('model_id') or 'leaf_classifier'}' output: {pred} (confidence: {conf_str}).",
            "source": closeup.get("model_id") or "stage2_closeup_classifier",
            "timestamp": closeup.get("capture_timestamp"),
        })
        step_no += 1

    if historical_scans:
        trace.append({
            "step": step_no,
            "stage": "Historical analysis",
            "status": "completed",
            "detail": f"Compared against {len(historical_scans)} previous measured scan(s) for Zone {zone_id}.",
            "source": "crop_memory",
            "timestamp": historical_scans[0].get("captured_at") if isinstance(historical_scans[0], dict) else None,
        })
        step_no += 1

    if soil or weather:
        parts = []
        if soil:
            parts.append(f"soil record ({soil.get('source', 'record')})")
        if weather:
            parts.append(f"weather data ({weather.get('source', 'open-meteo')})")
        trace.append({
            "step": step_no,
            "stage": "Soil/weather analysis",
            "status": "completed",
            "detail": f"Checked {' and '.join(parts)}; available context does not conclusively explain the condition.",
            "source": "environmental_fusion",
            "timestamp": weather.get("observed_at") or soil.get("observed_at"),
        })
        step_no += 1

    trace.append({
        "step": step_no,
        "stage": "System decision",
        "status": "inquiry_created",
        "detail": trigger_reason,
        "source": "field_inquiry_engine",
        "timestamp": _now_iso(),
    })
    return trace


def build_evidence_records(
    *,
    inquiry_id: str,
    scan_id: Optional[str],
    aerial: Dict[str, Any],
    closeup: Dict[str, Any],
    soil: Dict[str, Any],
    weather: Dict[str, Any],
    historical_scans: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Convert raw inputs into structured field_inquiry_evidence rows and missing_fields list."""
    rows: List[Dict[str, Any]] = []
    missing: List[str] = []

    if aerial:
        if aerial.get("anomaly_score") is not None:
            rows.append({
                "id": str(uuid.uuid4()),
                "inquiry_id": inquiry_id,
                "evidence_type": "camera_observation",
                "source_scan_id": scan_id,
                "metric_name": "Aerial anomaly score",
                "previous_value": str(aerial.get("previous_anomaly_score")) if aerial.get("previous_anomaly_score") is not None else None,
                "current_value": str(aerial.get("anomaly_score")),
                "unit": "0-1 index",
                "confidence": None,
                "data_source": str(aerial.get("source") or "Stage 1 aerial vision"),
                "observed_at": aerial.get("captured_at") or _now_iso(),
                "evidence_summary": f"Aerial anomaly score is {aerial.get('anomaly_score')}.",
                "metadata": {"value_origin": "measured", "exg_mean": aerial.get("exg_mean"), "vari_mean": aerial.get("vari_mean")},
            })
        if aerial.get("canopy_cover") is not None:
            rows.append({
                "id": str(uuid.uuid4()),
                "inquiry_id": inquiry_id,
                "evidence_type": "camera_observation",
                "source_scan_id": scan_id,
                "metric_name": "Vegetation canopy cover",
                "previous_value": str(aerial.get("previous_canopy_cover")) if aerial.get("previous_canopy_cover") is not None else None,
                "current_value": str(aerial.get("canopy_cover")),
                "unit": "fraction (0-1)",
                "confidence": None,
                "data_source": str(aerial.get("source") or "Stage 1 aerial vision"),
                "observed_at": aerial.get("captured_at") or _now_iso(),
                "evidence_summary": f"Canopy cover measured at {aerial.get('canopy_cover')}.",
                "metadata": {"value_origin": "measured"},
            })
    else:
        missing.append("aerial_imagery")

    if closeup and (closeup.get("predicted_class") or closeup.get("inference_status")):
        rows.append({
            "id": str(uuid.uuid4()),
            "inquiry_id": inquiry_id,
            "evidence_type": "ai_prediction",
            "source_scan_id": scan_id,
            "source_image_id": closeup.get("image_id"),
            "metric_name": "Close-up disease classifier",
            "previous_value": None,
            "current_value": str(closeup.get("predicted_class") or closeup.get("inference_status")),
            "unit": "class label",
            "confidence": _to_float(closeup.get("model_score")),
            "data_source": str(closeup.get("model_id") or "ixrbhii/potato-disease-convnext"),
            "observed_at": closeup.get("capture_timestamp") or _now_iso(),
            "evidence_summary": (
                f"Predicted '{closeup.get('predicted_class') or 'uncertain'}' "
                f"(status: {closeup.get('inference_status', 'unknown')})."
            ),
            "metadata": {"value_origin": "model_predicted", "class_scores": closeup.get("class_scores") or []},
        })
    else:
        missing.append("closeup_leaf_image")

    if soil:
        soil_summary_parts = []
        for k in ("ph", "nitrogen", "phosphorus", "potassium", "moisture_pct"):
            if soil.get(k) is not None:
                soil_summary_parts.append(f"{k}={soil[k]}")
        rows.append({
            "id": str(uuid.uuid4()),
            "inquiry_id": inquiry_id,
            "evidence_type": "soil_record",
            "metric_name": "Soil Health Card / Sensor",
            "previous_value": None,
            "current_value": ", ".join(soil_summary_parts) if soil_summary_parts else "Recorded",
            "unit": "pH / kg/ha / %",
            "confidence": None,
            "data_source": str(soil.get("source") or "soil_health"),
            "observed_at": soil.get("observed_at") or soil.get("created_at"),
            "evidence_summary": "Available soil values: " + (", ".join(soil_summary_parts) if soil_summary_parts else "within normal baseline."),
            "metadata": {"value_origin": "measured" if soil.get("source") == "sensor" else "fetched", **soil},
        })
    else:
        missing.append("soil_data")

    if weather:
        w_parts = []
        if weather.get("rainfall_mm") is not None:
            w_parts.append(f"rain={weather['rainfall_mm']}mm")
        if weather.get("humidity_pct") is not None:
            w_parts.append(f"humidity={weather['humidity_pct']}%")
        if weather.get("temperature_c") is not None:
            w_parts.append(f"temp={weather['temperature_c']}°C")
        rows.append({
            "id": str(uuid.uuid4()),
            "inquiry_id": inquiry_id,
            "evidence_type": "weather_data",
            "metric_name": "Local weather conditions",
            "previous_value": None,
            "current_value": ", ".join(w_parts) if w_parts else str(weather.get("weather_risk", "low risk")),
            "unit": "mm / % / °C",
            "confidence": None,
            "data_source": str(weather.get("source") or "Open-Meteo"),
            "observed_at": weather.get("observed_at"),
            "evidence_summary": "Recent weather: " + (", ".join(w_parts) if w_parts else "no severe weather stress indicated."),
            "metadata": {"value_origin": "fetched", **weather},
        })
    else:
        missing.append("weather_data")

    if historical_scans:
        rows.append({
            "id": str(uuid.uuid4()),
            "inquiry_id": inquiry_id,
            "evidence_type": "historical_observation",
            "metric_name": "Previous measured scans",
            "previous_value": str(historical_scans[0].get("canopy_cover") or historical_scans[0].get("anomaly_score") or "recorded"),
            "current_value": str(aerial.get("canopy_cover") or aerial.get("anomaly_score") or "current"),
            "unit": "scan comparison",
            "confidence": None,
            "data_source": "crop_memory (measured scans)",
            "observed_at": historical_scans[0].get("captured_at"),
            "evidence_summary": f"Compared against {len(historical_scans)} prior measured scan(s).",
            "metadata": {"value_origin": "historical", "count": len(historical_scans)},
        })
    else:
        missing.append("previous_measured_scan")

    return rows, missing


def generate_questions_for_inquiry(
    *,
    inquiry_id: str,
    zone_id: str,
    inquiry_type: str,
    trigger_reason: str,
    aerial: Dict[str, Any],
    closeup: Dict[str, Any],
    soil: Dict[str, Any],
    weather: Dict[str, Any],
    missing_fields: List[str],
    use_llm: bool = True,
) -> List[Dict[str, Any]]:
    """Generate 3-5 relevant checklist questions with dual-level farmer/operator explanations."""
    mapped_disease = map_model_label(closeup.get("predicted_class"))
    disease_slug = mapped_disease.get("slug") if mapped_disease.get("status") == "matched" else None
    templates = _select_question_templates(inquiry_type, disease_slug=disease_slug)

    # Build shared operator evidence snapshot from real stored inputs
    evidence_values: List[Dict[str, Any]] = [
        {
            "label": "Zone",
            "value": zone_id,
            "unit": None,
            "origin": "measured",
            "source": "field_zone_grid",
            "timestamp": aerial.get("captured_at"),
        },
        {
            "label": "Aerial anomaly score",
            "value": aerial.get("anomaly_score") if aerial.get("anomaly_score") is not None else "Not available",
            "unit": "0-1 index" if aerial.get("anomaly_score") is not None else None,
            "origin": "measured" if aerial.get("anomaly_score") is not None else "unavailable",
            "source": aerial.get("source") or "Stage 1 aerial vision",
            "timestamp": aerial.get("captured_at"),
        },
        {
            "label": "Vegetation canopy cover",
            "value": aerial.get("canopy_cover") if aerial.get("canopy_cover") is not None else "Not available",
            "unit": "fraction (0-1)" if aerial.get("canopy_cover") is not None else None,
            "origin": "measured" if aerial.get("canopy_cover") is not None else "unavailable",
            "source": aerial.get("source") or "Stage 1 aerial vision",
            "timestamp": aerial.get("captured_at"),
        },
        {
            "label": "Close-up model output",
            "value": (
                f"{closeup.get('predicted_class')} ({round(float(closeup['model_score']) * 100, 1)}%)"
                if closeup.get("predicted_class") and closeup.get("model_score") is not None
                else "Not available"
            ),
            "unit": "confidence %" if closeup.get("model_score") is not None else None,
            "origin": "model_predicted" if closeup.get("predicted_class") else "unavailable",
            "source": closeup.get("model_id") or "ConvNeXt-Small leaf classifier",
            "timestamp": closeup.get("capture_timestamp"),
        },
        {
            "label": "Soil moisture / pH",
            "value": (
                f"moisture={soil.get('moisture_pct', 'N/A')}%, pH={soil.get('ph', 'N/A')}"
                if soil else "Not available"
            ),
            "unit": "% / pH" if soil else None,
            "origin": "measured" if soil.get("source") == "sensor" else ("fetched" if soil else "unavailable"),
            "source": soil.get("source") or "soil_health",
            "timestamp": soil.get("observed_at") or soil.get("created_at"),
        },
        {
            "label": "Recent rainfall / weather",
            "value": (
                f"rainfall={weather.get('rainfall_mm', 'N/A')}mm, humidity={weather.get('humidity_pct', 'N/A')}%"
                if weather else "Not available"
            ),
            "unit": "mm / %" if weather else None,
            "origin": "fetched" if weather else "unavailable",
            "source": weather.get("source") or "Open-Meteo",
            "timestamp": weather.get("observed_at"),
        },
    ]

    questions: List[Dict[str, Any]] = []
    gen_source = "deterministic_rules"
    for idx, tpl in enumerate(templates):
        farmer_expl = tpl["farmer_explanation"].format(zone=zone_id)
        if use_llm and get_settings().llm_configured:
            # Optional safe wording simplification hook; falls back to deterministic text
            farmer_expl = _maybe_simplify_with_llm(farmer_expl, tpl["question_text"], zone_id) or farmer_expl

        operator_expl = {
            "question": tpl["question_text"],
            "why_generated": tpl["operator_why"].format(zone=zone_id),
            "evidence_values": evidence_values,
            "missing_evidence": missing_fields if missing_fields else ["None"],
            "expected_reference_note": "No crop-specific reference range enforced; compare against healthy nearby zones.",
            "how_response_helps": tpl["how_it_helps"],
            "reasoning": trigger_reason,
        }
        questions.append({
            "id": str(uuid.uuid4()),
            "inquiry_id": inquiry_id,
            "question_key": tpl["key"],
            "question_text": tpl["question_text"],
            "question_type": "single_choice",
            "question_order": idx + 1,
            "farmer_explanation": farmer_expl,
            "operator_explanation": operator_expl,
            "answer_options": ANSWER_OPTIONS,
            "required": True,
            "generation_source": gen_source,
            "question_version": 1,
            "created_at": _now_iso(),
        })
    return questions


def compute_response_comparison(
    questions: List[Dict[str, Any]],
    responses: List[Dict[str, Any]],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Build side-by-side farmer vs operator comparison and highlight conflicts."""
    latest_by_q_role: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for r in responses:
        if not r.get("is_latest", True):
            continue
        key = (str(r["question_id"]), str(r["submitted_by_role"]))
        existing = latest_by_q_role.get(key)
        if not existing or int(r.get("version", 1)) >= int(existing.get("version", 1)):
            latest_by_q_role[key] = r

    comparisons: List[Dict[str, Any]] = []
    conflicts: List[Dict[str, Any]] = []
    for q in sorted(questions, key=lambda x: x.get("question_order", 0)):
        qid = str(q["id"])
        farmer_r = latest_by_q_role.get((qid, "farmer"))
        operator_r = latest_by_q_role.get((qid, "operator")) or latest_by_q_role.get((qid, "admin"))
        has_conflict = bool(
            farmer_r and operator_r
            and farmer_r.get("selected_answer") != operator_r.get("selected_answer")
        )
        item = {
            "question_id": qid,
            "question_text": q["question_text"],
            "farmer_response": farmer_r,
            "operator_response": operator_r,
            "has_conflict": has_conflict,
            "requires_clarification": has_conflict,
        }
        comparisons.append(item)
        if has_conflict:
            conflicts.append({
                "question_id": qid,
                "question_text": q["question_text"],
                "farmer_answer": farmer_r.get("selected_answer") if farmer_r else None,
                "operator_answer": operator_r.get("selected_answer") if operator_r else None,
            })
    return comparisons, conflicts


def reassess_inquiry_evidence(
    *,
    inquiry: Dict[str, Any],
    evidence_rows: List[Dict[str, Any]],
    questions: List[Dict[str, Any]],
    responses: List[Dict[str, Any]],
    attachments: List[Dict[str, Any]],
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministically reassess AI + human evidence without altering original AI predictions."""
    comparisons, conflicts = compute_response_comparison(questions, responses)

    farmer_yes_keys: List[str] = []
    operator_yes_keys: List[str] = []
    q_by_id = {str(q["id"]): q for q in questions}

    for comp in comparisons:
        q = q_by_id.get(comp["question_id"], {})
        q_key = q.get("question_key", comp["question_id"])
        if comp["farmer_response"] and comp["farmer_response"].get("selected_answer") == "Yes":
            farmer_yes_keys.append(q_key)
        if comp["operator_response"] and comp["operator_response"].get("selected_answer") == "Yes":
            operator_yes_keys.append(q_key)

    both_yes = sorted(set(farmer_yes_keys) & set(operator_yes_keys))
    any_yes = sorted(set(farmer_yes_keys) | set(operator_yes_keys))

    findings_summary: List[str] = []
    if "insects_or_pests" in both_yes:
        findings_summary.append("Both farmer and operator reported possible insect/pest activity.")
    elif "insects_or_pests" in any_yes:
        findings_summary.append("One observer reported possible insect/pest activity.")

    if "leaf_spots_or_holes" in both_yes or "leaf_yellowing" in both_yes:
        findings_summary.append("Both observers confirmed visible leaf symptoms.")
    elif "leaf_spots_or_holes" in any_yes or "leaf_yellowing" in any_yes:
        findings_summary.append("Visible leaf symptoms were reported by one observer.")

    if "soil_dry_or_wet" in any_yes or "water_reaching" in any_yes:
        findings_summary.append("Water or soil moisture irregularity was noted during inspection.")

    if conflicts:
        recommended_next = (
            f"Farmer and operator responses differ on {len(conflicts)} question(s). "
            "Keep inquiry in verification and resolve conflicting observations before closing."
        )
        uncertainty_preserved = True
    elif len(responses) == 0:
        recommended_next = "Awaiting farmer and operator checklist responses before reassessment can conclude."
        uncertainty_preserved = True
    elif any_yes:
        recommended_next = (
            "Human observations narrow down possible causes (e.g., pest or moisture stress), "
            "but do not confirm a disease diagnosis. Request agronomist review if symptoms persist."
        )
        uncertainty_preserved = True
    else:
        recommended_next = (
            "No visible symptoms were confirmed in the checklist. Continue monitoring in the next measured scan."
        )
        uncertainty_preserved = True

    updated_explanation = (
        " ".join(findings_summary)
        if findings_summary
        else "Human responses have been recorded alongside the original AI evidence."
    )
    if notes:
        updated_explanation += f" Inspection note: {notes}"

    return {
        "reassessed_at": _now_iso(),
        "original_ai_preserved": True,
        "evidence_count": len(evidence_rows),
        "response_count": len([r for r in responses if r.get("is_latest", True)]),
        "attachment_count": len(attachments),
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "farmer_reported_indicators": farmer_yes_keys,
        "operator_observed_indicators": operator_yes_keys,
        "updated_explanation": updated_explanation,
        "recommended_next_step": recommended_next,
        "uncertainty_preserved": uncertainty_preserved,
        "disclaimer": "Human observations do not alter original AI model scores and do not constitute an automated prescription.",
    }


def _select_question_templates(
    inquiry_type: str,
    *,
    disease_slug: Optional[str] = None,
) -> List[Dict[str, str]]:
    bank = {
        "eb_brown_spots": {
            "key": "eb_brown_spots",
            "question_text": "Are there brown-black spots on the leaves?",
            "farmer_explanation": "AgriVyaan's camera check saw possible Early Blight in Zone {zone}. Checking for brown-black leaf spots helps confirm this.",
            "operator_why": "TNAU Early Blight (Alternaria solani) symptom check: brown-black necrotic angular/oval leaf spots.",
            "how_it_helps": "Verifies primary foliar lesion morphology for Early Blight.",
        },
        "eb_concentric_rings": {
            "key": "eb_concentric_rings",
            "question_text": "Do the spots have circular or concentric rings inside them?",
            "farmer_explanation": "Ring-like patterns inside leaf spots are a key sign of Early Blight in Zone {zone}.",
            "operator_why": "TNAU Early Blight diagnostic indicator: concentric rings within necrotic lesions.",
            "how_it_helps": "Distinguishes Early Blight from general nutrient burn or Late Blight.",
        },
        "eb_merging_spots": {
            "key": "eb_merging_spots",
            "question_text": "Are multiple spots merging and spreading across the leaves?",
            "farmer_explanation": "Checking if spots are joining together shows how fast the leaf stress is spreading in Zone {zone}.",
            "operator_why": "TNAU Early Blight progression check: coalescing lesions spreading across foliage.",
            "how_it_helps": "Assesses severity and foliar spread rate.",
        },
        "lb_water_soaked": {
            "key": "lb_water_soaked",
            "question_text": "Are there water-soaked spots on the leaves?",
            "farmer_explanation": "AgriVyaan's camera check saw possible Late Blight in Zone {zone}. Wet-looking spots on leaves are an early sign.",
            "operator_why": "TNAU Late Blight (Phytophthora infestans) symptom check: water-soaked foliar lesions.",
            "how_it_helps": "Identifies early Late Blight lesion onset.",
        },
        "lb_dark_enlarging": {
            "key": "lb_dark_enlarging",
            "question_text": "Are the spots enlarging and turning dark brown or black?",
            "farmer_explanation": "Late Blight spots can grow quickly and turn dark brown or black in Zone {zone}.",
            "operator_why": "TNAU Late Blight progression check: lesions enlarging to purple-brown and black.",
            "how_it_helps": "Tracks active lesion expansion.",
        },
        "lb_white_underside": {
            "key": "lb_white_underside",
            "question_text": "Is there white growth underneath the leaves?",
            "farmer_explanation": "A white fuzzy layer on the underside of leaves is an important sign to check in Zone {zone}.",
            "operator_why": "TNAU Late Blight indicator: white sporulating growth on abaxial leaf surface.",
            "how_it_helps": "Distinguishes active oomycete sporulation from Early Blight.",
        },
        "lb_dark_stems": {
            "key": "lb_dark_stems",
            "question_text": "Are stems or leaf stalks showing dark lesions or breakage?",
            "farmer_explanation": "Checking stems helps us know if the problem in Zone {zone} is affecting the whole plant.",
            "operator_why": "TNAU Late Blight severity check: petiole, rachis, and stem infection causing collapse.",
            "how_it_helps": "Evaluates systemic stem risk and urgency.",
        },
        "leaf_yellowing": {
            "key": "leaf_yellowing",
            "question_text": "Have you noticed yellowing on the leaves in this area?",
            "farmer_explanation": "AgriVyaan saw weaker green colour in Zone {zone}. Yellow leaves can point to nutrient or water stress.",
            "operator_why": "Aerial vegetation indices showed reduced greenness in Zone {zone}; ground confirmation of chlorosis is needed.",
            "how_it_helps": "Separates early chlorosis/nutrient stress from healthy canopy.",
        },
        "leaf_spots_or_holes": {
            "key": "leaf_spots_or_holes",
            "question_text": "Are there visible spots, brown patches, or holes on the leaves?",
            "farmer_explanation": "AgriVyaan needs to check if the weak growth in Zone {zone} is caused by leaf spots or chewing damage.",
            "operator_why": "Close-up confidence was insufficient or conflicted with aerial stress; physical lesion check is required.",
            "how_it_helps": "Distinguishes fungal/bacterial lesions from chewing pest damage.",
        },
        "insects_or_pests": {
            "key": "insects_or_pests",
            "question_text": "Have you noticed insects or animals damaging the plants?",
            "farmer_explanation": "AgriVyaan noticed crop growth is decreasing in Zone {zone}. Insect damage is one possible reason we want to check.",
            "operator_why": "Soil records do not explain the vegetation drop in Zone {zone}; biotic pest pressure must be checked.",
            "how_it_helps": "Identifies visible pest presence not captured by soil or weather sensors.",
        },
        "water_reaching": {
            "key": "water_reaching",
            "question_text": "Is water reaching this area properly?",
            "farmer_explanation": "Uneven watering can make plants look weak in Zone {zone} even when overall field soil looks fine.",
            "operator_why": "Localized irrigation blockage can cause zone-level stress independent of field-wide soil baseline.",
            "how_it_helps": "Rules in or out localized irrigation distribution issues.",
        },
        "soil_dry_or_wet": {
            "key": "soil_dry_or_wet",
            "question_text": "Does the soil in this area feel unusually dry or waterlogged?",
            "farmer_explanation": "AgriVyaan noticed weaker crop growth in Zone {zone}. Dry or overly wet soil can affect plant roots.",
            "operator_why": "Available soil/weather records are incomplete or do not explain Zone {zone} stress; tactile moisture check is needed.",
            "how_it_helps": "Provides direct ground truth on root-zone moisture.",
        },
        "nearby_comparison": {
            "key": "nearby_comparison",
            "question_text": "Is the crop growing normally in nearby areas around this zone?",
            "farmer_explanation": "Comparing Zone {zone} with nearby healthy plants helps us know if the issue is in one spot or spreading.",
            "operator_why": "Spatial spread comparison helps differentiate localized soil/water issues from spreading disease.",
            "how_it_helps": "Establishes spatial boundary of the anomaly.",
        },
    }

    if disease_slug == "potato-early-blight":
        keys = ["eb_brown_spots", "eb_concentric_rings", "eb_merging_spots", "nearby_comparison"]
    elif disease_slug == "potato-late-blight":
        keys = ["lb_water_soaked", "lb_dark_enlarging", "lb_white_underside", "lb_dark_stems"]
    elif inquiry_type == "low_model_confidence":
        keys = ["leaf_spots_or_holes", "leaf_yellowing", "insects_or_pests", "nearby_comparison"]
    elif inquiry_type == "conflicting_evidence":
        keys = ["leaf_yellowing", "insects_or_pests", "water_reaching", "soil_dry_or_wet", "nearby_comparison"]
    elif inquiry_type == "unexplained_growth_change":
        keys = ["leaf_spots_or_holes", "insects_or_pests", "water_reaching", "soil_dry_or_wet", "nearby_comparison"]
    elif inquiry_type == "recurring_anomaly":
        keys = ["soil_dry_or_wet", "water_reaching", "leaf_spots_or_holes", "nearby_comparison"]
    else:
        keys = ["leaf_yellowing", "leaf_spots_or_holes", "insects_or_pests", "soil_dry_or_wet"]

    return [bank[k] for k in keys]


def _maybe_simplify_with_llm(default_text: str, question_text: str, zone_id: str) -> Optional[str]:
    """Best-effort LLM wording check; never invents measurements and falls back cleanly."""
    return None


def _to_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def _is_soil_suitable(soil: Dict[str, Any]) -> bool:
    if not soil:
        return False
    ph = _to_float(soil.get("ph"))
    moisture = _to_float(soil.get("moisture_pct"))
    if ph is not None and not (5.5 <= ph <= 7.8):
        return False
    if moisture is not None and (moisture < 18.0 or moisture > 85.0):
        return False
    return True


def _canopy_dropped(current_canopy: float, historical_scans: List[Dict[str, Any]]) -> bool:
    prev_vals = [
        _to_float(h.get("canopy_cover"))
        for h in historical_scans
        if isinstance(h, dict) and h.get("origin") != "entered" and h.get("canopy_cover") is not None
    ]
    prev_vals = [v for v in prev_vals if v is not None]
    if not prev_vals:
        return False
    return (prev_vals[0] - current_canopy) >= 0.12
