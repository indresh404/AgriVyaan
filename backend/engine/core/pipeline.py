"""Analysis pipeline: inputs -> Stage 1 -> Stage 2 -> records / DB -> change,
weather from cache -> fusion -> causes -> health -> crops -> report -> manifest.

``analyze`` never touches the network. Weather comes only from the local cache
written by ``fetch-online``; no cache means "weather unknown" and all weather
rules are skipped.
"""
from __future__ import annotations

import json
import platform
import secrets
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import audit as audit_mod
from . import battery_plan as battery_mod
from . import calibration as calibration_mod
from . import causes as causes_mod
from . import change as change_mod
from . import dryness_fusion as dryness_fusion_mod
from . import explain as explain_mod
from . import fusion as fusion_mod
from . import growth as growth_mod
from . import guide as guide_mod
from . import health as health_mod
from . import inspection as inspection_mod
from . import memory as memory_mod
from . import proof as proof_mod
from . import report as report_mod
from . import stage1 as stage1_mod
from . import stage2 as stage2_mod
from . import stitch as stitch_mod
from . import surface_dryness as dryness_mod
from . import validate_run as validate_mod
from .timing import StepTimer
from .util import ensure_dir, now_iso, now_utc, parse_date, read_json, sha256_json, write_json
from ..models import inference as model_inference
from ..online import network as network_mod
from ..online import weather as weather_mod
from ..records import prepare_records
from ..store import local_db


# ---------------------------------------------------------------------------
# inputs
# ---------------------------------------------------------------------------
def _first_glob(directory: Path, pattern: str) -> Optional[Path]:
    hits = sorted(p for p in directory.glob(pattern) if p.is_file())
    return hits[0] if hits else None


def _exif(path: Path) -> Dict[str, Any]:
    """Read EXIF date fields with Pillow when present. Never raises."""
    out: Dict[str, Any] = {}
    try:
        from PIL import Image

        with Image.open(path) as im:
            ex = im.getexif() if hasattr(im, "getexif") else {}
            for tag, name in ((36867, "DateTimeOriginal"), (306, "DateTime"), (271, "Make"), (272, "Model")):
                val = ex.get(tag) if ex else None
                if val:
                    out[name] = str(val).strip("\x00 ")
    except Exception:  # noqa: BLE001
        return {}
    return out


def resolve_inputs(cfg, inputs_dir: Optional[Path] = None) -> Dict[str, Any]:
    """Locate input files inside inputs/. Missing optional files are simply absent."""
    d = Path(inputs_dir or cfg.inputs_dir)
    if not d.is_absolute():
        d = (cfg.engine_dir / d).resolve()
    dataset_dir = None
    if (d / "order.txt").is_file() and list(d.glob("tile-*.png")):
        dataset_dir = d
    elif (d / "dataset" / "order.txt").is_file() and list((d / "dataset").glob("tile-*.png")):
        dataset_dir = d / "dataset"

    full = None
    for pat in cfg.get("inputs.full_crop_globs", ["full_crop.*"]):
        full = _first_glob(d, pat)
        if full:
            break
    closeups: List[Dict[str, Any]] = []
    cu_dir = dataset_dir if dataset_dir is not None else d
    for pat in cfg.get("inputs.closeup_globs", []):
        p = _first_glob(cu_dir, pat) or _first_glob(d, pat)
        if p:
            closeups.append({"key": p.stem, "path": p, "file": p.name, "exif": _exif(p)})
    kml_path = d / str(cfg.get("inputs.kml", "crop.kml"))
    crop_json_path = d / str(cfg.get("inputs.crop_json", "crop.json"))
    crop = read_json(crop_json_path, {}) if crop_json_path.is_file() else {}
    placements_path = d / str(cfg.get("inputs.placements_json", "placements.json"))
    corners_path = d / str(cfg.get("inputs.corners_json", "corners.json"))
    neighbours_path = d / str(cfg.get("inputs.neighbours_json", "neighbours.json"))
    return {
        "dir": d,
        "dataset_dir": dataset_dir,
        "full_crop": {"path": full, "file": full.name, "exif": _exif(full)} if full else None,
        "closeups": closeups,
        "kml": {"path": kml_path, "file": kml_path.name} if kml_path.is_file() else None,
        "crop": crop or {},
        "crop_json": {"path": crop_json_path, "file": crop_json_path.name} if crop_json_path.is_file() else None,
        "placements_path": placements_path,
        "placements_file": placements_path if placements_path.is_file() else None,
        "corners_path": corners_path,
        "corners_file": corners_path if corners_path.is_file() else None,
        "neighbours_path": neighbours_path,
        "neighbours_file": neighbours_path if neighbours_path.is_file() else None,
    }


def _input_records(cfg, resolved: Dict[str, Any], *, extra: Optional[List[Dict[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Input records with sha256 and origin for run.json and manifest.json."""
    items: List[Dict[str, Any]] = []

    def add(path: Optional[Path], role: str, origin: str) -> None:
        if path is None or not Path(path).is_file():
            return
        rec = proof_mod.file_record(Path(path), cfg.engine_dir, role=role, origin=origin)
        rec["file"] = Path(path).name
        items.append(rec)

    if resolved.get("full_crop"):
        add(resolved["full_crop"]["path"], "whole-crop survey photo", "captured")
    for c in resolved.get("closeups") or []:
        add(c["path"], f"close-up photo ({c['key']})", "captured")
    if resolved.get("kml"):
        add(resolved["kml"]["path"], "crop boundary KML", "captured")
    if resolved.get("crop_json"):
        add(resolved["crop_json"]["path"], "crop details (entered)", "entered")
    add(resolved.get("placements_file"), "manual close-up placements (optional)", "entered")
    add(resolved.get("corners_file"), "matched corner points (optional)", "entered")
    add(resolved.get("neighbours_file"), "local neighbour records (optional, labelled simulated)", "entered")
    add(cfg.records_dir / "soil_card.json", "Soil Health Card baseline (entered)", "entered")
    for e in extra or []:
        items.append(e)
    return items


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def _new_run_id(now: datetime) -> str:
    return "run_" + now.strftime("%Y%m%d_%H%M%S") + "_" + secrets.token_hex(2)


def _scan_findings(run_id: str, stage1: Dict[str, Any], created_at: str) -> tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    scan_id = f"scan_{run_id}"
    zones = []
    for z in (stage1.get("zones") or {}).get("list", []):
        if z.get("no_data"):
            continue
        zones.append({k: z.get(k) for k in ("zone_id", "x_m", "y_m", "green_pct", "dry_pct", "soil_pct", "yellow_pct",
                                             "brown_pct", "exg_mean", "vari_mean", "poor_cell_count", "valid_px")})
    findings: List[Dict[str, Any]] = []
    for z in zones:
        evidence = {
            "zone_id": z["zone_id"],
            "exg_mean": 0.0 if z.get("exg_mean") is None else float(z["exg_mean"]),
            "vari_mean": 0.0 if z.get("vari_mean") is None else float(z["vari_mean"]),
            "yellow_pct": float(z.get("yellow_pct") or 0.0) / 100.0,
            "brown_pct": float(z.get("brown_pct") or 0.0) / 100.0,
            "green_pct": z.get("green_pct"),
            "dry_pct": z.get("dry_pct"),
            "poor_cell_count": z.get("poor_cell_count", 0),
            "x_m": z.get("x_m"),
            "y_m": z.get("y_m"),
        }
        findings.append({
            "finding_id": f"{scan_id}_zone_{z['zone_id']}",
            "zone_id": z["zone_id"],
            "kind": "zone",
            "label": "zone colour features (measured)",
            "score": z.get("green_pct"),
            "evidence": evidence,
            "origin": "captured",
            "created_at": created_at,
        })
    for a in stage1.get("areas") or []:
        findings.append({
            "finding_id": f"{scan_id}_area_{a['area_id']}",
            "zone_id": a.get("zone_id"),
            "area_id": a["area_id"],
            "kind": "area",
            "label": "possible weak area (not a diagnosis)",
            "score": a.get("priority_score"),
            "lng": (a.get("centroid_lonlat") or [None])[0],
            "lat": (a.get("centroid_lonlat") or [None, None])[1],
            "geometry": a.get("geojson"),
            "evidence": {
                "area_id": a["area_id"], "zone_id": a.get("zone_id"), "rank": a.get("rank"), "area_m2": a.get("area_m2"),
                "x_m": a.get("x_m"), "y_m": a.get("y_m"), "mean_green_pct": a.get("mean_green_pct"),
                "mean_dry_pct": a.get("mean_dry_pct"), "mean_brown_pct": a.get("mean_brown_pct"),
                "severity": a.get("severity"), "priority_score": a.get("priority_score"),
                "confidence": a.get("confidence"), "position_error_m": a.get("position_error_m"),
            },
            "origin": "captured",
            "created_at": created_at,
        })
    summary = {
        **(stage1.get("summary") or {}),
        "zones": zones,
        "areas": [{"area_id": a["area_id"], "zone_id": a.get("zone_id"), "area_m2": a.get("area_m2"),
                   "x_m": a.get("x_m"), "y_m": a.get("y_m"), "severity": a.get("severity"),
                   "priority_score": a.get("priority_score"), "rank": a.get("rank")} for a in (stage1.get("areas") or [])],
        "kml_acres": (stage1.get("kml") or {}).get("geodesic_area_acres"),
        "kml_area_m2": (stage1.get("kml") or {}).get("geodesic_area_m2"),
        "classes": stage1.get("classes"),
        "quality_passed": (stage1.get("quality") or {}).get("passed"),
        "georef_mode": (stage1.get("georef") or {}).get("mode"),
        "anchor_date": stage1.get("anchor_date"),
    }
    return scan_id, summary, findings


def _evaluate_env_risk_from_cache(
    cfg,
    *,
    weather: Dict[str, Any],
    lat: float,
    lon: float,
    place: Dict[str, Any],
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Evaluate Environmental Risk Fusion strictly from cached weather + cached SACHET alerts (no network)."""
    try:
        from app.services.fusion import env_risk as env_risk_mod

        cached = env_risk_mod.read_sachet_cache()
        if cached and isinstance(cached.get("alerts"), list):
            sachet_res: Dict[str, Any] = {
                "data_status": "cached",
                "is_stale": True,
                "fetched_at": cached.get("fetched_at"),
                "source_url": cached.get("source_url") or env_risk_mod.SACHET_DEFAULT_URL,
                "alerts": cached["alerts"],
                "limitation": "Cached SACHET alerts used during offline analyze; never presented as live.",
            }
        else:
            sachet_res = {
                "data_status": "unavailable",
                "is_stale": True,
                "fetched_at": None,
                "source_url": env_risk_mod.SACHET_DEFAULT_URL,
                "alerts": [],
                "limitation": env_risk_mod.ACCESS_LIMITATION_NOTE,
            }

        weather_payload: Optional[Dict[str, Any]] = None
        if (weather or {}).get("status") in ("ok", "partial"):
            rain_3d = ((weather or {}).get("indicators") or {}).get("forecast_rain_3d_mm")
            if rain_3d is not None:
                # 48h proxy distribution if raw hourly cache is not passed directly
                per_hr = float(rain_3d) / 72.0
                weather_payload = {"hourly": {"precipitation": [per_hr] * 48}}
            # Prefer exact raw forecast cache file if present
            f_file = (((weather or {}).get("cache") or {}).get("forecast") or {}).get("cache_file")
            if f_file:
                f_path = cfg.cache_dir / f_file
                if f_path.is_file():
                    raw_f = read_json(f_path, None)
                    if isinstance(raw_f, dict) and isinstance(raw_f.get("hourly"), dict):
                        weather_payload = raw_f

        return env_risk_mod.evaluate_environmental_risk_fusion(
            weather_payload=weather_payload,
            sachet_result=sachet_res,
            lat=lat,
            lon=lon,
            district=place.get("district"),
            state=place.get("state"),
            now=now,
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "overall_environmental_risk": "risk unknown",
            "rainfall_forecast": {"available": False, "next_24h_rain_mm": None, "next_48h_rain_mm": None},
            "sachet_feed": {"data_status": "unavailable", "is_stale": True, "limitation": str(exc)},
            "matched_alerts": [],
            "advisories": [],
            "disclaimer": "Environmental Risk Fusion unavailable; reporting risk unknown.",
        }


def _weather_missing(cfg, *, anchor_date: str, last_water: Optional[str], error: Optional[str] = None) -> Dict[str, Any]:
    """Fallback context used only if reading the cache fails unexpectedly."""
    now = now_utc()
    advice = weather_mod.water_advice(cfg, balance_mm=None, soil_moisture=None, forecast_rain_3d_mm=None,
                                      last_watering_date=last_water, reference_date=anchor_date)
    return {
        "origin": None, "attribution": str(cfg.get("weather.attribution", "Weather data by Open-Meteo.com")),
        "thresholds_status": "STARTING VALUES in config.yaml; rules not reviewed by an agronomist",
        "source": "Open-Meteo.com (gridded weather model data). Not an on-site measurement.",
        "status": "missing", "label": "weather unknown", "rules_skipped": True,
        "reason": "No cached weather could be read. Run fetch-online, then analyze again.",
        "fetched_at": None, "age_hours": None, "stale": False, "cache": {"forecast": None, "archive": None},
        "indicators": None, "archive_summary": None, "soil_moisture": None, "soil_temperature_c": None,
        "soil_moisture_label": "unknown", "water_advice": advice, "blight": None, "charts": None,
        "unknowns": ["weather data (not cached)"], "error": error, "now": now.isoformat(),
    }


# ---------------------------------------------------------------------------
# main analysis
# ---------------------------------------------------------------------------
def _compute_mode_bundle(
    cfg,
    *,
    run_dir: Path,
    stage1: Dict[str, Any],
    stage2: Dict[str, Any],
    change: Dict[str, Any],
    weather: Dict[str, Any],
    soil_card: Optional[Dict[str, Any]],
    stage: Dict[str, Any],
    last_checked_iso: Optional[str],
    anc_dt: str,
    neighbours_path: Optional[Path],
    model_status: List[Dict[str, Any]],
    base_inputs: List[Dict[str, Any]],
    dryness: Optional[Dict[str, Any]] = None,
    crop: Optional[Dict[str, Any]] = None,
    last_watering_date: Optional[str] = None,
    build_guide: bool = True,
) -> Dict[str, Any]:
    dfusion = dryness_fusion_mod.compute_dryness_fusion(
        cfg,
        dryness=dryness or {"usable": False, "dominant_state": "soil not visible", "zones": []},
        weather=weather,
        stage=stage,
        crop=crop,
        last_watering_date=last_watering_date,
        anchor_date=anc_dt[:10],
    )
    # Single canonical water decision: sync weather["water_advice"] with dryness_fusion
    if isinstance(weather, dict) and isinstance(dfusion, dict) and dfusion.get("action"):
        cur_wa = dict(weather.get("water_advice") or {})
        if cur_wa.get("action") and cur_wa.get("action") != dfusion.get("action"):
            cur_wa["weather_only_action"] = cur_wa.get("action")
        cur_wa["action"] = dfusion.get("action")
        cur_wa["card_label"] = dfusion.get("card_label", dfusion.get("action"))
        if dfusion.get("reason"):
            cur_wa["reason"] = dfusion.get("reason")
        cur_wa["decision_source"] = "dryness_fusion.compute_dryness_fusion"
        weather["water_advice"] = cur_wa

    fusion = fusion_mod.compute_fusion(
        cfg, stage1=stage1, change=change, weather=weather, stage=stage,
        last_checked_iso=last_checked_iso, anchor_iso=anc_dt,
        neighbours_path=neighbours_path, dryness_fusion=dfusion, soil_card=soil_card,
    )
    ctx = causes_mod.build_context(
        weather=weather, soil=soil_card, stage=stage, stage2=stage2,
        stage1=stage1, change=change, dryness=dryness, dryness_fusion=dfusion,
    )
    causes = causes_mod.evaluate_rules(cfg, ctx)
    health = health_mod.build_health(
        cfg, stage1=stage1, stage2=stage2, change=change, weather=weather, soil=soil_card,
        fusion=fusion, causes=causes, stage=stage, model_status=model_status, data_sources=base_inputs,
        dryness_fusion=dfusion,
    )
    guide_data: Dict[str, Any] = {}
    if build_guide:
        try:
            guide_data = guide_mod.build_targets(cfg, run_dir, stage1, stage2, causes, weather, dryness_fusion=dfusion)
        except Exception:  # noqa: BLE001
            guide_data = {}
    return {
        "status": "ok",
        "weather": weather,
        "dryness_fusion": dfusion,
        "fusion": fusion,
        "causes": causes,
        "health": health,
        "guide": guide_data,
    }


def analyze(
    cfg,
    *,
    run_id: Optional[str] = None,
    now: Optional[datetime] = None,
    inputs_dir: Optional[Path] = None,
    outputs_dir: Optional[Path] = None,
    offline_probe: bool = False,
    anchor_override: Optional[str] = None,
    write_report: bool = True,
    probe: bool = True,
    mode: str = "both",
    step_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    readings_path: Optional[Path] = None,
    operator_name: str = "local_operator",
    operator_role: str = "operator",
) -> Dict[str, Any]:
    """Run the analysis pipeline in ``offline``, ``online``, or ``both`` mode and write outputs/<run_id>/."""
    mode = (mode or "both").lower()
    if mode not in ("offline", "online", "both"):
        raise ValueError(f"invalid mode {mode!r}; expected offline, online, or both")
    now = now or now_utc()
    started_at = now.replace(microsecond=0).isoformat()
    rid = run_id or _new_run_id(now)
    out_root = ensure_dir(Path(outputs_dir or cfg.outputs_dir))
    run_dir = ensure_dir(out_root / rid)
    ensure_dir(run_dir / "images")
    slow_s = float(cfg.get("report.slow_step_s", 30.0))
    timer = StepTimer(slow_s)
    partial_reasons: List[str] = []
    health_mod.start_preload()

    def _emit_step(step_name: str, images: Optional[Dict[str, str]] = None) -> None:
        snap = {
            "schema": 1,
            "run_id": rid,
            "started_at": started_at,
            "finished_at": None,
            "status": "running",
            "partial_reasons": list(partial_reasons),
            "slow_step_s": slow_s,
            "timings": timer.to_list(),
            "slow_steps": [s["step"] for s in timer.slow_steps()],
        }
        write_json(run_dir / "run.json", snap)
        if step_callback is not None:
            latest = snap["timings"][-1] if snap["timings"] else {"step": step_name}
            try:
                step_callback({
                    "type": "step",
                    "run_id": rid,
                    "step": step_name,
                    "entry": latest,
                    "timings": snap["timings"],
                    "images": images or {},
                })
            except Exception:  # noqa: BLE001
                pass

    # -- inputs -------------------------------------------------------------
    with timer.step("inputs", "Read inputs, EXIF dates and SHA-256 hashes") as st:
        resolved = resolve_inputs(cfg, inputs_dir)
        if (not resolved.get("full_crop") and not resolved.get("dataset_dir")) or not resolved.get("kml"):
            raise FileNotFoundError("inputs need a full-crop photo (full_crop.*) or dataset tiles, plus crop.kml")
        crop = resolved.get("crop") or {}
        base_inputs = _input_records(cfg, resolved)
        survey_date = crop.get("survey_date")
        if anchor_override and parse_date(anchor_override):
            anchor_d = parse_date(anchor_override)
            anchor_source = "anchor date supplied on the command line"
        elif parse_date(survey_date):
            anchor_d = parse_date(survey_date)
            anchor_source = "survey_date entered in crop.json"
        else:
            anchor_d = now.date()
            anchor_source = "run date used as the as-of anchor because survey_date is unknown in crop.json"
            partial_reasons.append("survey_date is missing in inputs/crop.json; set survey_date (YYYY-MM-DD) instead of relying on run date")
        anchor_iso = anchor_d.isoformat()
        exif_dates = {k: v for k, v in ((resolved.get("full_crop") or {}).get("exif") or {}).items() if "Date" in k}
        timer.mark(st, counts={"files": len(base_inputs), "closeups": len(resolved["closeups"])},
                   detail=f"{len(base_inputs)} input file(s); anchor {anchor_iso} ({anchor_source}); "
                          f"EXIF dates: {exif_dates or 'none'}")

    # -- network probe (short, never blocks the analysis) --------------------
    probe_res: Dict[str, Any]
    if probe:
        with timer.step("network_probe", "Short network reachability probe (analysis stays offline)", mode="offline") as st:
            probe_res = network_mod.probe_network(cfg, offline=offline_probe)
            timer.mark(st, status="ok" if probe_res.get("online") else "warn", counts={"online": probe_res.get("online")},
                       detail=probe_res.get("detail", ""))
    else:
        probe_res = {"online": False, "detail": "probe skipped", "checked_at": now_iso()}

    # -- DB + crop row (needed before stage 1? only after) -------------------
    conn = local_db.connect(cfg.db_path)
    try:
        crop_key = prepare_records._crop_key(crop)

        # -- Tile Stitching (when dataset_dir is present) ---------------------
        stitch_res: Optional[Dict[str, Any]] = None
        if resolved.get("dataset_dir") is not None:
            with timer.step("stitch", "Inspect 16 aerial tiles and reconstruct stitched_field.png") as st:
                stitch_res = stitch_mod.stitch_dataset(resolved["dataset_dir"], run_dir)
                ensure_dir(run_dir / "images")
                import shutil as _shutil
                _shutil.copy2(stitch_res["preview_path"], run_dir / "images" / "stitched_field_preview.png")
                timer.mark(
                    st,
                    counts={"tiles": stitch_res["manifest"]["tiles_placed"]},
                    detail=f"{stitch_res['manifest']['tiles_placed']}/16 tiles ({stitch_res['manifest']['method']})",
                )

        # -- Stage 1 ----------------------------------------------------------
        stage_inputs = {
            "full_crop": (
                {"path": stitch_res["stitched_path"], "file": "stitched_field.png", "exif": {}}
                if stitch_res is not None
                else resolved["full_crop"]
            ),
            "kml": resolved["kml"],
            "crop": crop,
            "corners_path": resolved["corners_path"],
            "placements_path": resolved["placements_path"],
            "closeups": resolved["closeups"],
        }
        stage1 = stage1_mod.run_stage1(cfg, timer, rid, run_dir, stage_inputs, anchor_iso)
        runtime = stage1.pop("_runtime", None) or {}
        geojsons: Optional[Dict[str, str]] = None
        if runtime.get("georef") is not None:
            from . import georef as _geo_mod
            if stitch_res is not None:
                _geo_mod.attach_tile_provenance(runtime["georef"], stage1, stitch_res["manifest"])
            geojsons = _geo_mod.export_geojsons(
                runtime["georef"],
                stage1,
                stitch_res["manifest"] if stitch_res is not None else None,
                run_dir,
            )

        # -- Stage 2 ----------------------------------------------------------
        stage2 = stage2_mod.run_stage2(cfg, timer, rid, run_dir, stage_inputs, stage1, runtime)
        _emit_step("stage2", (stage1.get("images") or {}))
        closeups = stage2.get("closeups") or []

        # Structured association: Top 3 Stage 1 priority zones -> closeup_1..3
        expected_labels = {
            "closeup_1": "Normal/Healthy",
            "closeup_2": "Normal/Healthy",
            "closeup_3": "Late Blight",
        }
        ranked_areas = stage1.get("areas") or []
        zone_lookup = {str(z.get("zone_id")): z for z in ((stage1.get("zones") or {}).get("list") or [])}
        closeup_associations: List[Dict[str, Any]] = []
        for idx_cu, cu in enumerate(closeups):
            cid = str(cu.get("closeup_id") or f"closeup_{idx_cu + 1}")
            linked_area = ranked_areas[idx_cu] if idx_cu < len(ranked_areas) else None
            linked_zid = str(linked_area.get("zone_id")) if linked_area else "unassigned"
            z_rec = zone_lookup.get(linked_zid) or {}
            ai_cls = cu.get("ai_classification") or {}
            pred_cls = ai_cls.get("predicted_class") or "model_unavailable"
            pred_score = ai_cls.get("model_score")
            exp_lbl = expected_labels.get(cid, "unknown")
            disagreement = None
            if pred_cls != "model_unavailable":
                matches_expected = (
                    ("healthy" in pred_cls.lower() and "healthy" in exp_lbl.lower())
                    or (pred_cls.lower() == exp_lbl.lower())
                )
                if not matches_expected:
                    disagreement = f"Model predicted '{pred_cls}' ({pred_score}) vs expected scenario '{exp_lbl}'; human verification required."
            else:
                disagreement = "No trained model prediction available; human verification required."
            loc_meta = cu.get("location") or {}
            closeup_associations.append({
                "closeup_id": cid,
                "priority_rank": idx_cu + 1,
                "linked_zone_id": linked_zid,
                "source_image": cu.get("image"),
                "parent_aerial_tiles": z_rec.get("source_tiles") or (linked_area.get("source_tiles") if linked_area else []) or [],
                "inspection_coordinates": {
                    "frame_xy_m": [linked_area.get("x_m"), linked_area.get("y_m")] if linked_area else None,
                    "lonlat": loc_meta.get("lonlat"),
                },
                "image_quality": cu.get("quality"),
                "provenance": "intended_inspection_association (not GPS-tagged capture)",
                "expected_scenario_label": exp_lbl,
                "model_used": ai_cls.get("model_id") or "ixrbhii/potato-disease-convnext",
                "model_version": ai_cls.get("model_version") or "1.0.0-convnext-small",
                "model_prediction": pred_cls,
                "model_score": pred_score,
                "model_scores": ai_cls.get("class_scores") or [],
                "disagreement_note": disagreement,
                "verification_status": "pending_human_verification",
                "confirmed_diagnosis": None,
            })
        write_json(run_dir / "closeup_associations.json", closeup_associations)
        with_spots = [c for c in closeups if int(c.get("spot_count") or 0) > 0]
        st2_summary = {
            "closeup_count": len(closeups),
            "closeups_with_spots": len(with_spots),
            "total_spots": int(sum(int(c.get("spot_count") or 0) for c in closeups)),
            "max_affected_share_pct": round(max([float(c.get("affected_share_pct") or 0.0) for c in closeups], default=0.0), 3),
            "placed_count": sum(1 for c in closeups if (c.get("location") or {}).get("status") == "placed"),
        }
        stage2["max_affected_share_pct"] = st2_summary["max_affected_share_pct"]
        stage2["closeups_with_spots"] = st2_summary["closeups_with_spots"]
        stage2["total_spots"] = st2_summary["total_spots"]
        stage2["summary"] = st2_summary
        if stage2.get("status") == "skipped":
            partial_reasons.append("Stage 2 skipped: no close-up images in inputs")

        kml_info = stage1.get("kml") or {}
        centroid = kml_info.get("centroid_lonlat") or [None, None]
        ring = kml_info.get("closed_ring_lonlat") or []
        boundary_geojson = {"type": "Polygon", "coordinates": [ring]} if len(ring) >= 4 else None
        if not (stage1.get("quality") or {}).get("passed"):
            partial_reasons.append("whole-crop photo failed the quality gate (" + str((stage1.get("quality") or {}).get("label", "")) + ")")
        for c in closeups:
            if c.get("error"):
                partial_reasons.append(f"{c.get('closeup_id')}: {c.get('error')}")
        if (stage1.get("georef") or {}).get("mode") != "corner_homography":
            partial_reasons.append("georeference is approximate (no accepted corners.json); position error is larger")

        # -- crops for every area + save stage 1 --------------------------------
        with timer.step("area_crops", "Save one photo crop per ranked weak area") as st:
            crop_res = proof_mod.save_area_crops(stage1, runtime, run_dir)
            crops_index = [{"area_id": a["area_id"], "zone_id": a.get("zone_id"), "crop_image": a.get("crop_image"),
                            "crop_px": a.get("crop_px"), "source_bbox_px": a.get("crop_source_bbox_px")}
                           for a in stage1.get("areas") or []]
            write_json(run_dir / "crops.json", crops_index)
            timer.mark(st, counts={"saved": crop_res.get("saved", 0)}, detail=f"{crop_res.get('saved', 0)} crop image(s) in crops/")
        _emit_step("area_crops")

        # -- Surface dryness (bare-soil lightness & cracks, uncalibrated) -------
        with timer.step("surface_dryness", "Surface dryness from bare-soil lightness (uncalibrated estimate)") as st:
            r_path = Path(readings_path) if readings_path else (resolved["dir"] / "ground_readings.json")
            dryness = dryness_mod.analyze_surface_dryness(
                cfg,
                runtime["ortho"],
                plant_mask=runtime.get("plant_mask"),
                hsv_labels=runtime.get("labels"),
                polygon_mask=runtime.get("polygon_mask"),
                valid_mask=runtime.get("valid_mask"),
                cells_info=runtime.get("cells_info"),
                zones_info=runtime.get("zones_info"),
                geom=runtime.get("geom"),
                quality=stage1.get("quality"),
                calibrated=False,
                run_dir=run_dir,
            )
            cal_res = calibration_mod.calibrate_surface_dryness(
                dryness,
                r_path if r_path.is_file() else None,
                frame=runtime.get("frame"),
                image_id=(resolved.get("full_crop") or {}).get("file", "full_crop"),
                altitude_m=crop.get("altitude_m"),
            )
            if cal_res.get("calibrated"):
                dryness["calibrated"] = True
                dryness["calibration_label"] = cal_res.get("label", "calibrated")
                dryness["thresholds_label"] = "CALIBRATED"
            dryness["calibration"] = cal_res
            # Close-up surface dryness only when soil is visible
            cu_dryness: List[Dict[str, Any]] = []
            for cu in closeups:
                cu_path = Path(cu.get("source_path") or "")
                if not cu_path.is_file():
                    cu_inp = next((x["path"] for x in (resolved.get("closeups") or []) if x.get("key") == cu.get("closeup_id")), None)
                    cu_path = Path(cu_inp) if cu_inp else cu_path
                if cu_path.is_file():
                    import cv2 as _cv2
                    cu_bgr = _cv2.imread(str(cu_path))
                    if cu_bgr is not None:
                        cu_res = dryness_mod.analyze_closeup_dryness(cfg, cu_bgr, quality=cu.get("quality"), run_dir=run_dir, closeup_id=cu.get("closeup_id", "closeup"))
                        cu_dryness.append({"closeup_id": cu.get("closeup_id"), **cu_res})
                        cu["soil_condition"] = {
                            "skipped": bool(cu_res.get("skipped")),
                            "soil_visible_pct": cu_res.get("soil_visible_pct", round(float(cu_res.get("soil_visible_share") or 0.0) * 100.0, 1)),
                            "dominant_state": cu_res.get("dominant_state", "soil not visible"),
                            "calibration_label": cu_res.get("calibration_label", "uncalibrated estimate"),
                            "reason": cu_res.get("reason", ""),
                        }
            dryness["closeups"] = cu_dryness
            timer.mark(
                st,
                status="ok" if dryness.get("usable") else "warn",
                counts={"visible_cells": dryness.get("visible_cell_count", 0), "not_visible": dryness.get("not_visible_cell_count", 0)},
                detail=f"{dryness.get('calibration_label')}; dominant: {dryness.get('dominant_state')}; soil visible {dryness.get('soil_visible_pct')}%",
            )
        _emit_step("surface_dryness", dryness.get("images") or {})

        # -- store current scan, entered records, history ------------------------
        with timer.step("records_db", "Write current scan and entered records to store/local.db") as st:
            crop_id = local_db.upsert_crop(conn, {
                "crop_key": crop_key, "name": crop.get("name", "Crop A"), "crop_name": crop.get("crop", "potato"),
                "variety": crop.get("variety", "unknown"), "acres": crop.get("acres"),
                "sowing_date": crop.get("sowing_date", "unknown"), "survey_date": crop.get("survey_date", "unknown"),
                "irrigation_type": crop.get("irrigation_type", "unknown"), "village": crop.get("village", "unknown"),
                "district": crop.get("district", "unknown"), "lat": centroid[1], "lon": centroid[0],
                "origin": "entered", "boundary_geojson": boundary_geojson,
            })
            scan_id, scan_summary, findings = _scan_findings(rid, stage1, started_at)
            local_db.record_scan(conn, {
                "scan_id": scan_id, "crop_id": crop_id, "stage": 1, "status": "processed", "flown_at": started_at,
                "image_count": 1 + len(closeups),
                "rejected_blur_count": (0 if (stage1.get("quality") or {}).get("passed") else 1)
                + sum(1 for c in closeups if c.get("quality") and not c["quality"].get("passed")),
                "summary": scan_summary, "model_version": "engine-rules-v1", "origin": "captured", "created_at": now_iso(),
            }, findings)
            rec = prepare_records.ensure_records(cfg, conn, crop_id, anchor_d, stage1=stage1, crop=crop)
            history = rec.get("history") or {}
            timer.mark(st, counts={"findings": len(findings), "earlier_scans": len(rec.get("scan_ids") or []),
                                   "memory_rows": rec.get("memory_count", 0)},
                       detail=f"scan {scan_id}: {len(findings)} findings; {len(rec.get('scan_ids') or [])} earlier entered scans; "
                              f"{rec.get('memory_count', 0)} memory rows; soil card row: {'yes' if rec.get('soil_card') else 'no'}")

        # -- memory lookups ---------------------------------------------------
        with timer.step("memory", "Read crop memory (watering, last check) with 180-day expiry") as st:
            mem_all = local_db.memory_list(conn, crop_id, at=started_at)
            watering = [m for m in mem_all if m.get("event_type") == "watering"]
            checked = [m for m in mem_all if m.get("event_type") == "crop_checked"]
            last_watering = None
            if watering:
                last_watering = (watering[-1].get("payload") or {}).get("date") or str(watering[-1].get("event_at", ""))[:10]
            last_checked_iso = checked[-1].get("event_at") if checked else None
            records_out = {
                "history": history,
                "scans": history.get("scans") or [],
                "memory": mem_all,
                "memory_view": memory_mod.build_memory_view(conn, crop_id, at=started_at),
                "last_watering_date": last_watering,
                "last_checked_at": last_checked_iso,
                "retention_days": int(cfg.get("records.memory_retention_days", 180)),
                "origin": "entered",
            }
            timer.mark(st, counts={"memory_rows": len(mem_all), "watering": len(watering)},
                       detail=f"last watering {last_watering or 'not recorded'}; last crop check {last_checked_iso or 'not recorded'}")

        # -- change vs previous scan -----------------------------------------
        with timer.step("change", "Compare zone features with the previous scan in local.db") as st:
            change = change_mod.compute_change(cfg, conn, crop_id, current_scan_id=scan_id, current_flown_at=started_at, stage1=stage1)
            timer.mark(st, status="ok" if change.get("status") == "ok" else "warn",
                       counts={"worse": (change.get("summary") or {}).get("worse", 0)},
                       detail=change.get("label", ""))

        # -- weather from cache only -------------------------------------------
        with timer.step("weather_cache", "Read cached weather and derive indicators (no network)", mode="cache") as st:
            lat, lon = (centroid[1], centroid[0]) if centroid and centroid[0] is not None else (None, None)
            try:
                weather = weather_mod.build_weather_context(cfg, lat=float(lat), lon=float(lon), anchor_date=anchor_iso,
                                                            last_watering_date=last_watering, now=now)
                weather["now"] = now.replace(microsecond=0).isoformat()
            except Exception as exc:  # noqa: BLE001
                weather = _weather_missing(cfg, anchor_date=anchor_iso, last_water=last_watering, error=f"{type(exc).__name__}: {exc}")
            timer.mark(st, status="ok" if weather.get("status") == "ok" else ("warn" if weather.get("status") == "partial" else "warn"),
                       counts={"weather_status": weather.get("status")}, detail=str(weather.get("label", "")))
            if weather.get("status") == "missing":
                partial_reasons.append("weather unknown (no cached weather; weather rules skipped)")
            elif weather.get("status") == "partial":
                partial_reasons.append("weather partly cached: " + ", ".join(weather.get("unknowns") or []))

        # -- soil card (confirmed file only) -------------------------------------
        with timer.step("soil_card", "Read confirmed Soil Health Card baseline (records/soil_card.json)", mode="entered") as st:
            card = read_json(cfg.records_dir / "soil_card.json", None)
            if isinstance(card, dict) and card.get("status") == "confirmed" and isinstance(card.get("values"), dict):
                soil_card = card
                soil = {
                    "status": "confirmed",
                    "origin": "entered",
                    "soil_card": card,
                    "summary": {"parameters": len(card["values"]),
                                "low_ratings": [k for k, v in card["values"].items() if isinstance(v, dict) and v.get("rating") == "Low"],
                                "days_before_survey": (card.get("test_date") or {}).get("days_before_survey"),
                                "note": "Entered baseline only; not today's soil. Drafts never feed advice."},
                }
                detail = f"confirmed card, {len(card['values'])} values, origin=entered, baseline only"
                status = "ok"
            else:
                soil_card = None
                soil = {"status": "not_entered", "origin": None, "soil_card": None,
                        "summary": {"note": "No confirmed soil card in records/soil_card.json. Drafts are ignored."}}
                partial_reasons.append("soil card not confirmed/entered")
                detail = "no confirmed soil card"
                status = "warn"
            timer.mark(st, status=status, detail=detail)

        # -- growth stage, fusion, causes, health --------------------------------
        with timer.step("growth_stage", "Look up growth stage from sowing date") as st:
            stage = growth_mod.growth_stage(cfg, crop.get("sowing_date"), anchor_iso)
            timer.mark(st, status="ok" if stage.get("stage") != "unknown" else "warn", detail=f"stage {stage.get('stage')} (STARTING VALUE rules)")

        with timer.step("fusion", "Zone priority fusion (STARTING VALUE weights)") as st:
            anc_dt = datetime.combine(anchor_d, datetime.min.time(), tzinfo=timezone.utc).isoformat()
            model_status = model_inference.all_model_status(cfg)
            n_path = resolved.get("neighbours_path") if resolved.get("neighbours_file") else None
            offline_bundle = _compute_mode_bundle(
                cfg, run_dir=run_dir, stage1=stage1, stage2=stage2, change=change,
                weather=weather, soil_card=soil_card, stage=stage,
                last_checked_iso=last_checked_iso, anc_dt=anc_dt,
                neighbours_path=n_path, model_status=model_status, base_inputs=base_inputs,
                dryness=dryness, crop=crop, last_watering_date=last_watering,
                build_guide=False,
            )
            dfusion = offline_bundle["dryness_fusion"]
            fusion = offline_bundle["fusion"]
            top = ", ".join(f"{z['zone_id']}" for z in fusion.get("top_three") or [])
            timer.mark(st, counts={"zones": len(fusion.get("zones") or [])}, detail=f"top zones: {top or 'none'}; neighbour data: {'yes (simulated local)' if (fusion.get('neighbour') or {}).get('available') else 'none'}")

        with timer.step("causes", "Evaluate possible-cause rules (not reviewed)") as st:
            causes = offline_bundle["causes"]
            timer.mark(st, counts={"causes": len(causes.get("causes") or [])},
                       detail=f"{len(causes.get('causes') or [])} possible cause(s); {causes.get('reviewed_label')}")

        with timer.step("health", "Build crop health card, summaries and readability") as st:
            health = offline_bundle["health"]
            summ = health.get("summaries") or {}
            timer.mark(st, counts={"next_steps": len(health.get("next_steps") or []),
                                   "fog": (summ.get("readability_en") or {}).get("gunning_fog")},
                       detail=f"English Fog {(summ.get('readability_en') or {}).get('gunning_fog')}; longest sentence {summ.get('en_max_words_in_sentence')} words; sentence limit ok: {summ.get('sentence_limit_ok')}")
            if summ and not summ.get("sentence_limit_ok"):
                partial_reasons.append("summary sentence length exceeded the limit")

        env_risk_data = _evaluate_env_risk_from_cache(
            cfg, weather=weather, lat=float(lat), lon=float(lon), place=(weather.get("place") or crop.get("place") or {}), now=now,
        )

        # -- optional online pass when mode is online or both --------------------
        online_bundle: Dict[str, Any] = {
            "status": "unavailable",
            "reason": "not requested (offline mode)",
            "last_cached_at": weather.get("fetched_at"),
        }
        if mode in ("online", "both"):
            if network_mod.offline_only(cfg) or offline_probe:
                online_bundle = {
                    "status": "unavailable",
                    "reason": "OFFLINE_ONLY or offline probe enabled",
                    "last_cached_at": weather.get("fetched_at"),
                }
            elif probe_res.get("online") or probe_res.get("reachable"):
                try:
                    if lat is not None and lon is not None:
                        weather_mod.fetch_online(cfg, float(lat), float(lon), anchor_iso, now=now)
                    on_weather = weather_mod.build_weather_context(
                        cfg, lat=float(lat), lon=float(lon), anchor_date=anchor_iso,
                        last_watering_date=last_watering, now=now,
                    )
                    on_weather["now"] = now.replace(microsecond=0).isoformat()
                    online_bundle = _compute_mode_bundle(
                        cfg, run_dir=run_dir, stage1=stage1, stage2=stage2, change=change,
                        weather=on_weather, soil_card=soil_card, stage=stage,
                        last_checked_iso=last_checked_iso, anc_dt=anc_dt,
                        neighbours_path=n_path, model_status=model_status, base_inputs=base_inputs,
                        dryness=dryness, crop=crop, last_watering_date=last_watering,
                        build_guide=False,
                    )
                    if mode == "online":
                        weather = online_bundle["weather"]
                        dfusion = online_bundle["dryness_fusion"]
                        fusion = online_bundle["fusion"]
                        causes = online_bundle["causes"]
                        health = online_bundle["health"]
                except Exception as exc:  # noqa: BLE001
                    online_bundle = {
                        "status": "unavailable",
                        "reason": f"{type(exc).__name__}: {exc}",
                        "last_cached_at": weather.get("fetched_at"),
                    }
            else:
                online_bundle = {
                    "status": "unavailable",
                    "reason": "network unreachable; using last cached data",
                    "last_cached_at": weather.get("fetched_at"),
                }

        from . import compare as compare_mod
        compare_data = compare_mod.compute_compare(offline_bundle, online_bundle)
        modes_payload = {
            "requested_mode": mode,
            "default_mode": "online" if (mode in ("online", "both") and online_bundle.get("status") == "ok") else "offline",
            "offline": offline_bundle,
            "online": online_bundle,
            "compare": compare_data,
        }

        # -- inspection spots & walk order ---------------------------------------
        with timer.step("inspection", "Select inspection spots, exclude false alarms, and plan walk route") as st:
            insp = inspection_mod.filter_and_rank_spots(
                cfg,
                stage1.get("areas") or [],
                polygon_frame=runtime["frame"].polygon,
                fusion=fusion,
                dryness_fusion=dfusion,
                soil_card=soil_card,
            )
            flagged_zones = [str(s.get("zone_id")) for s in (insp.get("spots") or []) if s.get("zone_id")]
            spot_mem_res = memory_mod.update_spot_memory_from_measured_scan(
                conn, crop_id, scan_id=scan_id, flown_at=started_at, flagged_zones=flagged_zones,
                retention_days=int(cfg.get("records.memory_retention_days", 180)),
            )
            records_out["memory_view"] = memory_mod.build_memory_view(conn, crop_id, at=started_at)
            records_out["spot_memory_update"] = spot_mem_res
            insp_img = inspection_mod.render_inspection_map(
                runtime["image_bgr"], runtime["georef"], runtime["frame"].polygon, insp
            )
            full_det_img = inspection_mod.render_full_detection_map(
                runtime["ortho"],
                runtime["geom"],
                plant_mask=runtime.get("plant_mask"),
                polygon_mask=runtime.get("polygon_mask"),
                dryness=dryness,
                areas=stage1.get("areas") or [],
                inspection=insp,
                stage2=stage2,
            )
            import cv2 as _cv2_insp
            _cv2_insp.imwrite(str(run_dir / "images" / "stage1_inspection.png"), insp_img)
            _cv2_insp.imwrite(str(run_dir / "images" / "stage1_annotated_all.png"), full_det_img)
            insp["image"] = "images/stage1_inspection.png"
            insp["annotated_all_image"] = "images/stage1_annotated_all.png"
            stage1.setdefault("images", {})["inspection"] = "images/stage1_inspection.png"
            stage1.setdefault("images", {})["annotated_all"] = "images/stage1_annotated_all.png"
            timer.mark(
                st,
                counts={"spots": len(insp.get("spots") or []), "excluded": insp.get("excluded_count", 0)},
                detail=f"{len(insp.get('spots') or [])} inspection spot(s), {insp.get('excluded_count', 0)} excluded, walk {insp['walk_order']['total_distance_m']} m",
            )
        _emit_step("inspection", {"inspection": "images/stage1_inspection.png"})

        # -- write run JSON files ------------------------------------------------
        with timer.step("write_outputs", "Write run JSON files (stage 1, stage 2, dryness, inspection, weather, soil, fusion, causes, health, models)") as st:
            write_json(run_dir / "stage1.json", stage1)
            write_json(run_dir / "stage2.json", stage2)
            write_json(run_dir / "surface_dryness.json", dryness)
            write_json(run_dir / "calibration.json", cal_res)
            write_json(run_dir / "dryness_fusion.json", dfusion)
            write_json(run_dir / "inspection.json", insp)
            write_json(run_dir / "kml.json", stage1.get("kml") or {})
            write_json(run_dir / "georef.json", stage1.get("georef") or {})
            write_json(run_dir / "change.json", change)
            write_json(run_dir / "weather.json", weather)
            write_json(run_dir / "env_risk.json", env_risk_data)
            write_json(run_dir / "soil.json", soil)
            write_json(run_dir / "fusion.json", fusion)
            write_json(run_dir / "causes.json", causes)
            write_json(run_dir / "health.json", health)
            write_json(run_dir / "records.json", records_out)
            write_json(run_dir / "models.json", [
                {k: v for k, v in m.items() if k != "metrics"} for m in model_status
            ])
            write_json(run_dir / "config_used.json", cfg.public_snapshot())
            write_json(run_dir / "modes.json", modes_payload)
            write_json(run_dir / "compare.json", compare_data)
            explain_data = explain_mod.build_explain(
                cfg, stage1=stage1, stage2=stage2, inspection=insp, fusion=fusion,
                weather=weather, change=change, soil_card=soil_card,
            )
            write_json(run_dir / "explain.json", explain_data)
            flight_plan = battery_mod.plan_battery_flights(
                cfg,
                insp.get("spots") or [],
                start_xy=(float(runtime["frame"].polygon[0][0]), float(runtime["frame"].polygon[0][1])) if runtime.get("frame") else (0.0, 0.0),
                origin_lonlat=tuple(kml_info.get("origin_lonlat")) if kml_info.get("origin_lonlat") else None,
            )
            battery_mod.export_battery_files(flight_plan, run_dir)
            timer.mark(st, counts={"files": 19})

        # -- audit trail & outbox --------------------------------------------
        cfg_snap = cfg.public_snapshot()
        cfg_hash = sha256_json(cfg_snap)
        try:
            git_commit = subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"],
                cwd=str(cfg.engine_dir), stderr=subprocess.DEVNULL, timeout=2.0,
            ).decode("utf-8").strip()
        except Exception:  # noqa: BLE001
            git_commit = None

        enabled_models = [
            {"name": m.get("name"), "version": m.get("version"), "weights_sha256": m.get("weights_sha256")}
            for m in model_status if m.get("enabled")
        ]
        audit_mod.append_event(
            conn,
            actor_name=operator_name,
            actor_role=operator_role,
            action="run_start",
            entity="scan",
            entity_id=scan_id,
            details={
                "run_id": rid,
                "command": " ".join(sys.argv),
                "python_version": platform.python_version(),
                "git_commit": git_commit,
                "config_hash": cfg_hash,
                "input_hashes": {i.get("file"): i.get("sha256") for i in base_inputs if i.get("sha256")},
                "models": enabled_models if enabled_models else "none enabled",
            },
        )
        audit_mod.append_event(
            conn,
            actor_name=operator_name,
            actor_role=operator_role,
            action="weather_cache_read",
            entity="weather_cache",
            entity_id=str(weather.get("grid_key") or "none"),
            details={
                "status": weather.get("status"),
                "source": weather.get("source"),
                "fetched_at": weather.get("fetched_at"),
                "age_hours": weather.get("age_hours"),
            },
        )
        local_db.outbox_enqueue(
            conn,
            entity="scan",
            entity_id=scan_id,
            op="upsert",
            payload={
                "scan_id": scan_id,
                "crop_key": crop_key,
                "flown_at": started_at,
                "status": "processed",
                "origin": "captured",
                "summary": (stage1.get("summary") or {}),
            },
            version=1,
        )
        for f in findings:
            local_db.outbox_enqueue(
                conn,
                entity="finding",
                entity_id=str(f.get("finding_id") or f.get("zone_id")),
                op="upsert",
                payload=f,
                version=1,
                commit=False,
            )
        conn.commit()
        audit_export = audit_mod.export_audit_json(conn, run_dir / "audit.json")
        spot_ids = [str(s.get("area_id")) for s in (insp.get("spots") or []) if s.get("area_id")]
        closeup_ids = [str(c.get("closeup_id")) for c in closeups if c.get("closeup_id")]
        from . import verification as ver_mod
        ver_summary = ver_mod.verification_summary(conn, scan_id, spot_ids=spot_ids, closeup_ids=closeup_ids)
        write_json(run_dir / "verifications.json", ver_summary)

        status = "partial" if partial_reasons else "complete"
        net = {
            "offline_only": network_mod.offline_only(cfg),
            "probe": probe_res,
            "mode": "online data used (cached weather from Open-Meteo.com)" if weather.get("status") in ("ok", "partial") else "offline (no weather used)",
        }
        run: Dict[str, Any] = {
            "schema": 1,
            "run_id": rid,
            "scan_id": scan_id,
            "operator_name": operator_name,
            "operator_role": operator_role,
            "started_at": started_at,
            "finished_at": None,
            "status": status,
            "partial_reasons": partial_reasons,
            "anchor_date": anchor_iso,
            "anchor_source": anchor_source,
            "network": net,
            "slow_step_s": slow_s,
            "timings": [],
            "slow_steps": [],
            "audit": audit_export.get("chain"),
            "sync_status": local_db.outbox_summary(conn),
            "inputs": [{k: i.get(k) for k in ("file", "path", "role", "origin", "origin_plain", "bytes", "sha256")} for i in base_inputs],
            "outputs": {
                "report": "report.html", "index": "index.json", "manifest": "manifest.json",
                "stage1": "stage1.json", "stage2": "stage2.json", "change": "change.json", "weather": "weather.json",
                "soil": "soil.json", "fusion": "fusion.json", "causes": "causes.json", "health": "health.json",
                "surface_dryness": "surface_dryness.json", "dryness_fusion": "dryness_fusion.json",
                "calibration": "calibration.json", "inspection": "inspection.json",
                "records": "records.json", "models": "models.json", "crops": "crops.json", "config_used": "config_used.json",
            },
            "limitations": [
                "Position accuracy depends on the image and, when present, on matched corner points (corners.json).",
                "Stage 1 shows less vegetation or colour difference, not a diagnosis.",
                "Three close-up photos cannot measure accuracy; visible affected area is not yield loss.",
                "Models from leaf-level public datasets are not validated on this survey; they stay disabled until weights and metrics exist.",
                "Weather is gridded model data (about 1 km cell), not an on-farm measurement; no weather is fetched during analyze.",
                "Soil card values are an operator-entered baseline, not today's soil; earlier scans and watering are entered records.",
                "Growth-stage, blight-weather, cause and water-advice rules are STARTING VALUES and need agronomist/KVK review.",
                "This is a possible pattern, not a lab test. No accuracy is claimed for this survey.",
            ],
        }
        run["timings"] = timer.to_list()
        run["slow_steps"] = [s["step"] for s in timer.slow_steps()]
        finished = now_utc()
        run["finished_at"] = finished.replace(microsecond=0).isoformat()
        write_json(run_dir / "run.json", run)

        # -- guide, report, manifest ----------------------------------------------
        with timer.step("guide", "Build walk-through map data (guide.json, ground image)") as st:
            try:
                guide = guide_mod.build_guide(cfg, run_dir)
                tcounts = guide.get("target_counts") or {}
                timer.mark(st, counts={"targets": len(guide.get("targets") or [])},
                           detail=f"targets water={tcounts.get('water_needed',0)} pest={tcounts.get('pest_damaged',0)} healthy={tcounts.get('healthy',0)} weak={tcounts.get('weak_growth',0)}")
            except Exception as exc:  # noqa: BLE001
                timer.mark(st, status="failed", detail=f"guide failed: {type(exc).__name__}: {exc}")
                reasons.append(f"walk-through map not built: {type(exc).__name__}")

        with timer.step("report", "Render self-contained HTML report (relative images, inline SVG, no network)") as st:
            if write_report:
                rep = report_mod.build_report(cfg, run_dir)
                integrity = validate_mod.validate_run(
                    run_dir=run_dir,
                    dataset_inspection=stitch_res["inspection"] if stitch_res is not None else None,
                    stitch_manifest=stitch_res["manifest"] if stitch_res is not None else None,
                    stage1=stage1,
                    stage2=stage2,
                    closeup_associations=closeup_associations,
                    soil_card=soil_card,
                    weather=weather,
                    records=records_out,
                    geojsons=geojsons,
                )
                write_json(run_dir / "data_integrity.json", integrity)
                # Re-render report so data_integrity.json is embedded
                rep = report_mod.build_report(cfg, run_dir)
                size = rep.stat().st_size
                audit_mod.append_event(
                    conn,
                    actor_name=operator_name,
                    actor_role=operator_role,
                    action="report_generated",
                    entity="report",
                    entity_id=rid,
                    details={"bytes": int(size), "path": "report.html"},
                )
                local_db.upsert_report(conn, {
                    "report_id": f"rep_{rid}",
                    "scan_id": scan_id,
                    "crop_id": crop_id,
                    "status": "draft",
                    "summary": (health.get("summaries") or {}).get("en_plain", ""),
                    "origin": "engine",
                })
                audit_mod.export_audit_json(conn, run_dir / "audit.json")
                timer.mark(st, counts={"bytes": int(size)}, detail=f"report.html {size} bytes")
            else:
                timer.mark(st, status="skipped", detail="report skipped")
        audit_mod.append_event(
            conn,
            actor_name=operator_name,
            actor_role=operator_role,
            action="run_finish",
            entity="scan",
            entity_id=scan_id,
            details={"run_id": rid, "status": status},
        )
        audit_export = audit_mod.export_audit_json(conn, run_dir / "audit.json")
        spot_ids = [str(s.get("area_id")) for s in (insp.get("spots") or []) if s.get("area_id")]
        closeup_ids = [str(c.get("closeup_id")) for c in closeups if c.get("closeup_id")]
        from . import verification as ver_mod
        ver_summary = ver_mod.verification_summary(conn, scan_id, spot_ids=spot_ids, closeup_ids=closeup_ids)
        write_json(run_dir / "verifications.json", ver_summary)
        run["audit"] = audit_export.get("chain")
        run["sync_status"] = local_db.outbox_summary(conn)
        run["timings"] = timer.to_list()
        run["slow_steps"] = [s["step"] for s in timer.slow_steps()]
        write_json(run_dir / "run.json", run)

        with timer.step("index_manifest", "Write index.json, outputs/index.html and manifest.json (SHA-256)") as st:
            config_snapshot = cfg.public_snapshot()
            meta = {
                "run_id": rid, "started_at": started_at, "finished_at": run["finished_at"], "status": status,
                "reasons": partial_reasons, "anchor_date": anchor_iso, "anchor_source": anchor_source,
                "report_href": "report.html",
                "headline": {
                    "crop_name": (stage1.get("crop") or {}).get("name", "unknown"),
                    "poor_area_count": (stage1.get("summary") or {}).get("poor_area_count"),
                    "poor_area_total_m2": (stage1.get("summary") or {}).get("poor_area_total_m2"),
                    "green_pct": (stage1.get("summary") or {}).get("green_pct"),
                    "weather_label": weather.get("label", "weather unknown"),
                    "georef_mode": (stage1.get("georef") or {}).get("mode"),
                    "position_error_m": (stage1.get("summary") or {}).get("position_error_m"),
                    "soil_status": soil.get("status"),
                    "closeup_count": st2_summary["closeup_count"],
                    "slow_steps": run["slow_steps"],
                },
            }
            proof_mod.write_run_index(cfg, run_dir, meta)
            manifest = proof_mod.build_manifest(
                cfg, run_dir, run_id=rid, inputs=base_inputs, config_snapshot=config_snapshot,
                extra={"status": status, "partial_reasons": partial_reasons, "anchor_date": anchor_iso, "anchor_source": anchor_source},
            )
            timer.mark(st, counts={"output_files": len(manifest.get("outputs") or []), "input_files": len(manifest.get("inputs") or [])},
                       detail=f"{len(manifest.get('outputs') or [])} output files hashed")

        # -- runs table ----------------------------------------------------------------
        run["timings"] = timer.to_list()
        run["slow_steps"] = [s["step"] for s in timer.slow_steps()]
        write_json(run_dir / "run.json", run)
        proof_mod.refresh_manifest_entry(run_dir, manifest, "run.json")
        local_db.upsert_run(conn, {
            "run_id": rid, "crop_id": crop_id, "started_at": started_at, "finished_at": run["finished_at"],
            "status": status, "phase": "analyze", "config_hash": sha256_json(cfg.public_snapshot()),
            "summary": {**meta["headline"], "reasons": partial_reasons}, "outputs_dir": str(run_dir), "origin": "captured",
        })
        return {
            "run_id": rid, "run_dir": run_dir, "run": run, "stage1": stage1, "stage2": stage2, "change": change,
            "weather": weather, "soil": soil, "fusion": fusion, "causes": causes, "health": health,
            "surface_dryness": dryness, "dryness_fusion": dfusion, "calibration": cal_res, "inspection": insp,
            "timings": run["timings"], "slow_steps": run["slow_steps"], "status": status, "partial_reasons": partial_reasons,
        }
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# fetch-online step (separate from analyze)
# ---------------------------------------------------------------------------
def fetch_online(cfg, *, now: Optional[datetime] = None, include_geocode: bool = False) -> Dict[str, Any]:
    """Fetch Open-Meteo forecast + archive for the KML centroid into the local cache. Never raises."""
    now = now or now_utc()
    from ..online import geocode as geocode_mod
    from . import kml as kml_mod

    if network_mod.offline_only(cfg):
        return {
            "status": "offline", "kind": "weather", "origin": "none",
            "detail": "OFFLINE_ONLY is set; nothing was fetched",
            "fetched_at": None, "grid_key": None, "kinds": {},
        }
    kml_path = cfg.inputs_dir / str(cfg.get("inputs.kml", "crop.kml"))
    parsed = kml_mod.parse_kml(kml_path)
    poly = kml_mod.largest_polygon(parsed)
    if not poly:
        return {"status": "failed", "error": "no polygon in crop.kml; nothing fetched"}
    summary = kml_mod.polygon_summary(poly["ring"])
    lon, lat = summary["centroid_lonlat"]
    crop = read_json(cfg.inputs_dir / str(cfg.get("inputs.crop_json", "crop.json")), {}) or {}
    anchor = parse_date(crop.get("survey_date"))
    anchor_source = "survey_date in crop.json"
    if anchor is None:
        anchor = now.date()
        anchor_source = "run date (survey_date is unknown)"
    report = weather_mod.fetch_online(cfg, lat, lon, anchor.isoformat(), now=now)
    report["anchor_date"] = anchor.isoformat()
    report["anchor_source"] = anchor_source
    report["kind"] = "weather"
    if include_geocode:
        try:
            report["geocode"] = geocode_mod.geocode(cfg, lat, lon)
        except Exception as exc:  # noqa: BLE001
            report["geocode"] = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"}
    try:
        import asyncio
        from app.services.fusion import env_risk as env_risk_mod

        sachet_res = asyncio.run(env_risk_mod.fetch_sachet_alerts(offline_only=False))
        report["sachet_alerts"] = {
            "data_status": sachet_res.get("data_status"),
            "alert_count": len(sachet_res.get("alerts") or []),
            "limitation": sachet_res.get("limitation"),
        }
    except Exception as exc:  # noqa: BLE001
        report["sachet_alerts"] = {"data_status": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
    return report


def print_timeline(timings: List[Dict[str, Any]], slow_s: float = 30.0) -> None:
    print(f"{'step':<16} {'mode':<8} {'status':<7} {'seconds':>8}  detail")
    for st in timings:
        flag = "  [OVER " + f"{slow_s:g} s]" if st.get("slow") else ""
        print(f"{str(st.get('step')):<16} {str(st.get('mode')):<8} {str(st.get('status')):<7} {float(st.get('duration_s') or 0):>8.3f}  {str(st.get('detail') or '')[:110]}{flag}")
    total = sum(float(st.get("duration_s") or 0.0) for st in timings)
    slow = [st.get("step") for st in timings if st.get("slow")]
    print(f"total measured steps: {total:.3f} s; steps over {slow_s:g} s: {', '.join(slow) if slow else 'none'}")
