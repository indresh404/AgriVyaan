"""Inline SVG charts for the self-contained report (no external libraries)."""
from __future__ import annotations

import html
import math
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

GREEN = "#2f7d4f"
BLUE = "#2b6fb0"
ORANGE = "#c9721c"
PURPLE = "#7a4fb0"
RED = "#c23b3b"
GREY = "#7b8780"


def _fmt(v: Optional[float], digits: int = 1) -> str:
    if v is None:
        return "-"
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return "-"


def _esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


def bar_chart(labels: Sequence[str], values: Sequence[Optional[float]], *, title: str, unit: str = "",
              color: str = GREEN, width: int = 640, height: int = 230, fmt_digits: int = 1,
              threshold: Optional[float] = None, threshold_label: str = "") -> str:
    """Simple vertical bar chart with value labels."""
    n = max(1, len(labels))
    left, right, top, bottom = 46, 12, 26, 46
    plot_w, plot_h = width - left - right, height - top - bottom
    nums = [float(v) for v in values if v is not None]
    vmax = max(nums + [threshold or 0.0] + [1e-9])
    vmax = vmax * 1.15 if vmax > 0 else 1.0
    bw = plot_w / n
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="{_esc(title)}" xmlns="http://www.w3.org/2000/svg">']
    parts.append(f'<text x="{left}" y="16" class="c-title">{_esc(title)}{(" (" + _esc(unit) + ")") if unit else ""}</text>')
    for k in range(5):
        yv = vmax * k / 4.0
        y = top + plot_h - plot_h * k / 4.0
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" class="c-grid"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" class="c-tick">{_fmt(yv, 0 if vmax > 20 else 1)}</text>')
    if threshold is not None:
        ty = top + plot_h - plot_h * min(1.0, threshold / vmax)
        parts.append(f'<line x1="{left}" y1="{ty:.1f}" x2="{width - right}" y2="{ty:.1f}" stroke="{RED}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        if threshold_label:
            parts.append(f'<text x="{width - right}" y="{ty - 4:.1f}" text-anchor="end" class="c-tick" fill="{RED}">{_esc(threshold_label)}</text>')
    step = max(1, int(math.ceil(n / 18)))
    for i, (lab, val) in enumerate(zip(labels, values)):
        x = left + i * bw
        if val is not None:
            bh = plot_h * max(0.0, min(1.0, float(val) / vmax))
            y = top + plot_h - bh
            parts.append(f'<rect x="{x + bw * 0.12:.1f}" y="{y:.1f}" width="{max(1.0, bw * 0.76):.1f}" height="{max(0.5, bh):.1f}" fill="{color}" rx="1.5"/>')
            if n <= 14:
                parts.append(f'<text x="{x + bw / 2:.1f}" y="{y - 3:.1f}" text-anchor="middle" class="c-val">{_fmt(val, fmt_digits)}</text>')
        if i % step == 0:
            parts.append(f'<text x="{x + bw / 2:.1f}" y="{height - bottom + 15}" text-anchor="middle" class="c-tick">{_esc(lab)}</text>')
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" class="c-axis"/>')
    parts.append("</svg>")
    return "".join(parts)


def line_chart(series: Sequence[Dict[str, Any]], *, title: str, unit: str = "", labels: Optional[Sequence[str]] = None,
               width: int = 720, height: int = 270, bands: Optional[List[Tuple[float, float, str, str]]] = None) -> str:
    """Multi-series line chart. series: [{name, values (list of number|None), color}]."""
    left, right, top, bottom = 46, 14, 34, 40
    plot_w, plot_h = width - left - right, height - top - bottom
    all_vals: List[float] = []
    for s in series:
        all_vals.extend(float(v) for v in (s.get("values") or []) if v is not None)
    for b in (bands or []):
        all_vals.extend([float(b[0]), float(b[1])])
    if all_vals:
        vmin, vmax = min(all_vals), max(all_vals)
    else:
        vmin, vmax = 0.0, 1.0
    if vmax - vmin < 1e-6:
        vmax = vmin + 1.0
    pad = (vmax - vmin) * 0.08
    vmin -= pad
    vmax += pad
    n = max([len(s.get("values") or []) for s in series] + [2])

    def x_at(i: int) -> float:
        return left + (plot_w * i / max(1, n - 1))

    def y_at(v: float) -> float:
        return top + plot_h - plot_h * (float(v) - vmin) / (vmax - vmin)

    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="{_esc(title)}" xmlns="http://www.w3.org/2000/svg">']
    parts.append(f'<text x="{left}" y="18" class="c-title">{_esc(title)}{(" (" + _esc(unit) + ")") if unit else ""}</text>')
    legend_x = left
    for s in series:
        parts.append(f'<line x1="{legend_x}" y1="28" x2="{legend_x + 16}" y2="28" stroke="{s.get("color", GREEN)}" stroke-width="3"/>')
        parts.append(f'<text x="{legend_x + 20}" y="31" class="c-tick">{_esc(s.get("name", ""))}</text>')
        legend_x += 26 + 7 * len(str(s.get("name", "")))
    for b in (bands or []):
        lo, hi, col, lab = b
        if hi < vmin or lo > vmax:
            continue
        y1, y2 = y_at(max(hi, vmin)), y_at(min(lo, vmax))
        parts.append(f'<rect x="{left}" y="{y1:.1f}" width="{plot_w}" height="{max(1.0, y2 - y1):.1f}" fill="{col}" opacity="0.10"/>')
    for k in range(5):
        v = vmin + (vmax - vmin) * k / 4.0
        y = y_at(v)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" class="c-grid"/>')
        parts.append(f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end" class="c-tick">{_fmt(v, 0 if (vmax - vmin) > 20 else 1)}</text>')
    if labels:
        step = max(1, int(math.ceil(n / 8)))
        for i in range(0, n, step):
            lab = labels[i] if i < len(labels) else ""
            parts.append(f'<text x="{x_at(i):.1f}" y="{height - bottom + 16}" text-anchor="middle" class="c-tick">{_esc(lab)}</text>')
    for s in series:
        vals = list(s.get("values") or [])
        col = s.get("color", GREEN)
        path: List[str] = []
        pen_down = False
        for i, v in enumerate(vals):
            if v is None:
                pen_down = False
                continue
            cmd = "L" if pen_down else "M"
            path.append(f"{cmd}{x_at(i):.1f},{y_at(float(v)):.1f}")
            pen_down = True
        if path:
            parts.append(f'<path d="{" ".join(path)}" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>')
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" class="c-axis"/>')
    parts.append("</svg>")
    return "".join(parts)


def histogram_svg(hist: Dict[str, Any], *, title: str, unit: str = "pixel count") -> str:
    bins = list(hist.get("bins") or [])
    counts = list(hist.get("counts") or [])
    threshold = hist.get("threshold")
    width, height = 640, 220
    left, right, top, bottom = 46, 12, 26, 40
    plot_w, plot_h = width - left - right, height - top - bottom
    parts = [f'<svg viewBox="0 0 {width} {height}" class="chart" role="img" aria-label="{_esc(title)}" xmlns="http://www.w3.org/2000/svg">']
    parts.append(f'<text x="{left}" y="16" class="c-title">{_esc(title)}</text>')
    if not bins or not counts:
        parts.append(f'<text x="{width / 2}" y="{height / 2}" text-anchor="middle" class="c-tick">no histogram data</text></svg>')
        return "".join(parts)
    cmax = max(counts) or 1
    lo, hi = float(bins[0]), float(bins[-1])
    bw = plot_w / max(1, len(counts))
    for i, c in enumerate(counts):
        bh = plot_h * float(c) / cmax
        x = left + i * bw
        y = top + plot_h - bh
        parts.append(f'<rect x="{x + 0.5:.1f}" y="{y:.1f}" width="{max(1.0, bw - 1):.1f}" height="{bh:.1f}" fill="{GREEN}" opacity="0.75"/>')
    if threshold is not None and hi > lo:
        tx = left + plot_w * (float(threshold) - lo) / (hi - lo)
        if left <= tx <= width - right:
            parts.append(f'<line x1="{tx:.1f}" y1="{top}" x2="{tx:.1f}" y2="{top + plot_h}" stroke="{RED}" stroke-width="1.5" stroke-dasharray="5 4"/>')
            parts.append(f'<text x="{min(tx + 4, width - right - 40):.1f}" y="{top + 12}" class="c-tick" fill="{RED}">cut {_fmt(threshold, 1)}</text>')
    for k in range(4):
        xv = lo + (hi - lo) * k / 3.0
        x = left + plot_w * k / 3.0
        parts.append(f'<text x="{x:.1f}" y="{height - bottom + 16}" text-anchor="middle" class="c-tick">{_fmt(xv, 0)}</text>')
    parts.append(f'<text x="{width - right}" y="{height - 6}" text-anchor="end" class="c-tick">ExG (0-255 scale)</text>')
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{width - right}" y2="{top + plot_h}" class="c-axis"/>')
    parts.append("</svg>")
    return "".join(parts)


def _green_fill(pct: Optional[float]) -> str:
    """Light-to-dark green fill for a zone with green cover pct (0-100)."""
    p = 0.0 if pct is None else max(0.0, min(1.0, float(pct) / 100.0))
    # interpolate from pale sand to deep green
    a = (0.86, 0.80, 0.66)
    b = (0.16, 0.45, 0.27)
    rgb = [int(round((a[i] + (b[i] - a[i]) * p) * 255)) for i in range(3)]
    return "#{:02x}{:02x}{:02x}".format(*rgb)


def crop_map_svg(stage1: Dict[str, Any], stage2: Optional[Dict[str, Any]] = None) -> str:
    """Top-down crop map in the local metre frame: zones, poor cells, ranked areas, error circle, scale bar."""
    ortho = stage1.get("ortho") or {}
    zones = stage1.get("zones") or {}
    extent = zones.get("extent_m") or ortho.get("extent_m") or [0, 0, 10, 10]
    xmin, ymin, xmax, ymax = [float(v) for v in extent]
    span_x, span_y = max(1e-6, xmax - xmin), max(1e-6, ymax - ymin)
    pad_l, pad_r, pad_t, pad_b = 22, 22, 28, 44
    max_w = 660.0
    scale = (max_w - pad_l - pad_r) / span_x
    if span_y * scale > 820:
        scale = 820.0 / span_y
    width = pad_l + pad_r + span_x * scale
    height = pad_t + pad_b + span_y * scale

    def sx(x: float) -> float:
        return pad_l + (float(x) - xmin) * scale

    def sy(y: float) -> float:
        return pad_t + (ymax - float(y)) * scale

    def poly_pts(pts: Iterable[Sequence[float]]) -> str:
        return " ".join(f"{sx(p[0]):.1f},{sy(p[1]):.1f}" for p in pts)

    parts = [f'<svg viewBox="0 0 {width:.0f} {height:.0f}" class="crop-map" role="img" aria-label="Crop map with zone grid, weak areas and error circle" xmlns="http://www.w3.org/2000/svg">']
    parts.append(
        '<defs>'
        '<pattern id="hatchPoor" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">'
        f'<rect width="8" height="8" fill="none"/><line x1="0" y1="0" x2="0" y2="8" stroke="{RED}" stroke-width="2.4"/>'
        '</pattern>'
        '<pattern id="hatchNo" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(-45)">'
        '<rect width="8" height="8" fill="#b9bfba"/><line x1="0" y1="0" x2="0" y2="8" stroke="#7b847e" stroke-width="1.6"/></pattern>'
        '</defs>'
    )
    poly = (stage1.get("georef") or {}).get("frame", {}).get("polygon_frame_m")
    if poly and len(poly) >= 3:
        parts.append(f'<polygon points="{poly_pts(poly)}" fill="#f3f1ea" stroke="#26332b" stroke-width="1.6"/>')

    # zones
    for z in zones.get("list", []):
        x0, y0, x1, y1 = sx(z["x0_m"]), sy(z["y1_m"]), sx(z["x1_m"]), sy(z["y0_m"])
        if z.get("no_data"):
            parts.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="url(#hatchNo)" stroke="#6c756f" stroke-width="0.6"/>')
        else:
            parts.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="{_green_fill(z.get("green_pct"))}" stroke="#ffffff" stroke-opacity="0.55" stroke-width="0.8"/>')
        lx, ly = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        label = z["zone_id"] + (" (no data)" if z.get("no_data") else f" · {float(z.get('green_pct') or 0):.0f}%")
        txtcol = "#ffffff" if (not z.get("no_data") and float(z.get("green_pct") or 0) > 35) else "#17231c"
        parts.append(f'<text x="{lx:.1f}" y="{ly + 3:.1f}" text-anchor="middle" class="map-zone" fill="{txtcol}">{_esc(label)}</text>')

    # poor cells (2 m) hatched
    for cell in (stage1.get("cells") or {}).get("cells", []):
        if not cell.get("poor"):
            continue
        x0, y0, x1, y1 = sx(cell["x0_m"]), sy(cell["y1_m"]), sx(cell["x1_m"]), sy(cell["y0_m"])
        parts.append(f'<rect x="{x0:.1f}" y="{y0:.1f}" width="{x1 - x0:.1f}" height="{y1 - y0:.1f}" fill="url(#hatchPoor)" fill-opacity="0.80" stroke="{RED}" stroke-width="1.6"/>')

    # weak areas
    for a in stage1.get("areas", []):
        pts = a.get("polygon_frame_m") or []
        if len(pts) < 3:
            continue
        parts.append(f'<polygon points="{poly_pts(pts)}" fill="#ffd27a" fill-opacity="0.28" stroke="#b02a2a" stroke-width="2.2" stroke-linejoin="round"/>')
        cx, cy = sx(a["x_m"]), sy(a["y_m"])
        r = 11
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="#b02a2a" stroke="#ffffff" stroke-width="1.5"/>')
        parts.append(f'<text x="{cx:.1f}" y="{cy + 4:.1f}" text-anchor="middle" class="map-area">{_esc(str(a["area_id"]).replace("P", ""))}</text>')

    # placed close-ups
    for c in (stage2 or {}).get("closeups", []):
        loc = c.get("location") or {}
        if loc.get("status") == "placed" and loc.get("x_m") is not None and loc.get("y_m") is not None:
            cx, cy = sx(loc["x_m"]), sy(loc["y_m"])
            parts.append(f'<rect x="{cx - 5:.1f}" y="{cy - 5:.1f}" width="10" height="10" fill="{BLUE}" stroke="#ffffff" stroke-width="1.5" transform="rotate(45 {cx:.1f} {cy:.1f})"/>')
            parts.append(f'<text x="{cx + 9:.1f}" y="{cy - 7:.1f}" class="map-label" fill="{BLUE}">{_esc(c["closeup_id"])}</text>')

    # position error circle around centroid
    poly_pts_list = [(float(p[0]), float(p[1])) for p in (poly or [])]
    err = float((stage1.get("georef") or {}).get("position_error_m") or 0.0)
    if poly_pts_list and err > 0:
        cx_m = sum(p[0] for p in poly_pts_list) / len(poly_pts_list)
        cy_m = sum(p[1] for p in poly_pts_list) / len(poly_pts_list)
        cx, cy = sx(cx_m), sy(cy_m)
        parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{err * scale:.1f}" fill="none" stroke="{BLUE}" stroke-width="1.6" stroke-dasharray="6 5"/>')
        parts.append(f'<text x="{cx:.1f}" y="{max(pad_t + 12, cy - err * scale - 5):.1f}" text-anchor="middle" class="map-label" fill="{BLUE}">position error ±{err:.1f} m</text>')

    # scale bar (5 m)
    bar_m = 5.0
    bar_px = bar_m * scale
    bx, by = pad_l + 4, height - 16
    parts.append(f'<line x1="{bx}" y1="{by}" x2="{bx + bar_px:.1f}" y2="{by}" stroke="#26332b" stroke-width="2.4"/>')
    parts.append(f'<line x1="{bx}" y1="{by - 4}" x2="{bx}" y2="{by + 4}" stroke="#26332b" stroke-width="2"/>')
    parts.append(f'<line x1="{bx + bar_px:.1f}" y1="{by - 4}" x2="{bx + bar_px:.1f}" y2="{by + 4}" stroke="#26332b" stroke-width="2"/>')
    parts.append(f'<text x="{bx + bar_px + 8:.1f}" y="{by + 4}" class="map-label">{bar_m:g} m</text>')
    # local frame note (the frame follows polygon edge A->B; it is not rotated to north)
    parts.append(f'<text x="{width - pad_r:.1f}" y="{pad_t - 10:.1f}" text-anchor="end" class="map-label">local frame, metres (not rotated to north)</text>')
    parts.append("</svg>")
    return "".join(parts)
