"""Proof files: per-area image crops, SHA-256 manifest, run index and outputs list."""
from __future__ import annotations

import html
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

from .util import ensure_dir, now_iso, read_json, rel_posix, sha256_file, sha256_json, write_json, write_text

ORIGIN_PLAIN = {
    "captured": "Survey photos and KML boundary, captured on site",
    "fetched": "Weather data, fetched online from Open-Meteo.com",
    "entered": "Values entered by the operator (soil card, earlier scans, watering, notes, crop details)",
}


def save_area_crops(stage1: Dict[str, Any], runtime: Dict[str, Any], run_dir: Path) -> Dict[str, Any]:
    """Save a photo crop around every weak area (relative path stored on the area)."""
    import cv2
    import numpy as np

    image = runtime.get("image_bgr")
    georef = runtime.get("georef")
    if image is None or georef is None:
        return {"saved": 0, "error": "runtime image or georeference missing"}
    crops_dir = ensure_dir(Path(run_dir) / "crops")
    h, w = image.shape[:2]
    saved = 0
    for area in stage1.get("areas", []):
        pts = np.asarray(area.get("polygon_frame_m") or [], dtype=np.float64)
        if pts.ndim != 2 or len(pts) < 3:
            continue
        px = georef.frame_to_img(pts)
        pad = max(8, int(round(0.25 * max(px[:, 0].max() - px[:, 0].min(), px[:, 1].max() - px[:, 1].min(), 1))))
        x0 = max(0, int(np.floor(px[:, 0].min())) - pad)
        y0 = max(0, int(np.floor(px[:, 1].min())) - pad)
        x1 = min(w, int(np.ceil(px[:, 0].max())) + pad)
        y1 = min(h, int(np.ceil(px[:, 1].max())) + pad)
        if x1 - x0 < 8 or y1 - y0 < 8:
            continue
        crop = image[y0:y1, x0:x1].copy()
        rel = f"crops/{area['area_id']}.png"
        cv2.imwrite(str(crops_dir / f"{area['area_id']}.png"), crop)
        area["crop_image"] = rel
        area["crop_px"] = [int(x1 - x0), int(y1 - y0)]
        area["crop_source_bbox_px"] = [int(x0), int(y0), int(x1), int(y1)]
        saved += 1
    return {"saved": saved, "dir": "crops"}


def file_record(path: Path, root: Path, *, role: Optional[str] = None, origin: Optional[str] = None,
                extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    rec = {
        "path": rel_posix(path, root),
        "bytes": int(path.stat().st_size),
        "sha256": sha256_file(path),
    }
    if role is not None:
        rec["role"] = role
    if origin is not None:
        rec["origin"] = origin
        rec["origin_plain"] = ORIGIN_PLAIN.get(origin, origin)
    if extra:
        rec.update(extra)
    return rec


def build_manifest(cfg, run_dir: Path, *, run_id: str, inputs: List[Dict[str, Any]],
                   config_snapshot: Dict[str, Any], extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Hash every input and every output file in the run folder (except manifest.json itself)."""
    run_dir = Path(run_dir)
    outputs: List[Dict[str, Any]] = []
    for p in sorted(run_dir.rglob("*")):
        if not p.is_file():
            continue
        if p.name == "manifest.json":
            continue
        outputs.append(file_record(p, run_dir))
    manifest = {
        "schema": 1,
        "run_id": run_id,
        "generated_at": now_iso(),
        "algorithm": "SHA-256",
        "inputs": inputs,
        "outputs": outputs,
        "config_sha256": sha256_json(config_snapshot),
        "config_file": "config_used.json",
        "note": "Hashes cover every input file and every output file in this run folder. manifest.json cannot contain its own hash. outputs/index.html is outside the run folder and is not listed.",
    }
    if extra:
        manifest.update(extra)
    write_json(run_dir / "manifest.json", manifest)
    return manifest


def refresh_manifest_entry(run_dir: Path, manifest: Dict[str, Any], rel_path: str) -> Dict[str, Any]:
    """Re-hash one output after a final rewrite (run.json carries closing timings)."""
    run_dir = Path(run_dir)
    path = run_dir / rel_path
    if not manifest or not path.is_file():
        return manifest
    rec = file_record(path, run_dir)
    outputs = manifest.get("outputs") or []
    for i, item in enumerate(outputs):
        if item.get("path") == rel_path:
            outputs[i] = rec
            break
    else:
        outputs.append(rec)
    manifest["outputs"] = outputs
    manifest["generated_at"] = now_iso()
    write_json(run_dir / "manifest.json", manifest)
    return manifest


def _find_inputs_index(outputs_root: Path) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    if not outputs_root.is_dir():
        return items
    for d in sorted(outputs_root.iterdir(), reverse=True):
        if not d.is_dir():
            continue
        idx = read_json(d / "index.json", None)
        if isinstance(idx, dict):
            idx = dict(idx)
            idx["_dir"] = d.name
            idx.setdefault("report_href", f"{d.name}/report.html")
            items.append(idx)
    items.sort(key=lambda x: str(x.get("started_at") or x.get("run_id") or ""), reverse=True)
    return items


def update_outputs_index(cfg) -> Path:
    """Write outputs/index.html listing every run (self-contained, relative links)."""
    out_root = cfg.outputs_dir
    items = _find_inputs_index(out_root)
    rows: List[str] = []
    for it in items:
        status = str(it.get("status", "unknown"))
        badge = "ok" if status == "complete" else ("warn" if status == "partial" else "bad")
        headline = it.get("headline") or {}
        rows.append(
            "<tr>"
            f"<td><a href=\"{html.escape(str(it.get('report_href')))}\">{html.escape(str(it.get('run_id')))}</a>"
            f"<div class=\"small\">{html.escape(str(it.get('started_at', '')))}</div></td>"
            f"<td><span class=\"badge {badge}\">{html.escape(status)}</span></td>"
            f"<td>{html.escape(str(headline.get('crop_name', 'unknown')))}</td>"
            f"<td class=\"num\">{html.escape(str(headline.get('poor_area_count', 'unknown')))}"
            f"<div class=\"small\">{html.escape(str(headline.get('poor_area_total_m2', 'unknown')))} m2</div></td>"
            f"<td class=\"num\">{html.escape(str(headline.get('green_pct', 'unknown')))}%</td>"
            f"<td>{html.escape(str(headline.get('weather_label', 'unknown')))}</td>"
            f"<td>{html.escape(str(headline.get('georef_mode', 'unknown')))}</td>"
            f"<td>{html.escape(', '.join(it.get('reasons') or []) or '-')}</td>"
            "</tr>"
        )
    if not rows:
        rows.append("<tr><td colspan=\"8\">No runs yet. Run: python -m engine.cli analyze</td></tr>")
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AgriVyaan engine runs</title>
<style>
  :root {{ color-scheme: light dark; --bg:#f6f7f5; --card:#ffffff; --ink:#1c2420; --muted:#5b665f; --line:#d9dfda; --accent:#2f6b46; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#121613; --card:#1b211d; --ink:#e8eee9; --muted:#a3b0a6; --line:#33403a; --accent:#7fc79b; }} }}
  html[data-theme="dark"] {{ --bg:#121613; --card:#1b211d; --ink:#e8eee9; --muted:#a3b0a6; --line:#33403a; --accent:#7fc79b; }}
  html[data-theme="light"] {{ --bg:#f6f7f5; --card:#ffffff; --ink:#1c2420; --muted:#5b665f; --line:#d9dfda; --accent:#2f6b46; }}
  body {{ margin:0; padding:16px; font:15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; background:var(--bg); color:var(--ink); }}
  h1 {{ font-size:1.35rem; margin:0 0 4px; }}
  p.lead {{ margin:0 0 16px; color:var(--muted); }}
  .wrap {{ overflow-x:auto; background:var(--card); border:1px solid var(--line); border-radius:12px; }}
  table {{ border-collapse:collapse; width:100%; min-width:760px; }}
  th, td {{ text-align:left; padding:10px 12px; border-bottom:1px solid var(--line); vertical-align:top; }}
  th {{ font-size:.8rem; text-transform:uppercase; letter-spacing:.04em; color:var(--muted); }}
  td.num {{ font-variant-numeric:tabular-nums; white-space:nowrap; }}
  .small {{ font-size:.8rem; color:var(--muted); }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:.78rem; font-weight:600; border:1px solid var(--line); }}
  .badge.ok {{ color:#1c6b3a; border-color:#7cc79a; }} .badge.warn {{ color:#8a5a00; border-color:#d8b25a; }} .badge.bad {{ color:#9b2c2c; border-color:#d98c8c; }}
  a {{ color:var(--accent); font-weight:600; }}
  .foot {{ margin-top:14px; font-size:.82rem; color:var(--muted); }}
</style>
</head>
<body>
<h1>AgriVyaan standalone engine - runs</h1>
<p class="lead">Offline-first crop analysis reports. All thresholds are STARTING VALUES. Possible patterns only; not a lab test.</p>
<div class="wrap">
<table>
<thead><tr><th>Run</th><th>Status</th><th>Crop</th><th>Weak areas</th><th>Green</th><th>Weather</th><th>Placement</th><th>Reasons (partial runs)</th></tr></thead>
<tbody>
{''.join(rows)}
</tbody>
</table>
</div>
<p class="foot">Each report is one self-contained HTML file with relative images. Open it from this folder on a USB drive or any computer. Weather data by Open-Meteo.com when online. No accuracy is claimed for this survey.</p>
</body>
</html>
"""
    return write_text(out_root / "index.html", doc)


def write_run_index(cfg, run_dir: Path, meta: Dict[str, Any]) -> Path:
    """Write outputs/<run_id>/index.json, then refresh outputs/index.html."""
    write_json(Path(run_dir) / "index.json", meta)
    update_outputs_index(cfg)
    return Path(run_dir) / "index.json"
