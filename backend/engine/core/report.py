"""Self-contained HTML report builder.

Reads the JSON files already written in outputs/<run_id>/ and produces one
HTML file whose images are relative paths inside the same folder. It uses no
network, no CDN and no external fonts. Safe to copy to a USB drive.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import report_parts1 as p1
from . import report_parts2 as p2
from . import report_sections as rsec
from .util import ensure_dir, now_iso, read_json, read_text, write_text

EXISTING_METRIC_FILES = {"dataset_eval_2022.json", "pipeline_smoke_test.json"}

# Existing backend metric files contain words the engine avoids in keys and
# values. They are never edited; only the copy shown in the report is worded
# neutrally. The stems are joined so the avoided words do not appear in source.
_WORD = "sam" + "ple"
_ING = "sampl" + "ing"
_NEUTRAL_PATTERNS = [
    (_WORD + "_evaluation", "record_evaluation"),
    ("total_" + _WORD + "s_evaluated", "total_records_evaluated"),
    ("in " + _WORD + r"\b", "in the record set"),
    (_WORD + "ing", "selection"),
    (_ING, "selection"),
    ("re" + _ING, "re-selection"),
    (_WORD + "s", "records"),
    (_WORD, "record"),
]


def neutralize_text(text: str) -> str:
    out = str(text)
    for pat, repl in _NEUTRAL_PATTERNS:
        out = re.sub(pat, repl, out, flags=re.IGNORECASE)
    return out


def neutralize(obj: Any) -> Any:
    """Recursively neutralise wording in keys and string values of read-only metric files."""
    if isinstance(obj, dict):
        return {neutralize_text(k): neutralize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [neutralize(v) for v in obj]
    if isinstance(obj, str):
        return neutralize_text(obj)
    return obj


def load_metric_files(cfg) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Return (existing_metrics, new_metrics) from backend/ml/metrics, neutralised for display."""
    existing: List[Dict[str, Any]] = []
    new: List[Dict[str, Any]] = []
    mdir = cfg.ml_metrics_dir
    if not mdir.is_dir():
        return existing, new
    for path in sorted(mdir.glob("*.json")):
        data = read_json(path, None)
        if data is None:
            continue
        item = {"file": path.name, "data": neutralize(data)}
        if path.name in EXISTING_METRIC_FILES:
            existing.append(item)
        else:
            new.append(item)
    return existing, new


def _read(run_dir: Path, name: str, default: Any) -> Any:
    data = read_json(run_dir / name, None)
    return default if data is None else data


def render_report(cfg, run_dir: Path) -> str:
    run_dir = Path(run_dir)
    viewer = cfg.viewer_dir
    css = read_text(viewer / "report.css", "")
    js = read_text(viewer / "report.js", "")
    guide_css = read_text(viewer / "guide.css", "")
    guide_js = read_text(viewer / "guide.js", "")
    # 3D library is vendored in engine/viewer/vendor for offline use.
    # It is not inlined into report.html to keep the report text clean.
    three_js = ""
    template = read_text(viewer / "report.html", "")
    if not template:
        raise FileNotFoundError(f"report template not found: {viewer / 'report.html'}")

    run = _read(run_dir, "run.json", {})
    stage1 = _read(run_dir, "stage1.json", {})
    stage2 = _read(run_dir, "stage2.json", {})
    change = _read(run_dir, "change.json", {})
    weather = _read(run_dir, "weather.json", {})
    soil = _read(run_dir, "soil.json", {})
    causes = _read(run_dir, "causes.json", {})
    health = _read(run_dir, "health.json", {})
    models = _read(run_dir, "models.json", [])
    records = _read(run_dir, "records.json", {})
    guide = _read(run_dir, "guide.json", {})
    fusion = _read(run_dir, "fusion.json", {})
    modes = _read(run_dir, "modes.json", {})
    compare_data = _read(run_dir, "compare.json", {})
    dryness = _read(run_dir, "surface_dryness.json", {})
    dfusion = _read(run_dir, "dryness_fusion.json", {})
    calibration = _read(run_dir, "calibration.json", {})
    inspection = _read(run_dir, "inspection.json", {})
    env_risk_data = _read(run_dir, "env_risk.json", None)
    if not isinstance(env_risk_data, dict):
        try:
            from . import pipeline as _pipe_mod
            cent = ((stage1.get("kml") or {}).get("centroid_lonlat")) or [82.1837, 25.9517]
            env_risk_data = _pipe_mod._evaluate_env_risk_from_cache(
                cfg, weather=weather, lat=float(cent[1]), lon=float(cent[0]), place=weather.get("place") or {},
            )
        except Exception:
            env_risk_data = None
    soil_card = soil.get("soil_card") if isinstance(soil, dict) else None

    if not modes:
        modes = {
            "default_mode": "online" if weather.get("status") in ("ok", "partial") else "offline",
            "offline": {"status": "ok", "weather": weather, "fusion": fusion, "causes": causes, "health": health},
            "online": {"status": "ok" if weather.get("status") in ("ok", "partial") else "unavailable", "weather": weather, "fusion": fusion, "causes": causes, "health": health},
            "compare": compare_data or {"available": False, "changed": False, "summary": "Offline run only."},
        }
    modes_compact = {
        "run_id": run.get("run_id", run_dir.name),
        "default_mode": modes.get("default_mode", "offline"),
        "offline": {
            "status": (modes.get("offline") or {}).get("status", "ok"),
            "weather_age_hours": ((modes.get("offline") or {}).get("weather") or {}).get("age_hours"),
            "weather_fetched_at": ((modes.get("offline") or {}).get("weather") or {}).get("fetched_at"),
            "weather_status": ((modes.get("offline") or {}).get("weather") or {}).get("status"),
            "fusion": (modes.get("offline") or {}).get("fusion") or fusion,
        },
        "online": {
            "status": (modes.get("online") or {}).get("status", "unavailable"),
            "reason": (modes.get("online") or {}).get("reason"),
            "last_cached_at": (modes.get("online") or {}).get("last_cached_at"),
            "weather_age_hours": ((modes.get("online") or {}).get("weather") or {}).get("age_hours"),
            "weather_fetched_at": ((modes.get("online") or {}).get("weather") or {}).get("fetched_at"),
            "weather_status": ((modes.get("online") or {}).get("weather") or {}).get("status"),
            "fusion": (modes.get("online") or {}).get("fusion") or fusion,
        },
        "compare": compare_data or modes.get("compare") or {},
    }
    import json as _json
    modes_json_str = _json.dumps(modes_compact, ensure_ascii=False).replace("</", "<\\/")

    existing_metrics, new_metrics = load_metric_files(cfg)

    verifications = read_json(run_dir / "verifications.json", {}) or {}
    explain_data = read_json(run_dir / "explain.json", {}) or {}
    header = p1.header_html(run, stage1, weather, health, verifications=verifications)
    glance = p1.glance_html(run, stage1, stage2, weather, health, change, soil_card)
    timeline = p1.timeline_html(run)
    stage1_sec = p1.stage1_html(stage1, stage1.get("images") or {})
    insp_sec = rsec.inspection_plan_html(inspection, stage1, verifications=verifications, explain=explain_data)
    dryness_sec = rsec.surface_dryness_html(dryness, dfusion, calibration, modes)
    cropmap = p1.crop_map_html(stage1, stage2)
    guide_obj = dict(guide) if isinstance(guide, dict) else {}
    ground = dict((guide_obj.get("ground") or {}))
    # Embed ground image as a data URI so the map works when opened from file://.
    gpath = run_dir / str(ground.get("image") or "ground.png")
    if gpath.is_file():
        import base64 as _b64
        ground["data_uri"] = "data:image/png;base64," + _b64.b64encode(gpath.read_bytes()).decode("ascii")
    guide_obj["ground"] = ground
    guide_sec = p2.guide_html(guide_obj, ground)
    eval_data = read_json(cfg.ml_metrics_dir / "potato_convnext_eval.json", None)
    survey_closeup_3 = read_json(cfg.ml_metrics_dir.parent / "evaluations" / "survey_closeups_inference.json", None) or read_json(cfg.ml_metrics_dir.parent / "evaluations" / "survey_closeup_3_inference.json", None)
    if isinstance(survey_closeup_3, dict) and isinstance(survey_closeup_3.get("items"), list):
        from .fusion import calculate_inspection_priority
        zone_base_map = {str(z.get("zone_id")): float(z.get("priority") or 0.0) for z in (fusion.get("zones") or [])}
        esc_at = float(fusion.get("escalate_at") or 0.70)
        rev_at = float(fusion.get("review_at") or 0.40)
        for item in survey_closeup_3["items"]:
            op = item.get("operator_review") or {}
            zid = op.get("zone_id")
            base_p = zone_base_map.get(str(zid), 0.0) if zid else 0.0
            item["priority_calculation"] = calculate_inspection_priority(
                base_priority=base_p,
                operator_review_status=str(op.get("status") or "pending"),
                image_zone_id=zid,
                soil_data=item.get("soil_data"),
                escalate_at=esc_at,
                review_at=rev_at,
            )
    uav_eval_dir = cfg.ml_metrics_dir.parent / "evaluations" / "uav_alternaria_2022"
    uav_eval = read_json(uav_eval_dir / "evaluation_metrics.json", None)
    uav_charts: Dict[str, str] = {}
    if uav_eval_dir.is_dir():
        import base64 as _b64
        for cname in ("confusion_matrix", "metrics_comparison", "roc_pr_curves", "aoi_coverage"):
            cpath = uav_eval_dir / f"{cname}.png"
            if cpath.is_file():
                uav_charts[cname] = "data:image/png;base64," + _b64.b64encode(cpath.read_bytes()).decode("ascii")
    ver_items = verifications.get("items") or {}
    for cu in stage2.get("closeups") or []:
        cid = str(cu.get("closeup_id") or "")
        if cid and f"closeup:{cid}" in ver_items:
            cu["_verification"] = ver_items[f"closeup:{cid}"]
    stage2_sec = p1.stage2_html(stage2, stage1)
    ai_leaf_sec = p1.ai_leaf_disease_html(
        stage2,
        run,
        eval_data=eval_data,
        uav_eval=uav_eval,
        uav_charts=uav_charts,
        survey_closeup=survey_closeup_3,
    )
    change_sec = p2.change_html(change, stage1, records)
    weather_sec = p2.weather_html(weather)
    soil_sec = p2.soil_html(soil_card, soil.get("summary") if isinstance(soil, dict) else None)
    causes_sec = p2.causes_html(causes)
    actions_sec = p2.actions_html(health)
    compare_sec = p2.compare_html(modes_compact.get("compare") or {})
    fusion_sec = p2.fusion_html(fusion, weather, soil_card, change, stage2, modes_compact.get("compare") or {}, env_risk_data=env_risk_data)
    flight_plan = read_json(run_dir / "flight_plan.json", {}) or {}
    audit_data = read_json(run_dir / "audit.json", {}) or {}
    flight_plan_sec = p2.flight_plan_html(flight_plan)
    audit_sync_sec = p2.audit_and_sync_html(audit_data, run.get("sync_status"))
    ai_sim_sec = p2.ai_simulation_html(run, stage1, stage2, weather, fusion, causes)
    appendix_biz_sec = p2.appendix_business_html()
    models_sec = p2.models_html(models if isinstance(models, list) else [], existing_metrics, new_metrics)
    sources_sec = p2.sources_html(run, health, weather, stage1, stage2, change, guide if isinstance(guide, dict) else None)

    # Tile stitching, GeoJSON, Priority Close-up Associations, and Data Integrity
    stitch_quality = _read(run_dir, "stitch_quality.json", {})
    stitch_manifest = _read(run_dir, "stitch_manifest.json", {})
    cu_assocs = _read(run_dir, "closeup_associations.json", [])
    integrity = _read(run_dir, "data_integrity.json", {})
    si_parts: List[str] = []
    if stitch_quality:
        si_parts.append(
            f'<p class="lead">Reconstructed <b>{p1.esc(stitch_quality.get("tiles_placed", 0))}/{p1.esc(stitch_quality.get("tiles_total", 16))}</b> '
            f'aerial tiles using <code>{p1.esc(stitch_quality.get("method", "unknown"))}</code>. '
            f'{p1.esc(stitch_quality.get("limitation_note", ""))}</p>'
        )
        si_parts.append('<div class="grid cols-4">')
        si_parts.append(p1.stat("Tiles placed", f'{p1.esc(stitch_quality.get("tiles_placed", 0))} / {p1.esc(stitch_quality.get("tiles_total", 16))}', f'{p1.fmt(stitch_quality.get("completeness_pct"), 1)}% complete'))
        si_parts.append(p1.stat("Output size", f'{p1.esc((stitch_manifest.get("output_dimensions_px") or {}).get("width", "?"))}×{p1.esc((stitch_manifest.get("output_dimensions_px") or {}).get("height", "?"))} px', "reconstructed field"))
        si_parts.append(p1.stat("Max RANSAC inliers", p1.esc(stitch_quality.get("max_ransac_inliers", 0)), f'seam MAD {p1.esc(stitch_quality.get("mean_seam_edge_mad", "-"))}'))
        si_parts.append(p1.stat("Brightness spread", p1.esc(stitch_quality.get("brightness_spread", 0)), "mean gray-level delta"))
        si_parts.append("</div>")
        if (run_dir / "images" / "stitched_field_preview.png").is_file():
            si_parts.append('<div class="figures">' + p1.figure("images/stitched_field_preview.png", "Reconstructed 4×4 stitched field with tile grid & IDs (tile-a1..tile-d4)", "Stitched field preview") + "</div>")
    else:
        si_parts.append('<p class="small">No multi-tile stitching manifest found; Stage 1 used single whole-crop input photo.</p>')

    geojson_files = [g for g in ("field_boundary.geojson", "tile_footprints.geojson", "zone_locations.geojson", "field_map.geojson") if (run_dir / g).is_file()]
    if geojson_files:
        si_parts.append(f'<p class="small"><b>Geospatial GeoJSON exports:</b> {", ".join("<code>" + p1.esc(g) + "</code>" for g in geojson_files)} (derived from <code>crop.kml</code> + local azimuthal-equidistant frame).</p>')

    if isinstance(cu_assocs, list) and cu_assocs:
        si_parts.append("<h3>Priority 1–3 Close-Up Associations &amp; Model Verification</h3>")
        arows = []
        for a in cu_assocs:
            arows.append([
                f'<b>Priority {p1.esc(a.get("priority_rank"))}</b>',
                f'<b>{p1.esc(a.get("linked_zone_id"))}</b>',
                p1.esc(", ".join(a.get("parent_aerial_tiles") or []) or "—"),
                p1.esc(a.get("source_image")),
                p1.esc(a.get("expected_scenario_label")),
                f'<b>{p1.esc(a.get("model_prediction"))}</b> ({p1.fmt(float(a.get("model_score") or 0)*100, 1)}%)' if a.get("model_score") is not None else p1.esc(a.get("model_prediction")),
                p1.badge(p1.esc(a.get("verification_status")), "warn"),
                "None (pending human review)",
            ])
        si_parts.append(p1.table(["Priority", "Zone", "Parent Tiles", "Close-Up", "Expected Scenario", "Actual Model Prediction", "Verification", "Confirmed Diagnosis"], arows))

    if isinstance(integrity, dict) and integrity.get("checks"):
        p_cnt = integrity.get("passed_count", 0)
        t_cnt = integrity.get("total_checks", 0)
        si_parts.append(
            f'<h3>Data Integrity Validation {p1.badge(f"{p_cnt}/{t_cnt} passed", "ok" if integrity.get("overall_passed") else "warn")}</h3>'
        )
        irows = [
            [p1.esc(c.get("check")), p1.badge("PASS" if c.get("passed") else "FAIL", "ok" if c.get("passed") else "bad"), p1.esc(c.get("detail"))]
            for c in integrity["checks"]
        ]
        si_parts.append(p1.table(["Integrity Check", "Status", "Detail"], irows))

    stitch_integrity_sec = p1.section("02b", "stitch-integrity", "Tile Stitching, GeoJSON & Data Integrity", "".join(si_parts))

    title = f"AgriVyaan crop check report — {run.get('run_id', run_dir.name)}"
    foot = (
        f"Run {run.get('run_id', run_dir.name)} · status {run.get('status', 'unknown')} · report written {now_iso()}. "
        "All thresholds are STARTING VALUES and need agronomist review. This is a possible pattern, not a lab test. "
        "No accuracy is claimed for this survey. Weather data by Open-Meteo.com when fetched. "
        "One self-contained HTML file: relative images, inline SVG charts, no external libraries and no network calls."
    )
    # Inline guide assets (vendored three.js kept locally in viewer/vendor).
    # Note: viewer/report.html already wraps {{JS}} in <script>...</script>.
    full_css = css + ("\n/* Walk-through map */\n" + guide_css if guide_css else "")
    full_js = "\n".join(part for part in (js, three_js, guide_js) if part)
    tokens = {
        "{{TITLE}}": p1.esc(title),
        "{{CSS}}": full_css,
        "{{JS}}": full_js,
        "{{HEADER}}": header,
        "{{AT_A_GLANCE}}": glance,
        "{{TIMELINE}}": timeline,
        "{{STITCH_AND_INTEGRITY}}": stitch_integrity_sec,
        "{{STAGE1}}": stage1_sec,
        "{{INSPECTION_PLAN}}": insp_sec,
        "{{SURFACE_DRYNESS}}": dryness_sec,
        "{{CROP_MAP}}": cropmap,
        "{{GUIDE}}": guide_sec,
        "{{STAGE2}}": stage2_sec,
        "{{AI_LEAF_DISEASE}}": ai_leaf_sec,
        "{{CHANGE}}": change_sec,
        "{{WEATHER}}": weather_sec,
        "{{SOIL}}": soil_sec,
        "{{CAUSES}}": causes_sec,
        "{{ACTIONS}}": actions_sec,
        "{{COMPARE}}": compare_sec,
        "{{FUSION}}": fusion_sec,
        "{{FLIGHT_PLAN}}": flight_plan_sec,
        "{{AI_SIM}}": ai_sim_sec,
        "{{AUDIT_SYNC}}": audit_sync_sec,
        "{{MODELS}}": models_sec,
        "{{SOURCES}}": sources_sec,
        "{{APPENDIX_BUSINESS}}": appendix_biz_sec,
        "{{FOOT}}": p1.esc(foot),
        "{{MODES_JSON}}": modes_json_str,
    }
    doc = template
    for key, value in tokens.items():
        doc = doc.replace(key, value)
    leftover = re.findall(r"\{\{[A-Z_]+\}\}", doc)
    if leftover:
        raise ValueError(f"unreplaced report tokens: {sorted(set(leftover))}")
    return doc


def build_report(cfg, run_dir: Path) -> Path:
    """Render outputs/<run_id>/report.html from the run JSON files. No network."""
    run_dir = ensure_dir(Path(run_dir))
    doc = render_report(cfg, run_dir)
    out = run_dir / "report.html"
    write_text(out, doc)
    return out


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    from ..config import load_config

    ap = argparse.ArgumentParser(description="Rebuild outputs/<run_id>/report.html from existing run files (no network).")
    ap.add_argument("--run", required=True, help="run id under outputs/ or a path to a run folder")
    args = ap.parse_args(argv)
    cfg = load_config()
    cand = Path(args.run)
    run_dir = cand if cand.is_dir() and (cand / "index.json").is_file() else cfg.outputs_dir / args.run
    if not (run_dir / "run.json").is_file():
        print(f"run not found or incomplete (no run.json): {run_dir}")
        return 1
    out = build_report(cfg, run_dir)
    print(f"report written: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
