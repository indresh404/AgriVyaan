"""Export and sanitise a completed engine run for the web presentation.

Copies only what the presentation needs into ``<to>/data/`` and ``<to>/survey/``:
- Strips EXIF and GPS metadata from every image.
- Converts images to WebP (640 / 1280 / 1920 widths + tiny blur preview).
- Removes or coarsens precise lat/lon coordinates (keeps local metre frame).
- Requires ``consent_confirmed: true`` in ``crop.json`` if real farmer PII is flagged.
- Writes SHA-256 checksums in ``data/checksums.json``.
"""
from __future__ import annotations

import base64
import hashlib
import io
from pathlib import Path
from typing import Any, Dict, List, Optional

from .util import ensure_dir, now_iso, read_json, write_json

WIDTHS = (640, 1280, 1920)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _strip_exif_pil(src: Path):
    from PIL import Image

    with Image.open(src) as im:
        rgb = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
        clean = Image.new(rgb.mode, rgb.size)
        clean.putdata(list(rgb.getdata()))
        return clean


def _blur_preview_data_uri(im) -> str:
    from PIL import ImageFilter

    tiny = im.copy()
    tiny.thumbnail((24, 24))
    tiny = tiny.filter(ImageFilter.GaussianBlur(radius=1.5))
    buf = io.BytesIO()
    tiny.save(buf, format="WEBP", quality=55)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _export_responsive_webp(src: Path, out_dir: Path, stem: str) -> Dict[str, Any]:
    ensure_dir(out_dir)
    clean = _strip_exif_pil(src)
    w, h = clean.size
    variants: Dict[str, str] = {}
    for target_w in WIDTHS:
        if w > target_w:
            new_h = max(1, int(round(h * (target_w / float(w)))))
            resized = clean.resize((target_w, new_h))
        else:
            resized = clean
        out_path = out_dir / f"{stem}-{target_w}.webp"
        resized.save(out_path, format="WEBP", quality=82, method=4)
        variants[str(target_w)] = f"survey/{out_path.name}"
    default_path = out_dir / f"{stem}.webp"
    clean.save(default_path, format="WEBP", quality=84, method=4)
    return {
        "src": f"survey/{default_path.name}",
        "widths": variants,
        "width": w,
        "height": h,
        "blur_preview": _blur_preview_data_uri(clean),
    }


def _sanitise_guide(guide: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(guide)
    ground = dict(out.get("ground") or {})
    ground.pop("data_uri", None)
    ground["image"] = "data/ground.webp"
    frame = dict(ground.get("frame") or {})
    if isinstance(frame.get("origin_lonlat"), list) and len(frame["origin_lonlat"]) >= 2:
        frame["origin_lonlat"] = [round(float(frame["origin_lonlat"][0]), 2), round(float(frame["origin_lonlat"][1]), 2)]
        frame["approximate_area"] = True
    ground["frame"] = frame
    out["ground"] = ground

    targets: List[Dict[str, Any]] = []
    for t in out.get("targets") or []:
        item = dict(t)
        item.pop("lat", None)
        item.pop("lon", None)
        if item.get("photo"):
            p_name = Path(str(item["photo"])).stem
            item["photo"] = f"survey/{p_name}.webp"
        targets.append(item)
    out["targets"] = targets
    return out


def export_web(cfg, run_dir: Path, to_dir: Path) -> Dict[str, Any]:
    run_dir = Path(run_dir)
    to_dir = ensure_dir(Path(to_dir))
    data_dir = ensure_dir(to_dir / "data")
    survey_dir = ensure_dir(to_dir / "survey")

    crop = read_json(cfg.inputs_dir / str(cfg.get("inputs.crop_json", "crop.json")), {}) or {}
    if (crop.get("farmer_name") or crop.get("real_farmer")) and not crop.get("consent_confirmed"):
        raise ValueError("consent_confirmed: true is required in crop.json before exporting real farmer imagery.")

    stage1 = read_json(run_dir / "stage1.json", {}) or {}
    stage2 = read_json(run_dir / "stage2.json", {}) or {}
    guide = read_json(run_dir / "guide.json", {}) or {}

    # Ground image -> data/ground.webp
    ground_src = run_dir / str((guide.get("ground") or {}).get("image") or "ground.png")
    ground_info: Optional[Dict[str, Any]] = None
    if ground_src.is_file():
        clean_g = _strip_exif_pil(ground_src)
        clean_g.save(data_dir / "ground.webp", format="WEBP", quality=85, method=4)
        ground_info = {"path": "data/ground.webp", "width": clean_g.size[0], "height": clean_g.size[1], "blur_preview": _blur_preview_data_uri(clean_g)}

    # Survey images
    exported_images: Dict[str, Any] = {}
    candidates = [
        ("full_crop", cfg.inputs_dir / "full_crop.jpeg"),
        ("stage1_original", run_dir / "images" / "stage1_original.png"),
        ("stage1_exg_heat", run_dir / "images" / "stage1_exg_heat.png"),
        ("stage1_plant_mask", run_dir / "images" / "stage1_plant_mask.png"),
        ("stage1_classes", run_dir / "images" / "stage1_classes.png"),
        ("stage1_before", run_dir / "images" / "stage1_before.png"),
        ("stage1_after", run_dir / "images" / "stage1_after.png"),
    ]
    for idx in (1, 2, 3):
        candidates.append((f"closeup_{idx}", cfg.inputs_dir / f"closeup_{idx}.png"))
        candidates.append((f"stage2_closeup_{idx}_original", run_dir / "images" / f"stage2_closeup_{idx}_original.png"))
        candidates.append((f"stage2_closeup_{idx}_spot_candidates", run_dir / "images" / f"stage2_closeup_{idx}_spot_candidates.png"))

    for key, src in candidates:
        if src.is_file():
            exported_images[key] = _export_responsive_webp(src, survey_dir, key)

    sanitised_guide = _sanitise_guide(guide)
    write_json(data_dir / "guide.json", sanitised_guide)

    s1_sum = stage1.get("summary") or {}
    s1_cls = stage1.get("classes") or {}
    s2_sum = stage2.get("summary") or {}
    manifest = {
        "exported_at": now_iso(),
        "run_id": run_dir.name,
        "approximate_area": True,
        "crop": {
            "name": crop.get("name", "Crop A"),
            "crop": crop.get("crop", "potato"),
            "acres": crop.get("acres"),
            "consent_confirmed": bool(crop.get("consent_confirmed", False)),
        },
        "stage1": {
            "green_pct": s1_sum.get("green_pct"),
            "poor_area_count": s1_sum.get("poor_area_count"),
            "poor_area_total_m2": s1_sum.get("poor_area_total_m2"),
            "poor_area_share_pct": s1_sum.get("poor_area_share_pct"),
            "position_error_m": s1_sum.get("position_error_m"),
            "classes": s1_cls,
        },
        "stage2": {
            "closeup_count": s2_sum.get("closeup_count"),
            "closeups_with_spots": s2_sum.get("closeups_with_spots"),
            "total_spots": s2_sum.get("total_spots"),
            "placed_count": s2_sum.get("placed_count"),
            "note": "Possible pattern, not validated on this survey.",
        },
        "ground": ground_info,
        "images": exported_images,
    }
    write_json(data_dir / "survey_manifest.json", manifest)

    # Checksums
    checksums: Dict[str, str] = {}
    for folder in (data_dir, survey_dir):
        for p in sorted(folder.rglob("*")):
            if p.is_file() and p.name != "checksums.json":
                rel = p.relative_to(to_dir).as_posix()
                checksums[rel] = _sha256_file(p)
    write_json(data_dir / "checksums.json", {"generated_at": now_iso(), "sha256": checksums})

    return {
        "to_dir": str(to_dir),
        "images": len(exported_images),
        "checksum_files": len(checksums),
        "manifest": str(data_dir / "survey_manifest.json"),
        "guide": str(data_dir / "guide.json"),
    }
