"""Model registry helpers.

The registry in ``engine/models/registry.json`` is the single gate for whether
a model can run: enabled plus weights file plus metrics file with
``trained: true``. Training writes a metrics file and then publishes the model
here; without both files a model stays disabled.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from engine.core.util import read_json, sha256_file, write_json
from engine.models import inference as model_inference


def registry_path(cfg) -> Path:
    return cfg.models_dir / "registry.json"


def _rel_to_engine(cfg, path: Path) -> str:
    p = Path(path)
    try:
        return p.resolve().relative_to(cfg.engine_dir.resolve()).as_posix()
    except ValueError:
        return str(p.resolve())


def summary(cfg) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for st in model_inference.all_model_status(cfg):
        out.append({
            "name": st["name"], "enabled": st["enabled"], "reason": st["reason"],
            "weights_exists": st["weights_exists"], "metrics_exists": st["metrics_exists"],
            "path": st["path"], "metrics_path": st["metrics_path"], "version": st["version"],
        })
    return out


def refresh(cfg) -> Dict[str, Any]:
    reg = model_inference.refresh_registry(cfg)
    return {"registry": str(registry_path(cfg)), "models": [
        {"name": m["name"], "enabled": bool(m.get("enabled")), "trained": bool(m.get("trained")),
         "disabled_reason": m.get("disabled_reason")} for m in reg.get("models", [])
    ]}


def publish_model(
    cfg,
    name: str,
    *,
    weights_path: Path,
    metrics_path: Path,
    version: Optional[str] = None,
) -> Dict[str, Any]:
    """Mark a model trained and point the registry at its real files.

    Refuses to enable a model when the weights file or a ``trained: true``
    metrics file is missing.
    """
    reg = read_json(registry_path(cfg), None)
    if not isinstance(reg, dict) or not isinstance(reg.get("models"), list):
        raise FileNotFoundError(f"registry not found or unreadable: {registry_path(cfg)}")
    entry = next((m for m in reg["models"] if m.get("name") == name), None)
    if entry is None:
        raise KeyError(f"{name!r} is not an entry in {registry_path(cfg)}")
    weights = Path(weights_path)
    metrics = Path(metrics_path)
    metrics_doc = read_json(metrics, None)
    problems: List[str] = []
    if not weights.is_file():
        problems.append(f"weights file not found: {weights}")
    if not metrics.is_file() or not isinstance(metrics_doc, dict):
        problems.append(f"metrics file not found or unreadable: {metrics}")
    elif metrics_doc.get("trained") is not True:
        problems.append("metrics file does not have trained=true")
    if problems:
        raise ValueError("not published: " + "; ".join(problems))
    entry["path"] = _rel_to_engine(cfg, weights)
    entry["metrics_path"] = _rel_to_engine(cfg, metrics)
    entry["trained"] = True
    entry["enabled"] = True
    entry["version"] = version or str(metrics_doc.get("version") or "1.0.0")
    entry["weights_sha256"] = sha256_file(weights)
    entry["metrics_sha256"] = sha256_file(metrics)
    entry.pop("disabled_reason", None)
    write_json(registry_path(cfg), reg)
    # Recompute the enabled flag from the files on disk so the gate is uniform.
    refreshed = model_inference.refresh_registry(cfg)
    final = next((m for m in refreshed.get("models", []) if m.get("name") == name), entry)
    return {"name": name, "enabled": bool(final.get("enabled")), "path": entry["path"],
            "metrics_path": entry["metrics_path"], "version": entry["version"]}
