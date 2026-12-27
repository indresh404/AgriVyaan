"""Command line for the AgriVyaan standalone engine.

Run from the backend folder:  python -m engine.cli <command> [options]

Commands: analyze, fetch-online, soil-ocr, soil-confirm, report, train,
          prepare-records, status, serve
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import load_config


# ---------------------------------------------------------------------------
# analyze
# ---------------------------------------------------------------------------
def cmd_analyze(args) -> int:
    from .core import pipeline

    cfg = load_config()
    res = pipeline.analyze(
        cfg, run_id=args.run_id, inputs_dir=Path(args.inputs) if args.inputs else None,
        outputs_dir=Path(args.outputs) if args.outputs else None, offline_probe=bool(args.offline_probe),
        anchor_override=args.anchor, write_report=not args.no_report, probe=not args.no_probe,
        mode=getattr(args, "mode", "both"),
        operator_name=getattr(args, "operator", "local_operator"),
        operator_role=getattr(args, "role", "operator"),
    )
    run_dir: Path = res["run_dir"]
    if args.json:
        print(json.dumps({"run_id": res["run_id"], "status": res["status"], "partial_reasons": res["partial_reasons"],
                          "run_dir": str(run_dir), "timings": res["timings"], "slow_steps": res["slow_steps"]}, indent=2))
        return 0
    print(f"AgriVyaan engine run {res['run_id']}")
    print(f"status: {res['status']}" + ((" — " + "; ".join(res["partial_reasons"])) if res["partial_reasons"] else ""))
    s = res["stage1"].get("summary") or {}
    print(f"crop: {(res['stage1'].get('crop') or {}).get('name')} · green {s.get('green_pct')}% · weak areas {s.get('poor_area_count')} "
          f"({s.get('poor_area_total_m2')} m2 = {s.get('poor_area_share_pct')}% of crop area) · position error ±{s.get('position_error_m')} m "
          f"({s.get('georef_mode')})")
    if s.get("georef_mode") != "corner_homography":
        print("TIP: Approximate placement in use. Open engine/tools/pick_corners.html to pick 4 corners, save inputs/corners.json, and re-run: python -m engine analyze")
    st2 = res["stage2"].get("summary") or {}
    print(f"close-ups: {st2.get('closeup_count', 0)} · with spots {st2.get('closeups_with_spots', 0)} · total spots {st2.get('total_spots', 0)} · "
          f"placed {st2.get('placed_count', 0)}")
    print(f"weather: {res['weather'].get('label')} · water advice: {(res['weather'].get('water_advice') or {}).get('action', 'unknown')} · "
          f"soil card: {res['soil'].get('status')} · change: {(res['change'].get('summary') or {}).get('label', 'not enough data')}")
    print(f"timings: steps over {res['run'].get('slow_step_s')} s: {', '.join(res['slow_steps']) if res['slow_steps'] else 'none'}")
    pipeline.print_timeline(res["timings"], float(res["run"].get("slow_step_s") or 30.0))
    print(f"report: {run_dir / 'report.html'}")
    print(f"manifest: {run_dir / 'manifest.json'}")
    print(f"all runs: {cfg.outputs_dir / 'index.html'}")
    return 0


# ---------------------------------------------------------------------------
# fetch-online
# ---------------------------------------------------------------------------
def cmd_fetch_online(args) -> int:
    from .core import pipeline
    from .core import kml as kml_mod

    cfg = load_config()
    res = pipeline.fetch_online(cfg, include_geocode=bool(args.geocode))
    if args.json:
        print(json.dumps(res, indent=2))
        return 0 if res.get("status") in ("ok", "partial") else 2
    print(f"fetch-online: {res.get('status')} · origin fetched · source Open-Meteo.com ({cfg.get('weather.attribution')})")
    if res.get("grid_key"):
        print(f"grid cell {res['grid_key']} near {res.get('requested_lat_lon')}; anchor date {res.get('anchor_date')} ({res.get('anchor_source')})")
    for kind, info in (res.get("kinds") or {}).items():
        if info.get("status") == "ok":
            print(f"  {kind}: ok, {info.get('hours')} hourly values, fetched_at {info.get('fetched_at')}, cache file {info.get('cache_file')}")
        else:
            print(f"  {kind}: {info.get('status')} — {info.get('error', info.get('detail', ''))}")
    if res.get("status") in ("offline", "unavailable"):
        print(f"nothing cached this time: {res.get('detail') or 'network unavailable'}. analyze still works offline with weather unknown.")
        return 2
    g = res.get("geocode")
    if isinstance(g, dict):
        print(f"geocode: {g.get('label') or g.get('status')}")
    print("next: python -m engine.cli analyze   (reads the cache; never fetches during analyze)")
    return 0


# ---------------------------------------------------------------------------
# soil-ocr / soil-confirm
# ---------------------------------------------------------------------------
def _parse_manual_json(raw: str) -> Dict[str, Any]:
    p = Path(raw)
    if p.is_file():
        return json.loads(p.read_text(encoding="utf-8"))
    return json.loads(raw)


def cmd_soil_ocr(args) -> int:
    from .soil import record as soil_record
    from .viewer import server as viewer_server

    cfg = load_config()
    manual_text = args.manual_text
    if args.manual_text_file:
        manual_text = Path(args.manual_text_file).read_text(encoding="utf-8")
    manual_json = _parse_manual_json(args.manual_json) if args.manual_json else None
    if args.image is None and manual_text is None and manual_json is None:
        print("soil-ocr needs --image PATH (or --manual-text / --manual-json for typed entry).")
        return 2
    draft = soil_record.create_draft(
        cfg, args.image or "", offline=bool(args.offline), consent=bool(args.consent), provider=args.provider,
        manual_text=manual_text, manual_json=manual_json, draft_id=args.draft_id,
    )
    val = draft.get("validation") or {}
    ocr = draft.get("ocr") or {}
    did = draft["draft_id"]
    if args.json:
        print(json.dumps({"draft_id": did, "status": draft.get("status"), "ocr": ocr, "validation": val}, indent=2, ensure_ascii=False))
    else:
        print(f"soil draft {did}: {draft.get('status')} (draft only — NOT used for advice until confirmed)")
        print(f"OCR/provider: {ocr.get('provider')} · status {ocr.get('status')} · mode {ocr.get('mode')} · origin {ocr.get('origin')}")
        if ocr.get("cloud_skipped_reason"):
            print(f"cloud skipped: {ocr.get('cloud_skipped_reason')}")
        if ocr.get("cloud_error"):
            print(f"cloud attempt failed: {ocr.get('cloud_error')}")
        if ocr.get("note"):
            print(f"note: {ocr.get('note')}")
        print(f"values recognised: {val.get('present_count')} of 12; flags: {val.get('flags_count')} {[f.get('id') for f in (val.get('flags') or [])]}")
        for r in val.get("rows") or []:
            print(f"  {r['param']:<3} {str(r.get('value')):<8} {str(r.get('unit') or ''):<9} rating {str(r.get('rating') or '-'):<18} confidence {r.get('confidence')}")
        print("next: python -m engine.cli soil-ocr --serve   then open the review page, check every flagged row and press 'I checked this'.")
        print("      or: python -m engine.cli soil-confirm --draft " + did + " --checked --ack-all")
    if args.serve:
        if not draft.get("card_image"):
            soil_record.save_draft(cfg, draft, None)
        url = f"/soil-review?draft={did}"
        print(f"Local review server starting. Open the soil review page for draft {did}:")
        viewer_server.serve_forever(cfg, host=args.host, port=args.port)
    return 0


def cmd_soil_confirm(args) -> int:
    from .soil import record as soil_record

    cfg = load_config()
    draft_id = args.draft or soil_record.latest_draft_id(cfg)
    if not draft_id:
        print("no draft found; run soil-ocr first.")
        return 2
    draft = soil_record.load_draft(cfg, draft_id)
    if not draft:
        print(f"draft not found: {draft_id}")
        return 2
    rows = None
    metadata = None
    edited = False
    if args.from_json:
        data = json.loads(Path(args.from_json).read_text(encoding="utf-8"))
        rows = data.get("rows")
        metadata = data.get("metadata")
        edited = True
    ack = set(args.ack or [])
    if args.ack_all:
        ack.update((draft.get("validation") or {}).get("flag_ids") or [])
    try:
        res = soil_record.confirm_draft(cfg, draft_id, rows=rows, metadata=metadata, acknowledged=sorted(ack),
                                        checked=bool(args.checked), edited=edited)
    except PermissionError as exc:
        print(f"not confirmed: {exc}")
        return 3
    except (ValueError, FileNotFoundError) as exc:
        print(f"not confirmed: {exc}")
        return 4
    print(f"soil card confirmed from draft {draft_id}: {res['values_count']} values, origin=entered, status=confirmed")
    print(f"written: {res['soil_card_path']} and local.db soil_health_cards")
    print("next: python -m engine.cli analyze   (now uses the confirmed baseline)")
    return 0


# ---------------------------------------------------------------------------
# report / prepare-records
# ---------------------------------------------------------------------------
def cmd_report(args) -> int:
    from .core import report as report_mod

    return report_mod.main(["--run", args.run])


def cmd_prepare_records(args) -> int:
    from .records import prepare_records

    argv: List[str] = []
    if args.anchor:
        argv += ["--anchor", args.anchor]
    if args.stage1:
        argv += ["--stage1", args.stage1]
    return prepare_records.main(argv)


# ---------------------------------------------------------------------------
# models / train
# ---------------------------------------------------------------------------
def cmd_train(args) -> int:
    try:
        from .ml import cli as ml_cli
    except Exception as exc:  # noqa: BLE001
        print(f"training module not importable: {type(exc).__name__}: {exc}")
        return 2
    return ml_cli.main([args.train_command] + list(args.train_args or []))


def cmd_models(args) -> int:
    from .models import inference as model_inference

    cfg = load_config()
    if args.models_command == "refresh":
        reg = model_inference.refresh_registry(cfg)
        print("registry refreshed: " + ", ".join(f"{m['name']}={'enabled' if m.get('enabled') else 'disabled'}" for m in reg.get("models", [])))
        return 0
    for st in model_inference.all_model_status(cfg):
        print(f"{st['name']:<24} {'enabled' if st['enabled'] else 'disabled'}  ({st['reason']})  weights={st['path']} metrics={st['metrics_path']}")
    return 0


# ---------------------------------------------------------------------------
# status / serve
# ---------------------------------------------------------------------------
def cmd_status(args) -> int:
    import importlib.util

    from .core import pipeline
    from .models import inference as model_inference
    from .store import local_db
    from .soil import ocr_local, ocr_sarvam

    cfg = load_config()
    resolved = pipeline.resolve_inputs(cfg)
    conn = local_db.connect(cfg.db_path)
    try:
        counts = {t: conn.execute(f"SELECT COUNT(*) AS c FROM {t}").fetchone()["c"]
                  for t in ("crops", "scans", "findings", "crop_memory", "soil_health_cards", "weather_cache", "runs")}
        runs = local_db.list_runs(conn)
    finally:
        conn.close()
    card = None
    sp = cfg.records_dir / "soil_card.json"
    if sp.is_file():
        try:
            card = json.loads(sp.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            card = None
    latest = None
    if cfg.outputs_dir.is_dir():
        dirs = sorted([d for d in cfg.outputs_dir.iterdir() if d.is_dir() and (d / "run.json").is_file()], key=lambda p: p.name)
        if dirs:
            latest = json.loads((dirs[-1] / "run.json").read_text(encoding="utf-8"))
    cache_files = sorted(p.name for p in cfg.cache_dir.glob("weather_*.json")) if cfg.cache_dir.is_dir() else []
    info: Dict[str, Any] = {
        "engine_dir": str(cfg.engine_dir),
        "config_version": cfg.get("meta.config_version"),
        "thresholds_label": cfg.get("meta.label"),
        "offline_only_env": cfg.env_flag("OFFLINE_ONLY", False),
        "inputs": {
            "full_crop": (resolved.get("full_crop") or {}).get("file"),
            "closeups": [c["file"] for c in resolved.get("closeups") or []],
            "kml": (resolved.get("kml") or {}).get("file"),
            "crop_json": (resolved.get("crop_json") or {}).get("file"),
            "corners": bool(resolved.get("corners_file")),
            "placements": bool(resolved.get("placements_file")),
            "neighbours": bool(resolved.get("neighbours_file")),
        },
        "db": {"path": str(cfg.db_path), "counts": counts},
        "weather_cache_files": cache_files,
        "soil_card": {"present": bool(card), "status": (card or {}).get("status"), "origin": (card or {}).get("origin")},
        "latest_run": {"run_id": latest.get("run_id"), "status": latest.get("status"), "partial_reasons": latest.get("partial_reasons")} if latest else None,
        "runs": [{"run_id": r["run_id"], "status": r["status"], "started_at": r["started_at"]} for r in runs[:10]],
        "models": [{"name": m["name"], "enabled": m["enabled"], "reason": m["reason"]} for m in model_inference.all_model_status(cfg)],
        "optional": {
            "sarvam_key_set": ocr_sarvam.sarvam_available(cfg),
            "hf_token_set": bool(cfg.env("HF_TOKEN", "")),
            "tesseract": ocr_local.tesseract_command(cfg) or "not found",
            "python_packages": {p: importlib.util.find_spec(p) is not None
                                for p in ("yaml", "cv2", "pyproj", "h3", "textstat", "onnxruntime", "huggingface_hub", "torch", "timm")},
        },
        "secrets": "values are read from the environment only and are never printed; only set / not set is shown for API keys",
    }
    if args.json:
        print(json.dumps(info, indent=2))
        return 0
    print(f"AgriVyaan engine status · config v{info['config_version']} · thresholds {info['thresholds_label']} · OFFLINE_ONLY={info['offline_only_env']}")
    print(f"inputs: full_crop={info['inputs']['full_crop']} closeups={len(info['inputs']['closeups'])} kml={info['inputs']['kml']} "
          f"corners={'yes' if info['inputs']['corners'] else 'no'} placements={'yes' if info['inputs']['placements'] else 'no'} neighbours={'yes' if info['inputs']['neighbours'] else 'no'}")
    print(f"local.db: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    print(f"weather cache files: {len(cache_files)} {cache_files if cache_files else '(none — weather unknown until fetch-online succeeds)'}")
    print(f"soil card: {info['soil_card']}")
    if info["latest_run"]:
        print(f"latest run: {info['latest_run']}")
    print("models: " + ", ".join(f"{m['name']}={'enabled' if m['enabled'] else 'disabled'}" for m in info["models"]))
    o = info["optional"]
    print(f"optional: SARVAM_API_KEY={'set' if o['sarvam_key_set'] else 'not set'} HF_TOKEN={'set' if o['hf_token_set'] else 'not set'} tesseract={o['tesseract']}")
    print("python packages: " + ", ".join(f"{k}={'yes' if v else 'no'}" for k, v in o["python_packages"].items()))
    return 0


def cmd_serve(args) -> int:
    from .viewer import server as viewer_server

    cfg = load_config()
    viewer_server.serve_forever(cfg, host=args.host, port=args.port)
    return 0


def cmd_ai_report(args) -> int:
    import webbrowser
    from .core import report as report_mod
    from .core.util import read_json

    cfg = load_config()
    if args.run:
        cand = Path(args.run)
        run_dir = cand if cand.is_dir() and (cand / "run.json").is_file() else cfg.outputs_dir / args.run
    else:
        dirs = sorted(
            [d for d in cfg.outputs_dir.iterdir() if d.is_dir() and (d / "run.json").is_file()],
            key=lambda p: p.name,
        )
        if not dirs:
            print("No runs found. Run: .\\.venv\\Scripts\\python.exe -m engine.cli analyze --mode both")
            return 1
        run_dir = dirs[-1]

    if not (run_dir / "run.json").is_file():
        print(f"Run not found or incomplete: {run_dir}")
        return 1

    run = read_json(run_dir / "run.json", {}) or {}
    stage1 = read_json(run_dir / "stage1.json", {}) or {}
    stage2 = read_json(run_dir / "stage2.json", {}) or {}
    change = read_json(run_dir / "change.json", {}) or {}
    weather = read_json(run_dir / "weather.json", {}) or {}
    soil = read_json(run_dir / "soil.json", {}) or {}
    fusion = read_json(run_dir / "fusion.json", {}) or {}
    causes = read_json(run_dir / "causes.json", {}) or {}
    health = read_json(run_dir / "health.json", {}) or {}

    out_html = report_mod.build_report(cfg, run_dir)
    s1 = stage1.get("summary") or {}
    cls = stage1.get("classes") or {}
    qual = stage1.get("quality") or {}
    s2 = stage2.get("summary") or {}

    print("=" * 72)
    print(f"AGRIVYAAN AI PROCESSING & DATA COLLECTION REPORT — {run.get('run_id', run_dir.name)}")
    print("=" * 72)
    print(f"Status       : {run.get('status')} | Anchor: {run.get('anchor_date')} ({run.get('anchor_source')})")
    print(f"Inputs       : {len(run.get('inputs') or [])} file(s) hashed (SHA-256)")
    for inp in (run.get("inputs") or []):
        print(f"  - {inp.get('role')}: {inp.get('file')} ({inp.get('origin')}, {inp.get('bytes')} bytes)")
    print("-" * 72)
    print("STAGE 1 · WHOLE-CROP DATA & VEGETATION ANALYSIS")
    kml_area = (stage1.get("kml") or {}).get("area_m2") or s1.get("kml_area_m2")
    print(f"  Georef     : {s1.get('georef_mode')} (±{s1.get('position_error_m')} m) · KML area {kml_area} m2")
    print(f"  Quality    : {qual.get('label')} (passed={qual.get('passed')})")
    print(f"  Cover      : Green {cls.get('green_pct', s1.get('green_pct'))}% | Yellow {cls.get('yellow_pct')}% | Brown {cls.get('brown_pct')}% | Soil {cls.get('soil_pct')}%")
    print(f"  Weak areas : {s1.get('poor_area_count')} cluster(s), {s1.get('poor_area_total_m2')} m2 ({s1.get('poor_area_share_pct')}% of crop)")
    print("-" * 72)
    print("STAGE 2 · CLOSE-UP SPOT CANDIDATES")
    print(f"  Close-ups  : {s2.get('closeup_count', 0)} · With spots: {s2.get('closeups_with_spots', 0)} · Candidates: {s2.get('total_spots', 0)} · Placed: {s2.get('placed_count', 0)}")
    print("-" * 72)
    print("CONTEXT · CHANGE, WEATHER, SOIL & PRIORITY FUSION")
    print(f"  Change     : {(change.get('summary') or {}).get('label', change.get('label', 'not enough data'))}")
    print(f"  Weather    : {weather.get('label')} · Water advice: {(weather.get('water_advice') or {}).get('action', 'unknown')}")
    print(f"  Soil card  : {soil.get('status')}")
    print(f"  Causes     : {len(causes.get('causes') or [])} possible cause(s) ({causes.get('reviewed_label')})")
    print("  Top zones  :")
    for z in (fusion.get("top_three") or []):
        print(f"    - {z.get('zone_id')}: priority={z.get('priority')} [{z.get('band')}] — {', '.join(z.get('why') or [])}")
    print("-" * 72)
    summ = (health.get("summaries") or {}).get("en") or ""
    if summ:
        print(f"PLAIN SUMMARY: {summ}")
    print(f"HTML REPORT  : {out_html}")
    print("=" * 72)
    if args.open:
        webbrowser.open(out_html.resolve().as_uri())
    return 0


def cmd_export_web(args) -> int:
    from .core import export_web as ew

    cfg = load_config()
    cand = Path(args.run)
    run_dir = cand if cand.is_dir() and (cand / "run.json").is_file() else cfg.outputs_dir / args.run
    if not (run_dir / "run.json").is_file():
        print(f"run not found or incomplete: {run_dir}")
        return 1
    to_dir = Path(args.to)
    if not to_dir.is_absolute():
        to_dir = (cfg.engine_dir.parent.parent / to_dir).resolve() if str(to_dir).startswith("web") else to_dir.resolve()
    res = ew.export_web(cfg, run_dir, to_dir)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"exported presentation assets to {res['to_dir']} ({res['images']} images, {res['checksum_files']} checksummed files)")
    return 0


def cmd_doctor(args) -> int:
    from .doctor import print_doctor, run_doctor

    cfg = load_config()
    res = run_doctor(cfg, check_network=not getattr(args, "no_network", False))
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print_doctor(res)
    return 0 if res.get("ok") else 1


def cmd_clean(args) -> int:
    from .clean import clean_engine

    cfg = load_config()
    res = clean_engine(cfg, keep=int(args.keep), dry_run=bool(args.dry_run))
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"cleaned {len(res['deleted'])} item(s) (kept newest {res['kept_runs']} run(s), dry_run={res['dry_run']})")
        for d in res["deleted"]:
            print(f"  - {d}")
    return 0


def cmd_run(args) -> int:
    import webbrowser
    from .core import pipeline
    from .doctor import print_doctor, run_doctor
    from .viewer import server as viewer_server

    cfg = load_config()
    doc = run_doctor(cfg, check_network=not bool(args.offline))
    if not doc.get("ok"):
        print_doctor(doc, quiet_if_ok=True)
        return 1

    mode = "offline" if args.offline else ("online" if args.online else "both")
    broker = viewer_server.LiveBroker()
    broker.update({"type": "init", "mode": mode})

    def _run_once() -> Dict[str, Any]:
        return pipeline.analyze(
            cfg,
            offline_probe=bool(args.offline),
            probe=not bool(args.offline),
            mode=mode,
            step_callback=broker.update,
            readings_path=Path(args.readings) if getattr(args, "readings", None) else None,
        )

    port = int(getattr(args, "port", 8765))
    try:
        srv, base_url, _thr = viewer_server.start_background(
            cfg, host="127.0.0.1", port=port, broker=broker, rerun_fn=lambda: _run_once()
        )
    except OSError:
        srv, base_url, _thr = viewer_server.start_background(
            cfg, host="127.0.0.1", port=0, broker=broker, rerun_fn=lambda: _run_once()
        )

    if not args.no_open:
        webbrowser.open(f"{base_url}/live")

    try:
        res = _run_once()
        rid = res["run_id"]
        broker.update({
            "type": "done",
            "run_id": rid,
            "status": res["status"],
            "mode": mode,
            "timings": res["timings"],
            "report_url": f"/outputs/{rid}/report.html",
        })
        if getattr(args, "keep", None) is not None:
            from .clean import clean_engine
            clean_engine(cfg, keep=int(args.keep))

        run_dir = res["run_dir"]
        s1 = res["stage1"].get("summary") or {}
        dry = res.get("surface_dryness") or {}
        df = res.get("dryness_fusion") or {}
        print(f"AgriVyaan run {rid} · status={res['status']} · mode={mode}")
        print(f"crop: {(res['stage1'].get('crop') or {}).get('name')} · green {s1.get('green_pct')}% · weak areas {s1.get('poor_area_count')}")
        print(f"surface dryness: {dry.get('dominant_state', 'unknown')} ({dry.get('calibration_label', 'uncalibrated estimate')}) · water: {df.get('card_label', 'Not enough information')}")
        pipeline.print_timeline(res["timings"], float(res["run"].get("slow_step_s") or 30.0))
        print(f"report: {run_dir / 'report.html'}")
        print(f"live server: {base_url}/outputs/{rid}/report.html")
        if not args.no_open:
            print("Press Ctrl+C to stop the local server.")
            try:
                while True:
                    import time as _t
                    _t.sleep(0.5)
            except KeyboardInterrupt:
                pass
        return 0
    finally:
        srv.shutdown()
        srv.server_close()


def cmd_memory(args) -> int:
    from .store import local_db

    cfg = load_config()
    conn = local_db.connect(cfg.db_path)
    try:
        if args.memory_command == "purge":
            removed = local_db.memory_purge(conn)
            print(f"memory purge: removed {removed} expired row(s) (180-day retention)")
            return 0
        rows = conn.execute("SELECT * FROM crop_memory ORDER BY event_at DESC").fetchall()
        out = [dict(r) for r in rows]
        if args.json:
            print(json.dumps(out, indent=2, default=str))
        else:
            print(f"crop_memory: {len(out)} row(s)")
            for r in out[:30]:
                print(f"  [{r.get('origin')}] {r.get('event_type')} zone={r.get('zone_id') or '-'} times={r.get('times_seen') or 1} at={str(r.get('event_at') or '')[:10]} exp={str(r.get('expires_at') or '')[:10]}")
        return 0
    finally:
        conn.close()


def cmd_scan(args) -> int:
    import shutil
    from .core import pipeline

    cfg = load_config()
    if args.scan_command == "add":
        if args.image:
            src = Path(args.image)
            if not src.is_file():
                print(f"image not found: {src}")
                return 2
            dst = cfg.inputs_dir / f"full_crop{src.suffix.lower()}"
            shutil.copy2(src, dst)
        if args.corners:
            csrc = Path(args.corners)
            if csrc.is_file():
                shutil.copy2(csrc, cfg.inputs_dir / "corners.json")
        res = pipeline.analyze(
            cfg,
            anchor_override=args.survey_date,
            operator_name=getattr(args, "operator", "local_operator"),
            operator_role=getattr(args, "role", "operator"),
        )
        print(f"scan added: {res['run_id']} (survey_date={args.survey_date or 'from crop.json'})")
        return 0
    return 0


def cmd_sync(args) -> int:
    from .core import sync as sync_mod
    from .store import local_db

    cfg = load_config()
    if args.import_check:
        res = sync_mod.validate_sync_package(Path(args.import_check))
        print(json.dumps(res, indent=2) if args.json else f"sync import-check: valid={res.get('valid')} records={res.get('record_count', 0)} files={res.get('file_count', 0)}")
        return 0 if res.get("valid") else 2
    conn = local_db.connect(cfg.db_path)
    try:
        if args.dry_run:
            res = sync_mod.build_sync_package(cfg, conn, export_files=False)
            m = res["manifest"]
            print(json.dumps(m, indent=2) if args.json else f"sync dry-run: {m['record_count']} pending record(s), {len(m['files'])} file(s)")
            return 0
        res = sync_mod.build_sync_package(cfg, conn, export_files=True)
        m = res["manifest"]
        print(json.dumps(res, indent=2) if args.json else f"sync export: {m['record_count']} record(s) -> {res['package_dir']}")
        return 0
    finally:
        conn.close()


def cmd_export_labels(args) -> int:
    from .core import verification as ver_mod

    cfg = load_config()
    out_dir = Path(args.out) if args.out else None
    res = ver_mod.export_labels(cfg, out_dir=out_dir)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"labels exported: {res['count']} item(s) -> {res['csv_path']}")
        print(f"by status: {res['by_status']}")
    return 0


def cmd_audit(args) -> int:
    from .core import audit as audit_mod
    from .store import local_db

    cfg = load_config()
    conn = local_db.connect(cfg.db_path)
    try:
        res = audit_mod.verify_chain(conn)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"audit chain: {res['status_label']} ({res['total_events']} event(s)) — {res['reason']}")
        return 0 if res["intact"] else 2
    finally:
        conn.close()


def cmd_dryness(args) -> int:
    import cv2
    from .core import calibration as cal_mod
    from .core import surface_dryness as sd_mod
    from .core.util import ensure_dir, write_json, write_text

    cfg = load_config()
    img_path = Path(args.image)
    if not img_path.is_file():
        print(f"image not found: {img_path}")
        return 2
    bgr = cv2.imread(str(img_path))
    if bgr is None:
        print(f"could not read image: {img_path}")
        return 2
    out_dir = ensure_dir(Path(args.out) if args.out else (cfg.outputs_dir / f"dryness_{img_path.stem}"))
    res = sd_mod.analyze_surface_dryness(cfg, bgr, run_dir=out_dir)
    r_path = Path(args.readings) if args.readings else None
    cal = cal_mod.calibrate_surface_dryness(res, r_path, image_id=img_path.name)
    if cal.get("calibrated"):
        res["calibrated"] = True
        res["calibration_label"] = cal.get("label", "calibrated")
    res["calibration"] = cal
    write_json(out_dir / "surface_dryness.json", res)
    html = (
        "<!DOCTYPE html><meta charset='utf-8'><title>Surface Dryness</title>"
        f"<h1>Surface Dryness — {img_path.name}</h1>"
        f"<p><strong>{res.get('calibration_label')}</strong> · dominant: {res.get('dominant_state')} · soil visible: {res.get('soil_visible_pct')}%</p>"
        f"<p>{res.get('summary_en')}</p>"
        + "".join(f"<figure><figcaption>{k}</figcaption><img src='{v}' style='max-width:480px'></figure>" for k, v in (res.get("images") or {}).items())
    )
    write_text(out_dir / "dryness_report.html", html)
    print(f"surface dryness ({res.get('calibration_label')}): dominant={res.get('dominant_state')}, soil_visible={res.get('soil_visible_pct')}%")
    print(f"written: {out_dir / 'surface_dryness.json'} and {out_dir / 'dryness_report.html'}")
    return 0


# ---------------------------------------------------------------------------
# parser
# ---------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m engine.cli", description="AgriVyaan standalone offline-first crop analysis engine. All thresholds are STARTING VALUES.")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("analyze", help="run Stage 1 + Stage 2 + change + weather (cache only) + health + report (offline)")
    p.add_argument("--run-id", default=None)
    p.add_argument("--inputs", default=None, help="inputs folder (default: engine/inputs)")
    p.add_argument("--outputs", default=None, help="outputs folder (default: engine/outputs)")
    p.add_argument("--anchor", default=None, help="as-of anchor date YYYY-MM-DD (default: survey_date in crop.json else run date)")
    p.add_argument("--offline-probe", action="store_true", help="skip the short network probe and mark the run offline")
    p.add_argument("--no-probe", action="store_true", help="do not probe the network at all")
    p.add_argument("--mode", default="both", choices=["offline", "online", "both"], help="run offline, online, or both modes (default: both)")
    p.add_argument("--operator", default="local_operator", help="self-declared local operator name")
    p.add_argument("--role", default="operator", choices=["operator", "expert", "admin"], help="self-declared local role")
    p.add_argument("--no-report", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_analyze)

    p = sub.add_parser("fetch-online", help="fetch Open-Meteo forecast + archive for the KML centroid into the local cache (separate online step)")
    p.add_argument("--geocode", action="store_true", help="also look up a place name (Open-Meteo geocoding)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_fetch_online)

    p = sub.add_parser("soil-ocr", help="make a soil card review draft from a photo (prep + OCR + parse + validate); never confirms by itself")
    p.add_argument("--image", default=None)
    p.add_argument("--offline", action="store_true", help="do not use the cloud OCR provider")
    p.add_argument("--consent", action="store_true", help="consent to send the prepped card image to Sarvam Document AI (cloud); without it no cloud call is made")
    p.add_argument("--provider", default="auto", choices=["auto", "sarvam", "tesseract"])
    p.add_argument("--manual-text", default=None, help="card text typed by the operator (same parser)")
    p.add_argument("--manual-text-file", default=None)
    p.add_argument("--manual-json", default=None, help="typed values as JSON (file path or inline JSON)")
    p.add_argument("--draft-id", default=None)
    p.add_argument("--serve", action="store_true", help="start the local review server after creating the draft")
    p.add_argument("--host", default=None)
    p.add_argument("--port", type=int, default=None)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_soil_ocr)

    p = sub.add_parser("soil-confirm", help="confirm a reviewed soil draft; writes records/soil_card.json and local.db")
    p.add_argument("--draft", default=None, help="draft id (default: latest draft)")
    p.add_argument("--ack-all", action="store_true", help="acknowledge every flag raised on the draft (only after checking the image by eye)")
    p.add_argument("--ack", action="append", default=[], help="acknowledge one flag id (repeatable)")
    p.add_argument("--checked", action="store_true", help="'I checked this' tick")
    p.add_argument("--from-json", default=None, help="edited rows/metadata JSON from the review page")
    p.set_defaults(func=cmd_soil_confirm)

    p = sub.add_parser("report", help="rebuild outputs/<run_id>/report.html from existing run files (offline)")
    p.add_argument("--run", required=True)
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("prepare-records", help="create / refresh entered earlier scans, watering, notes and soil card row in local.db")
    p.add_argument("--anchor", default=None)
    p.add_argument("--stage1", default=None, help="path to a stage1.json (default: latest measured scan in local.db)")
    p.set_defaults(func=cmd_prepare_records)

    p = sub.add_parser("models", help="show model registry status or refresh enabled flags from files on disk")
    p.add_argument("models_command", nargs="?", default="list", choices=["list", "refresh"])
    p.set_defaults(func=cmd_models)

    p = sub.add_parser("train", help="dataset cards, grouped split, fit and evaluate the optional ONNX models (see engine/ml)")
    p.add_argument("train_command", choices=["build-cards", "split", "fit", "evaluate", "registry"])
    p.add_argument("train_args", nargs=argparse.REMAINDER)
    p.set_defaults(func=cmd_train)

    p = sub.add_parser("status", help="show inputs, caches, DB counts, models and optional packages (never prints secrets)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("serve", help="local review/report web server (localhost only)")
    p.add_argument("--host", default=None)
    p.add_argument("--port", type=int, default=None)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("ai-report", help="print full AI data collection & processing breakdown and rebuild/open report.html")
    p.add_argument("--run", default=None, help="run id under outputs/ (default: latest run)")
    p.add_argument("--open", action="store_true", help="open report.html in the default browser")
    p.set_defaults(func=cmd_ai_report)

    p = sub.add_parser("export-web", help="export sanitised survey images and guide.json for web_application/public/presentation")
    p.add_argument("--run", required=True, help="run id under outputs/ or path to run folder")
    p.add_argument("--to", default="web_application/public/presentation", help="destination folder")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_export_web)

    p = sub.add_parser("doctor", help="check Python, packages, external env, keys (not values), Tesseract, network, inputs, models and disk")
    p.add_argument("--no-network", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("clean", help="delete __pycache__, .pytest_cache, and old run folders beyond --keep N")
    p.add_argument("--keep", type=int, default=3, help="number of newest run folders to keep (default: 3)")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_clean)

    p = sub.add_parser("run", help="one-command run: preflight doctor, live server, pipeline, and standalone report.html")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--offline", action="store_true")
    p.add_argument("--online", action="store_true")
    p.add_argument("--no-open", action="store_true")
    p.add_argument("--keep", type=int, default=None)
    p.add_argument("--readings", default=None, help="optional ground_readings.json for calibration")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("dryness", help="run surface dryness only on a single image for quick tuning")
    p.add_argument("--image", required=True, help="path to photo")
    p.add_argument("--readings", default=None, help="optional ground_readings.json")
    p.add_argument("--out", default=None, help="output folder")
    p.set_defaults(func=cmd_dryness)

    p = sub.add_parser("audit", help="verify tamper-evident audit hash chain in local.db")
    p.add_argument("--verify", action="store_true", help="verify hash chain integrity")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_audit)

    p = sub.add_parser("export-labels", help="export verified spot & close-up crops to outputs/labels/ for training")
    p.add_argument("--out", default=None, help="destination folder (default: outputs/labels)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_export_labels)

    p = sub.add_parser("memory", help="list or purge 180-day crop memory rows in local.db")
    p.add_argument("memory_command", choices=["list", "purge"])
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_memory)

    p = sub.add_parser("scan", help="add a new measured flight scan for the same crop")
    p.add_argument("scan_command", choices=["add"])
    p.add_argument("--image", default=None, help="path to new full_crop image")
    p.add_argument("--survey-date", default=None, help="survey date YYYY-MM-DD")
    p.add_argument("--corners", default=None, help="optional corners.json path")
    p.set_defaults(func=cmd_scan)

    p = sub.add_parser("sync", help="validate or export offline sync packages from outbox")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--export", action="store_true")
    p.add_argument("--import-check", default=None, help="path to sync package folder")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_sync)

    # Allow --operator and --role on top-level parser as well as analyze/run
    ap.add_argument("--operator", default="local_operator", help="self-declared local operator name")
    ap.add_argument("--role", default="operator", choices=["operator", "expert", "admin"], help="self-declared local role")
    return ap


_KNOWN_SUBCOMMANDS = {
    "run", "analyze", "fetch-online", "soil-ocr", "soil-confirm", "report",
    "prepare-records", "models", "train", "status", "serve", "ai-report",
    "export-web", "export-labels", "memory", "scan", "sync", "doctor", "clean", "dryness", "audit",
}


def main(argv: Optional[List[str]] = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw or (raw[0].startswith("-") and raw[0] not in ("-h", "--help")):
        raw = ["run"] + raw
    elif raw[0] not in _KNOWN_SUBCOMMANDS and raw[0] not in ("-h", "--help"):
        pass
    ap = build_parser()
    args = ap.parse_args(raw)
    try:
        return int(args.func(args) or 0)
    except KeyboardInterrupt:
        print("stopped.")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
