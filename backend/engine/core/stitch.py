"""Dataset inspection and 4x4 drone tile stitching with manifest & quality metrics.

Reads ``order.txt``, inspects every tile and close-up, checks adjacent pairs
with ORB/RANSAC feature matching, and reconstructs ``stitched_field.png``.
When tiles are non-overlapping grid splits (insufficient RANSAC inliers),
it logs that limitation explicitly and uses the documented ``order.txt``
grid-placement fallback rather than forcing a distorted homography.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from .util import ensure_dir, rnd, write_json

_ORDER_LINE_RE = re.compile(
    r"^(tile-[a-d][1-4]\.png)\s+column\s+(\d+)\s*,\s*row\s+(\d+)",
    re.IGNORECASE,
)


def parse_order_txt(order_path: Path) -> Dict[str, Any]:
    """Parse assembly grid positions from ``order.txt``."""
    if not order_path.is_file():
        return {"found": False, "tiles": [], "cols": 4, "rows": 4, "note": "order.txt not found"}
    text = order_path.read_text(encoding="utf-8", errors="replace")
    tiles: List[Dict[str, Any]] = []
    for raw in text.splitlines():
        m = _ORDER_LINE_RE.match(raw.strip())
        if m:
            tiles.append({
                "file": m.group(1),
                "col": int(m.group(2)),
                "row": int(m.group(3)),
            })
    cols = max((t["col"] for t in tiles), default=4)
    rows = max((t["row"] for t in tiles), default=4)
    return {
        "found": True,
        "source": str(order_path.name),
        "raw_header": " | ".join(line.strip() for line in text.splitlines()[:3] if line.strip()),
        "cols": cols,
        "rows": rows,
        "tiles": tiles,
    }


def _inspect_image(path: Path, orb, sift=None, *, is_closeup: bool = False) -> Dict[str, Any]:
    if not path.is_file():
        return {"file": path.name, "exists": False, "suitable": False, "reason": "file missing"}
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    try:
        with Image.open(path) as im:
            fmt = im.format
            mode = im.mode
            w, h = im.size
    except Exception as exc:  # noqa: BLE001
        return {"file": path.name, "exists": True, "corrupted": True, "suitable": False, "reason": str(exc)}

    bgr = cv2.imread(str(path))
    if bgr is None:
        return {"file": path.name, "exists": True, "corrupted": True, "suitable": False, "reason": "OpenCV decode failed"}

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_v = float(gray.mean())
    std_v = float(gray.std())
    kp_orb = len(orb.detect(gray, None))
    kp_sift = len(sift.detect(gray, None)) if sift is not None else 0

    out: Dict[str, Any] = {
        "file": path.name,
        "exists": True,
        "corrupted": False,
        "format": fmt,
        "mode": mode,
        "width": int(w),
        "height": int(h),
        "sha256": sha,
        "blur_laplacian": rnd(blur, 2),
        "mean_brightness": rnd(mean_v, 2),
        "contrast_std": rnd(std_v, 2),
        "orb_keypoints": int(kp_orb),
        "sift_keypoints": int(kp_sift),
        "sufficient_features": kp_orb >= 50,
        "suitable": blur >= 20.0 and w >= 100 and h >= 100,
    }
    if is_closeup:
        b, g, r = cv2.split(bgr.astype(np.float32))
        exg = 2.0 * g - r - b
        green_pct = float(np.count_nonzero(exg > 20.0) / max(1, exg.size) * 100.0)
        out["green_exg_pct"] = rnd(green_pct, 2)
        out["resembles_leaf_inspection"] = green_pct >= 5.0 and blur >= 35.0
    return out


def inspect_dataset(dataset_dir: Path) -> Dict[str, Any]:
    """Inspect every tile, close-up, and adjacent pair overlap in ``dataset_dir``."""
    order = parse_order_txt(dataset_dir / "order.txt")
    orb = cv2.ORB_create(nfeatures=1000)
    sift = cv2.SIFT_create() if hasattr(cv2, "SIFT_create") else None
    bf = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=False)

    tile_entries = order.get("tiles") or [
        {"file": f"tile-{c}{r}.png", "col": ci + 1, "row": ri + 1}
        for ri, r in enumerate(("1", "2", "3", "4"))
        for ci, c in enumerate(("a", "b", "c", "d"))
    ]

    tiles_info: List[Dict[str, Any]] = []
    hashes: Dict[str, List[str]] = {}
    grid_map: Dict[Tuple[int, int], Path] = {}

    for entry in tile_entries:
        p = dataset_dir / entry["file"]
        info = _inspect_image(p, orb, sift, is_closeup=False)
        info["col"] = entry["col"]
        info["row"] = entry["row"]
        tiles_info.append(info)
        if info.get("sha256"):
            hashes.setdefault(info["sha256"], []).append(entry["file"])
        if info.get("exists") and not info.get("corrupted"):
            grid_map[(entry["col"], entry["row"])] = p

    closeups_info: List[Dict[str, Any]] = []
    for i in (1, 2, 3):
        p = dataset_dir / f"closeup_{i}.png"
        info = _inspect_image(p, orb, sift, is_closeup=True)
        closeups_info.append(info)
        if info.get("sha256"):
            hashes.setdefault(info["sha256"], []).append(p.name)

    # Pairwise adjacency feature matching & seam continuity
    adjacency: List[Dict[str, Any]] = []
    cols = order.get("cols", 4)
    rows = order.get("rows", 4)

    def _eval_pair(p1: Path, p2: Path, direction: str) -> Dict[str, Any]:
        g1 = cv2.imread(str(p1), cv2.IMREAD_GRAYSCALE)
        g2 = cv2.imread(str(p2), cv2.IMREAD_GRAYSCALE)
        if g1 is None or g2 is None:
            return {"pair": f"{p1.name}->{p2.name}", "direction": direction, "orb_good_matches": 0, "ransac_inliers": 0, "seam_edge_mad": None}
        k1, d1 = orb.detectAndCompute(g1, None)
        k2, d2 = orb.detectAndCompute(g2, None)
        good_m = []
        inliers = 0
        if d1 is not None and d2 is not None and len(d1) >= 8 and len(d2) >= 8:
            matches = bf.knnMatch(d1, d2, k=2)
            for pair in matches:
                if len(pair) == 2 and pair[0].distance < 0.75 * pair[1].distance:
                    good_m.append(pair[0])
            if len(good_m) >= 6:
                pts1 = np.float32([k1[m.queryIdx].pt for m in good_m])
                pts2 = np.float32([k2[m.trainIdx].pt for m in good_m])
                _, mask = cv2.findHomography(pts2, pts1, cv2.RANSAC, 4.0)
                if mask is not None:
                    inliers = int(mask.sum())
        if direction == "horizontal":
            e1 = g1[:, -1].astype(np.float32)
            e2 = g2[:, 0].astype(np.float32)
        else:
            e1 = g1[-1, :].astype(np.float32)
            e2 = g2[0, :].astype(np.float32)
        n = min(len(e1), len(e2))
        seam_mad = rnd(float(np.mean(np.abs(e1[:n] - e2[:n]))), 2)
        return {
            "pair": f"{p1.name}->{p2.name}",
            "direction": direction,
            "orb_good_matches": len(good_m),
            "ransac_inliers": inliers,
            "seam_edge_mad": seam_mad,
        }

    for r in range(1, rows + 1):
        for c in range(1, cols):
            if (c, r) in grid_map and (c + 1, r) in grid_map:
                adjacency.append(_eval_pair(grid_map[(c, r)], grid_map[(c + 1, r)], "horizontal"))
    for r in range(1, rows):
        for c in range(1, cols + 1):
            if (c, r) in grid_map and (c, r + 1) in grid_map:
                adjacency.append(_eval_pair(grid_map[(c, r)], grid_map[(c, r + 1)], "vertical"))

    max_inliers = max((a["ransac_inliers"] for a in adjacency), default=0)
    mean_seam_mad = rnd(
        sum(a["seam_edge_mad"] for a in adjacency if a["seam_edge_mad"] is not None)
        / max(1, sum(1 for a in adjacency if a["seam_edge_mad"] is not None)),
        2,
    )
    duplicates = [files for files in hashes.values() if len(files) > 1]
    missing_tiles = [t["file"] for t in tiles_info if not t.get("exists")]

    return {
        "dataset_dir": str(dataset_dir),
        "order": order,
        "tile_count": len(tiles_info),
        "missing_tiles": missing_tiles,
        "duplicates": duplicates,
        "tiles": tiles_info,
        "closeups": closeups_info,
        "adjacency": adjacency,
        "overlap_assessment": {
            "sufficient_feature_overlap": max_inliers >= 12,
            "max_ransac_inliers": max_inliers,
            "mean_seam_edge_mad": mean_seam_mad,
            "method_recommended": "homography_stitch" if max_inliers >= 12 else "documented_grid_fallback",
            "note": (
                "Adjacent tiles have sufficient feature overlap for RANSAC homography alignment."
                if max_inliers >= 12
                else f"Tiles are non-overlapping 4x4 grid splits (max RANSAC inliers={max_inliers}, mean seam edge MAD={mean_seam_mad}). "
                     "Forcing homography alignment would distort geometry; using documented order.txt grid placement."
            ),
        },
    }


def stitch_dataset(dataset_dir: Path, out_dir: Path) -> Dict[str, Any]:
    """Inspect dataset and reconstruct ``stitched_field.png`` + manifests."""
    ensure_dir(out_dir)
    inspection = inspect_dataset(dataset_dir)
    write_json(out_dir / "dataset_inspection.json", inspection)

    order = inspection["order"]
    cols = int(order.get("cols", 4))
    rows = int(order.get("rows", 4))
    tiles_by_pos: Dict[Tuple[int, int], Dict[str, Any]] = {
        (int(t["col"]), int(t["row"])): t for t in inspection["tiles"]
    }

    # Compute column widths and row heights from actual tile dimensions
    col_widths: List[int] = []
    for c in range(1, cols + 1):
        ws = [int(tiles_by_pos[(c, r)]["width"]) for r in range(1, rows + 1) if (c, r) in tiles_by_pos and tiles_by_pos[(c, r)].get("width")]
        col_widths.append(max(ws) if ws else 272)

    row_heights: List[int] = []
    for r in range(1, rows + 1):
        hs = [int(tiles_by_pos[(c, r)]["height"]) for c in range(1, cols + 1) if (c, r) in tiles_by_pos and tiles_by_pos[(c, r)].get("height")]
        row_heights.append(max(hs) if hs else 362)

    total_w = sum(col_widths)
    total_h = sum(row_heights)
    canvas = np.zeros((total_h, total_w, 3), dtype=np.uint8)

    col_offsets = [sum(col_widths[:i]) for i in range(cols)]
    row_offsets = [sum(row_heights[:i]) for i in range(rows)]

    tile_regions: List[Dict[str, Any]] = []
    brightness_vals: List[float] = []
    for r in range(1, rows + 1):
        for c in range(1, cols + 1):
            tinfo = tiles_by_pos.get((c, r))
            x0 = col_offsets[c - 1]
            y0 = row_offsets[r - 1]
            w_exp = col_widths[c - 1]
            h_exp = row_heights[r - 1]
            if not tinfo or not tinfo.get("exists") or tinfo.get("corrupted"):
                tile_regions.append({
                    "tile_id": f"tile-{chr(96+c)}{r}",
                    "file": tinfo["file"] if tinfo else f"tile-{chr(96+c)}{r}.png",
                    "col": c,
                    "row": r,
                    "status": "missing",
                    "bbox_px": [x0, y0, x0 + w_exp, y0 + h_exp],
                })
                continue
            img = cv2.imread(str(dataset_dir / tinfo["file"]))
            if img is None:
                continue
            ih, iw = img.shape[:2]
            canvas[y0 : y0 + ih, x0 : x0 + iw] = img
            brightness_vals.append(float(tinfo.get("mean_brightness") or 0.0))
            tile_regions.append({
                "tile_id": Path(tinfo["file"]).stem,
                "file": tinfo["file"],
                "col": c,
                "row": r,
                "status": "placed",
                "sha256": tinfo["sha256"],
                "width": iw,
                "height": ih,
                "bbox_px": [x0, y0, x0 + iw, y0 + ih],
                "norm_bbox": [
                    rnd(x0 / total_w, 5),
                    rnd(y0 / total_h, 5),
                    rnd((x0 + iw) / total_w, 5),
                    rnd((y0 + ih) / total_h, 5),
                ],
            })

    stitched_path = out_dir / "stitched_field.png"
    cv2.imwrite(str(stitched_path), canvas)

    # Preview with tile grid + tile IDs overlaid
    preview = canvas.copy()
    for reg in tile_regions:
        x0, y0, x1, y1 = reg["bbox_px"]
        cv2.rectangle(preview, (x0, y0), (x1 - 1, y1 - 1), (80, 220, 140), 1)
        cv2.putText(preview, reg["tile_id"], (x0 + 8, y0 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 3, cv2.LINE_AA)
        cv2.putText(preview, reg["tile_id"], (x0 + 8, y0 + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (140, 255, 190), 1, cv2.LINE_AA)
    preview_path = out_dir / "stitched_field_preview.png"
    cv2.imwrite(str(preview_path), preview)

    brightness_spread = rnd(max(brightness_vals) - min(brightness_vals), 2) if brightness_vals else 0.0
    manifest = {
        "schema": 1,
        "method": inspection["overlap_assessment"]["method_recommended"],
        "order_source": order.get("source"),
        "grid": {"cols": cols, "rows": rows},
        "output_image": "stitched_field.png",
        "preview_image": "stitched_field_preview.png",
        "output_dimensions_px": {"width": total_w, "height": total_h},
        "tiles_placed": sum(1 for r in tile_regions if r["status"] == "placed"),
        "tiles_missing": sum(1 for r in tile_regions if r["status"] == "missing"),
        "tiles": tile_regions,
    }
    quality = {
        "schema": 1,
        "method": manifest["method"],
        "feature_detector": "ORB + SIFT inspection; RANSAC homography check",
        "sufficient_overlap_for_homography": inspection["overlap_assessment"]["sufficient_feature_overlap"],
        "max_ransac_inliers": inspection["overlap_assessment"]["max_ransac_inliers"],
        "mean_seam_edge_mad": inspection["overlap_assessment"]["mean_seam_edge_mad"],
        "brightness_spread": brightness_spread,
        "tiles_placed": manifest["tiles_placed"],
        "tiles_total": len(tile_regions),
        "completeness_pct": rnd(manifest["tiles_placed"] / max(1, len(tile_regions)) * 100.0, 1),
        "limitation_note": inspection["overlap_assessment"]["note"],
    }
    write_json(out_dir / "stitch_manifest.json", manifest)
    write_json(out_dir / "stitch_quality.json", quality)
    return {
        "stitched_path": stitched_path,
        "preview_path": preview_path,
        "inspection": inspection,
        "manifest": manifest,
        "quality": quality,
    }
