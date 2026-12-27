from datetime import datetime, timezone
from html import escape
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse

from app.config import get_settings
from app.db import DB
from app.deps import AuthUser, assert_farmer_owns_field, get_current_user, require_operator_or_admin
from app.services.memory import write_memory

router = APIRouter(prefix="/reports", tags=["reports"])


def _build_ai_classification_section(
    field_id: Any,
    disease_records: Optional[List[Dict[str, Any]]] = None,
    *,
    model_ready: bool = True,
) -> Dict[str, Any]:
    """Build the AI Leaf Disease Classification section for a crop check report."""
    records = list(disease_records or [])
    if not records:
        if not model_ready:
            status_message = "AI classification unavailable."
            inference_status = "model_unavailable"
        else:
            status_message = "Model inference not performed."
            inference_status = "not_performed"
        return {
            "section_title": "AI Leaf Disease Classification",
            "model_name": "ConvNeXt-Small Potato Disease Classifier",
            "model_id": "ixrbhii/potato-disease-convnext",
            "inference_status": inference_status,
            "status_message": status_message,
            "image_analysed": None,
            "predicted_class": None,
            "model_score": None,
            "class_scores": [],
            "image_quality": None,
            "aoi_association": None,
            "verification_status": "pending",
            "records": [],
            "limitations": [
                "Supports potato leaf close-ups only (Early Blight, Healthy, Late Blight).",
                "Model predictions are not a confirmed diagnosis and require operator verification.",
                "Author reported 96.0% test accuracy (247 held-out images) is not AgriVyaan field accuracy.",
            ],
        }

    latest = records[0]
    inf_status = str(latest.get("inference_status") or "not_performed")
    if inf_status == "model_unavailable":
        status_message = "AI classification unavailable."
    elif inf_status == "uncertain":
        status_message = "Insufficient evidence for reliable classification."
    elif inf_status in ("rejected_quality", "invalid_image"):
        status_message = "Image quality is insufficient. Capture a focused potato leaf photograph in good daylight."
    elif inf_status == "not_performed":
        status_message = "Model inference not performed."
    else:
        status_message = f"Possible classification: {latest.get('predicted_class') or 'Unknown'} (verification {latest.get('verification_status', 'pending')})."

    return {
        "section_title": "AI Leaf Disease Classification",
        "model_name": "ConvNeXt-Small Potato Disease Classifier",
        "model_id": latest.get("model_id") or "ixrbhii/potato-disease-convnext",
        "model_revision": latest.get("model_revision"),
        "inference_status": inf_status,
        "status_message": status_message,
        "image_analysed": latest.get("image_storage_path") or latest.get("id") or "submitted_leaf_image",
        "predicted_class": latest.get("predicted_class"),
        "model_score": latest.get("model_score"),
        "class_scores": latest.get("class_scores") or [],
        "image_quality": latest.get("quality_status") or latest.get("image_quality"),
        "aoi_association": latest.get("aoi_id") or "unassigned",
        "verification_status": latest.get("verification_status") or "pending",
        "records": records,
        "limitations": [
            "Supports potato leaf close-ups only (Early Blight, Healthy, Late Blight).",
            "Do not treat model confidence as disease severity or field accuracy.",
            "Operator verification is required before treatment decisions.",
            "Author reported 96.0% test accuracy (247 held-out images) is not AgriVyaan field accuracy.",
        ],
    }


def _fetch_field_disease_records(field_id: Any) -> List[Dict[str, Any]]:
    settings = get_settings()
    if not settings.supabase_configured or field_id is None:
        return []
    try:
        res = (
            DB()
            .table("leaf_disease_classifications")
            .select("*")
            .eq("field_id", field_id)
            .order("created_at", desc=True)
            .limit(10)
            .execute()
        )
        return res.data or []
    except Exception:
        return []


def _build_report_json(
    scan: Dict[str, Any],
    field: Dict[str, Any],
    *,
    disease_records: Optional[List[Dict[str, Any]]] = None,
    model_ready: bool = True,
) -> Dict[str, Any]:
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
    ai_section = _build_ai_classification_section(
        field.get("fieldid") or scan.get("fieldid"),
        disease_records=disease_records,
        model_ready=model_ready,
    )
    return {
        "report_version": "1.1",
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
        "ai_leaf_disease_classification": ai_section,
        "next_steps": [
            "Operator will verify flagged zones and any close-up leaf classifications.",
            "If verified, follow the advice shown in your report.",
            "Do not apply chemicals without local guidance.",
        ],
        "soil_summary": "See soil health section for latest verified soil card.",
        "environmental_risk_fusion": summary.get("environmental_risk_fusion") or {
            "overall_environmental_risk": "risk unknown",
            "rainfall_forecast": {"available": False, "next_24h_rain_mm": None, "next_48h_rain_mm": None},
            "sachet_feed": {"data_status": "unavailable", "is_stale": True},
            "matched_alerts": [],
            "advisories": [],
        },
        "growth_stage": None,
        "neighbour_note": "Nearby reports are anonymised.",
        "limitation": "This is a possible pattern checked by an operator, not a lab test.",
        "is_demo": bool(summary.get("is_demo", False)),
    }


def render_report_html(report: Dict[str, Any]) -> str:
    """Render a self-contained HTML crop check report from a report record."""
    rj = report.get("report_json") or {}
    field = rj.get("field") or {}
    scan = rj.get("scan") or {}
    cards = rj.get("problem_cards") or []
    ai_sec = rj.get("ai_leaf_disease_classification") or _build_ai_classification_section(
        field.get("fieldid")
    )
    next_steps = rj.get("next_steps") or []

    def _e(v: Any) -> str:
        return escape("" if v is None else str(v), quote=True)

    zone_rows = "".join(
        f"<tr><td>{_e(c.get('zone_id'))}</td><td>{_e(c.get('label'))}</td>"
        f"<td>{_e(c.get('strength'))}</td><td>{_e(c.get('priority'))}</td>"
        f"<td>{_e(', '.join(c.get('why') or []))}</td><td>{_e(c.get('verification'))}</td></tr>"
        for c in cards
    ) or '<tr><td colspan="6">No escalated or review-band aerial zones in this scan.</td></tr>'

    class_scores = ai_sec.get("class_scores") or []
    score_rows = "".join(
        f"<tr><td>{_e(cs.get('label'))}</td><td>{float(cs.get('score', 0)) * 100:.2f}%</td></tr>"
        for cs in class_scores
    ) or '<tr><td colspan="2">No class scores recorded.</td></tr>'

    lim_items = "".join(f"<li>{_e(x)}</li>" for x in (ai_sec.get("limitations") or []))
    step_items = "".join(f"<li>{_e(x)}</li>" for x in next_steps)

    # Load measured ConvNeXt evaluation if available
    from pathlib import Path as _Path
    import json as _json
    eval_html = ""
    eval_path = _Path(__file__).resolve().parents[2] / "ml" / "metrics" / "potato_convnext_eval.json"
    if eval_path.is_file():
        try:
            ev_data = _json.loads(eval_path.read_text(encoding="utf-8"))
            uav = ev_data.get("uav_field_patch_evaluation") or {}
            uav_m = uav.get("metrics") or {}
            cu = ev_data.get("closeup_survey_evaluation") or {}
            cu_rows_html = "".join(
                f"<tr><td>{_e(r.get('image'))}</td><td>{_e((r.get('quality') or {}).get('status'))}</td>"
                f"<td>{_e((r.get('prediction') or {}).get('predicted_class') or 'N/A')}</td>"
                f"<td>{_e((r.get('prediction') or {}).get('model_score') or 'N/A')}</td>"
                f"<td>{_e((r.get('prediction') or {}).get('inference_time_ms') or 'N/A')} ms</td></tr>"
                for r in (cu.get("results") or [])
            )
            eval_html = f"""
  <div class="card" id="model-evaluation">
    <h2>Model Evaluation (Measured &amp; Author Benchmark)</h2>
    <p class="muted">Author benchmark: 96.0% accuracy, 0.971 Macro F1 on 247 held-out leaf images (NOT AgriVyaan field accuracy).</p>
    <div class="meta">
      <div class="kv"><div class="k">UAV Patch Dataset</div><div class="v">{_e(uav_m.get('total_images', 0))} images</div></div>
      <div class="kv"><div class="k">Measured Accuracy</div><div class="v">{float(uav_m.get('accuracy', 0)) * 100:.2f}%</div></div>
      <div class="kv"><div class="k">Mean Latency (CPU)</div><div class="v">{_e(uav.get('mean_inference_time_ms', 0))} ms</div></div>
    </div>
    <h3 style="margin-top:14px;">Close-up Survey Image Test</h3>
    <table><thead><tr><th>Image</th><th>Quality</th><th>Predicted Class</th><th>Score</th><th>Latency</th></tr></thead><tbody>{cu_rows_html}</tbody></table>
  </div>"""
        except Exception:
            eval_html = ""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgriVyaan Crop Check Report — {_e(field.get('name') or report.get('report_id'))}</title>
<style>
  :root {{ --bg:#f7f9f7; --card:#ffffff; --fg:#18221b; --muted:#5a685e; --border:#d7e2d9; --accent:#236b3c; --warn:#b45309; }}
  body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background:var(--bg); color:var(--fg); margin:0; padding:24px; line-height:1.5; }}
  .wrap {{ max-width:960px; margin:0 auto; display:grid; gap:16px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:12px; padding:20px; }}
  h1,h2,h3 {{ margin:0 0 10px 0; }}
  .meta {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:10px; }}
  .kv {{ background:#f2f6f3; padding:10px 12px; border-radius:8px; }}
  .kv .k {{ font-size:12px; color:var(--muted); text-transform:uppercase; }}
  .kv .v {{ font-weight:600; margin-top:2px; }}
  table {{ width:100%; border-collapse:collapse; margin-top:8px; }}
  th,td {{ text-align:left; padding:8px 10px; border-bottom:1px solid var(--border); font-size:14px; }}
  th {{ background:#f2f6f3; font-weight:600; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; font-weight:600; background:#e6f4ea; color:var(--accent); }}
  .warn {{ background:#fef3c7; color:var(--warn); padding:10px 12px; border-radius:8px; margin-top:8px; }}
  ul {{ margin:8px 0 0 18px; }}
  .muted {{ color:var(--muted); font-size:13px; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <h1>AgriVyaan Crop Check Report</h1>
    <p class="muted">Report ID: {_e(report.get('report_id'))} · Status: <span class="badge">{_e(report.get('status'))}</span></p>
    <div class="meta">
      <div class="kv"><div class="k">Field</div><div class="v">{_e(field.get('name') or 'Unknown')}</div></div>
      <div class="kv"><div class="k">Crop</div><div class="v">{_e(field.get('crop_type') or 'Unknown')}</div></div>
      <div class="kv"><div class="k">Area (ha)</div><div class="v">{_e(field.get('area_ha'))}</div></div>
      <div class="kv"><div class="k">Scan Status</div><div class="v">{_e(scan.get('status'))}</div></div>
    </div>
  </div>

  <div class="card">
    <h2>Stage 1: Aerial Vegetation Anomaly Findings</h2>
    <p class="muted">Aerial vegetation indices (ExG, VARI, HSV) identify anomalous Areas of Interest (AOIs) for targeted inspection. They do not confirm disease.</p>
    <table>
      <thead><tr><th>Zone / AOI</th><th>Pattern</th><th>Strength</th><th>Priority</th><th>Signals</th><th>Verification</th></tr></thead>
      <tbody>{zone_rows}</tbody>
    </table>
  </div>

  <div class="card" id="ai-leaf-disease-classification">
    <h2>AI Leaf Disease Classification</h2>
    <div class="warn"><strong>Status:</strong> {_e(ai_sec.get('status_message'))}</div>
    <div class="meta" style="margin-top:12px;">
      <div class="kv"><div class="k">Model Name</div><div class="v">{_e(ai_sec.get('model_name'))}</div></div>
      <div class="kv"><div class="k">Model ID</div><div class="v">{_e(ai_sec.get('model_id'))}</div></div>
      <div class="kv"><div class="k">Inference Status</div><div class="v">{_e(ai_sec.get('inference_status'))}</div></div>
      <div class="kv"><div class="k">Image Analysed</div><div class="v">{_e(ai_sec.get('image_analysed') or 'None')}</div></div>
      <div class="kv"><div class="k">Predicted Class</div><div class="v">{_e(ai_sec.get('predicted_class') or 'N/A')}</div></div>
      <div class="kv"><div class="k">Model Score</div><div class="v">{_e(ai_sec.get('model_score') if ai_sec.get('model_score') is not None else 'N/A')}</div></div>
      <div class="kv"><div class="k">Image Quality</div><div class="v">{_e(ai_sec.get('image_quality') or 'N/A')}</div></div>
      <div class="kv"><div class="k">AOI Association</div><div class="v">{_e(ai_sec.get('aoi_association') or 'None')}</div></div>
      <div class="kv"><div class="k">Verification Status</div><div class="v">{_e(ai_sec.get('verification_status'))}</div></div>
    </div>
    <h3 style="margin-top:14px;">Class Scores</h3>
    <table>
      <thead><tr><th>Class</th><th>Score</th></tr></thead>
      <tbody>{score_rows}</tbody>
    </table>
    <h3 style="margin-top:14px;">Limitations</h3>
    <ul class="muted">{lim_items}</ul>
  </div>
  {eval_html}

  <div class="card" id="environmental-risk-fusion">
    <h2>Environmental Risk Fusion (Open-Meteo + NDMA SACHET)</h2>
    <p><strong>Overall Status:</strong> <span class="badge">{_e((rj.get('environmental_risk_fusion') or {}).get('overall_environmental_risk', 'risk unknown'))}</span>
       · <strong>Feed:</strong> {_e((((rj.get('environmental_risk_fusion') or {}).get('sachet_feed') or {}).get('data_status', 'unavailable')))}
       · <strong>Next 24h Rain:</strong> {_e((((rj.get('environmental_risk_fusion') or {}).get('rainfall_forecast') or {}).get('next_24h_rain_mm') or 'N/A'))} mm</p>
    <ul>{"".join(f"<li><b>{_e(a.get('rule'))}</b>: {_e(a.get('suggested_action'))} (Reason: {_e(a.get('reason'))})</li>" for a in ((rj.get('environmental_risk_fusion') or {}).get('advisories') or [])) or "<li>No active hazard advisories or data unavailable (risk unknown).</li>"}</ul>
    <p>{_e(rj.get('soil_summary'))}</p>
    <p class="muted">{_e(rj.get('neighbour_note'))}</p>
  </div>

  <div class="card">
    <h2>Recommended Next Steps</h2>
    <ul>{step_items}</ul>
    <p class="muted" style="margin-top:12px;">{_e(rj.get('limitation'))}</p>
  </div>
</div>
</body>
</html>"""


@router.post("/generate/{scan_id}", status_code=201)
def generate_report(scan_id: str, user: AuthUser = Depends(require_operator_or_admin)):
    scan_res = DB().table("scans").select("*").eq("scan_id", scan_id).limit(1).execute()
    scans = scan_res.data or []
    if not scans:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Scan not found"}})
    scan = scans[0]
    field_res = DB().table("fields").select("*").eq("fieldid", scan["fieldid"]).limit(1).execute()
    field = (field_res.data or [{}])[0]

    from app.services.ml.potato_classifier import get_potato_classifier

    disease_records = _fetch_field_disease_records(scan.get("fieldid"))
    model_ready = get_potato_classifier().is_loaded
    report_json = _build_report_json(
        scan, field, disease_records=disease_records, model_ready=model_ready
    )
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


@router.get("/{report_id}/html", response_class=HTMLResponse)
def get_report_html(report_id: str, user: AuthUser = Depends(get_current_user)):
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
    return HTMLResponse(content=render_report_html(report))
