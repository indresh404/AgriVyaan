"""Environment and preflight checklist for the AgriVyaan standalone engine.

Checks Python version, required/optional packages, external env file,
key presence (never values), Tesseract, network, input files, model files,
latest run, and free disk space.
"""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path
from typing import Any, Dict, List

from . import env as env_mod
from .core import pipeline as pipeline_mod
from .models import inference as model_inference
from .online import network as network_mod
from .soil import ocr_local


def run_doctor(cfg, *, check_network: bool = True) -> Dict[str, Any]:
    """Run all preflight checks and return structured checklist items."""
    items: List[Dict[str, Any]] = []

    def add(name: str, status: str, detail: str, *, impact: str = "", fix: str = "") -> None:
        items.append({
            "name": name,
            "status": status,  # ok | warn | fail
            "detail": detail,
            "impact": impact,
            "fix": fix,
        })

    # 1. Python version
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    if sys.version_info >= (3, 10):
        add("Python", "ok", py_ver)
    else:
        add("Python", "fail", py_ver, impact="Engine requires Python 3.10+.", fix="Install Python 3.10 or newer.")

    # 2. Packages
    req_pkgs = ("yaml", "cv2", "numpy", "PIL", "shapely", "pyproj", "httpx", "textstat")
    opt_pkgs = ("onnxruntime", "torch", "timm", "huggingface_hub", "playwright")
    missing_req = [p for p in req_pkgs if importlib.util.find_spec(p) is None]
    missing_opt = [p for p in opt_pkgs if importlib.util.find_spec(p) is None]
    if not missing_req:
        add("Required packages", "ok", f"all {len(req_pkgs)} installed")
    else:
        add("Required packages", "fail", f"missing: {', '.join(missing_req)}",
            impact="Pipeline or report readability checks will fail.",
            fix="pip install -r backend/engine/requirements-engine.txt")
    if not missing_opt:
        add("Optional packages", "ok", f"all {len(opt_pkgs)} installed")
    else:
        add("Optional packages", "warn", f"missing: {', '.join(missing_opt)}",
            impact="Optional ML training/inference or browser tests are unavailable.",
            fix="Install optional packages in your external venv if needed.")

    # 3. External env file
    env_file = env_mod.active_env_file()
    if env_file:
        add("External env file", "ok", str(env_file))
    else:
        add("External env file", "warn", "none found",
            impact="Only process environment variables are used; offline mode still works.",
            fix=f"Copy engine/.env.example to {env_mod.default_user_env_path()} or set AGRI_ENV_FILE.")

    # 4. Keys present/not (never print values)
    for var, impact, fix in (
        ("SARVAM_API_KEY", "Cloud Soil Health Card OCR is disabled (Tesseract/manual still work).", "Set SARVAM_API_KEY in external .env."),
        ("HF_TOKEN", "Gated Hugging Face model/dataset downloads are disabled.", "Set HF_TOKEN in external .env."),
        ("OPEN_METEO_BASE", "Uses default https://api.open-meteo.com from config.yaml.", "Set OPEN_METEO_BASE only if overriding."),
    ):
        present = bool(cfg.env(var, ""))
        add(f"Env {var}", "ok" if present else "warn", "set" if present else "not set",
            impact="" if present else impact, fix="" if present else fix)
    offline_only = cfg.env_flag("OFFLINE_ONLY", False)
    add("Env OFFLINE_ONLY", "ok", "true (forced offline)" if offline_only else "false")

    # 5. Tesseract
    tess = ocr_local.tesseract_command(cfg)
    if tess:
        add("Tesseract OCR", "ok", str(tess))
    else:
        add("Tesseract OCR", "warn", "not found",
            impact="Offline soil card photo OCR is unavailable (manual entry still works).",
            fix="Install Tesseract and set TESSERACT_CMD in your external .env.")

    # 6. Network
    if offline_only:
        add("Network", "warn", "skipped (OFFLINE_ONLY=true)",
            impact="Online weather and geocoding are skipped; cached weather is used.",
            fix="Set OFFLINE_ONLY=false to enable online refresh.")
    elif check_network:
        probe = network_mod.probe_network(cfg, offline=False)
        if probe.get("online"):
            add("Network", "ok", probe.get("detail", "reachable"))
        else:
            add("Network", "warn", probe.get("detail", "unreachable"),
                impact="Online weather refresh is skipped; cached weather is used.",
                fix="Check internet connection or run with --offline.")

    # 7. Input files
    resolved = pipeline_mod.resolve_inputs(cfg)
    has_full = bool(resolved.get("full_crop"))
    has_kml = bool(resolved.get("kml"))
    closeups = resolved.get("closeups") or []
    if has_full and has_kml:
        add("Input files", "ok", f"full_crop + kml + {len(closeups)} close-up(s)")
    else:
        missing_in = [x for x, ok in (("full_crop.*", has_full), ("crop.kml", has_kml)) if not ok]
        add("Input files", "fail", f"missing: {', '.join(missing_in)}",
            impact="Analysis cannot run without full_crop and crop.kml.",
            fix=f"Place required files in {cfg.inputs_dir}.")

    # 8. Model files
    m_stats = model_inference.all_model_status(cfg)
    enabled_m = [m["name"] for m in m_stats if m.get("enabled")]
    if enabled_m:
        add("Model files", "ok", f"enabled: {', '.join(enabled_m)}")
    else:
        add("Model files", "warn", "no trained ONNX model enabled",
            impact="Stage 2 runs rule-based spot checks without ONNX classification.",
            fix="Train/export ONNX weights + metrics via `python -m engine train`.")

    # 9. Last run
    latest_id = None
    if cfg.outputs_dir.is_dir():
        runs = sorted([d for d in cfg.outputs_dir.iterdir() if d.is_dir() and (d / "run.json").is_file()], key=lambda p: p.name)
        if runs:
            latest_id = runs[-1].name
    if latest_id:
        add("Last run", "ok", latest_id)
    else:
        add("Last run", "warn", "none yet",
            impact="No previous report on disk.",
            fix="Run `python -m engine`.")

    # 10. Free disk
    target_dir = cfg.outputs_dir if cfg.outputs_dir.exists() else cfg.engine_dir
    usage = shutil.disk_usage(target_dir)
    free_gb = round(usage.free / (1024 ** 3), 2)
    if free_gb >= 0.5:
        add("Free disk", "ok", f"{free_gb} GB free")
    else:
        add("Free disk", "fail", f"{free_gb} GB free",
            impact="Low disk space may prevent saving outputs or images.",
            fix="Free disk space or run `python -m engine clean --keep 3`.")

    has_fail = any(i["status"] == "fail" for i in items)
    return {"ok": not has_fail, "items": items}


def print_doctor(report: Dict[str, Any], *, quiet_if_ok: bool = False) -> None:
    items = report.get("items") or []
    if quiet_if_ok and report.get("ok"):
        return
    print("AgriVyaan Engine Doctor")
    print("-" * 60)
    for it in items:
        if quiet_if_ok and it["status"] == "ok":
            continue
        tag = {"ok": "OK  ", "warn": "WARN", "fail": "FAIL"}.get(it["status"], "INFO")
        print(f"[{tag}] {it['name']}: {it['detail']}")
        if it.get("impact"):
            print(f"       stops: {it['impact']}")
        if it.get("fix"):
            print(f"       fix:   {it['fix']}")
