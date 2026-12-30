"""Report sections, part 1: helpers, header, at a glance, timeline, Stage 1, crop map, Stage 2."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence

from . import charts

DISCLAIMER = "This is a possible pattern, not a lab test."
NO_ACCURACY = "No accuracy is claimed for this survey."


def esc(value: Any) -> str:
    import html

    return html.escape("" if value is None else str(value), quote=True)


def fmt(value: Any, digits: int = 1, dash: str = "unknown") -> str:
    if value is None:
        return dash
    if isinstance(value, bool):
        return "yes" if value else "no"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return esc(value)


def badge(text: Any, kind: str = "") -> str:
    cls = f"badge {kind}".strip()
    return f'<span class="{cls}">{esc(text)}</span>'


def section(num: str, sec_id: str, title: str, body: str, extra: str = "") -> str:
    return (
        f'<section class="card" id="{esc(sec_id)}">'
        f'<h2><span class="section-num">{esc(num)}</span> {esc(title)} {extra}</h2>'
        f"{body}</section>"
    )


def figure(src: str, caption: str = "", alt: str = "", cls: str = "") -> str:
    if not src:
        return ""
    cap = f"<figcaption>{esc(caption)}</figcaption>" if caption else ""
    return (
        f'<figure class="figure {cls}"><img src="{esc(src)}" alt="{esc(alt or caption)}" loading="lazy">'
        f"{cap}</figure>"
    )


def table(headers: Sequence[str], rows: Iterable[Sequence[Any]], *, num_cols: Iterable[int] = (), row_classes: Optional[Sequence[str]] = None) -> str:
    num = set(num_cols)
    cls_num = ' class="num"'
    out = ['<div class="table-wrap"><table><thead><tr>']
    for i, h in enumerate(headers):
        out.append(f"<th{cls_num if i in num else ''}>{esc(h)}</th>")
    out.append("</tr></thead><tbody>")
    rows_list = list(rows)
    for r_i, row in enumerate(rows_list):
        rc = ""
        if row_classes and r_i < len(row_classes) and row_classes[r_i]:
            rc = f' class="{esc(row_classes[r_i])}"'
        out.append(f"<tr{rc}>")
        for i, cell in enumerate(row):
            out.append(f"<td{cls_num if i in num else ''}>{cell}</td>")
        out.append("</tr>")
    if not rows_list:
        out.append(f'<tr><td colspan="{len(headers)}">No rows.</td></tr>')
    out.append("</tbody></table></div>")
    return "".join(out)


def stat(label: str, value: Any, sub: str = "") -> str:
    s = f'<div class="stat"><div class="k">{esc(label)}</div><div class="v">{value}</div>'
    if sub:
        s += f'<div class="s">{sub}</div>'
    return s + "</div>"


def graph_note(title: str, text: str) -> str:
    return f'<div class="graph-note"><b>How to read — {esc(title)}:</b> {esc(text)}</div>'


def _status_kind(status: str) -> str:
    s = str(status or "").lower()
    if s in ("ok", "complete", "passed", "confirmed", "placed"):
        return "ok"
    if s in ("failed", "missing", "error", "no_history", "not_set"):
        return "bad" if s in ("failed", "error") else "warn"
    return "warn"


# ---------------------------------------------------------------------------
# header
# ---------------------------------------------------------------------------
def header_html(run: Dict[str, Any], stage1: Dict[str, Any], weather: Dict[str, Any], health: Dict[str, Any], verifications: Optional[Dict[str, Any]] = None) -> str:
    status = str(run.get("status", "unknown"))
    net = run.get("network") or {}
    online_used = bool(weather.get("status") in ("ok", "partial"))
    mode = "ONLINE (cached weather)" if online_used else "OFFLINE"
    mode_kind = "info" if online_used else "ok"
    crop = stage1.get("crop") or {}
    summary = stage1.get("summary") or {}
    fee = health.get("water") or {}
    ver = verifications or {}
    checked_n = int(ver.get("checked_spots", 0))
    total_n = int(ver.get("total_spots", len(stage1.get("areas") or [])))
    banner_txt = ver.get("banner") or f"Checked by a person: {checked_n} of {total_n} spots"
    sync = run.get("sync_status") or {}
    sync_txt = f"Sync: {sync.get('pending', 0)} pending"
    parts: List[str] = []
    parts.append(
        '<section class="card" id="header">'
        f'<h1>AgriVyaan crop check report — run {esc(run.get("run_id"))}</h1>'
        '<div class="chips">'
        f'<span class="badge {"ok" if checked_n > 0 else "warn"}" id="human-checked-banner" data-total-spots="{total_n}">{esc(banner_txt)}</span>'
        f'{badge("status: " + status, "ok" if status == "complete" else "warn")}'
        f'{badge(mode, mode_kind)}'
        f'{badge("Scanned by: " + str(run.get("operator_name", "local_operator")) + " (" + str(run.get("operator_role", "operator")) + ")", "info")}'
        f'{badge(sync_txt, "info")}'
        f'{badge("Possible pattern only", "warn")}'
        f'{badge("Thresholds: STARTING VALUES", "info")}'
        "</div>"
    )
    if status == "partial":
        reasons = run.get("partial_reasons") or []
        hint = ""
        if any("corners.json" in str(r) for r in reasons):
            hint = " <small>(Approximate bounding-box placement is used when 4 corner points in <code>inputs/corners.json</code> are not yet picked via <code>tools/pick_corners.html</code>.)</small>"
        parts.append('<div class="flag"><b>Partial run.</b> Some data or steps are missing: ' + esc("; ".join(reasons) or "not stated") + hint + "</div>")
    parts.append('<div class="grid cols-4" style="margin-top:10px">')
    parts.append(stat("Crop", esc(crop.get("crop", "unknown")), esc(crop.get("name", ""))))
    parts.append(stat("As-of anchor date", esc(run.get("anchor_date", "unknown")), esc(run.get("anchor_source", ""))))
    parts.append(stat("Run started", esc(str(run.get("started_at", ""))[:19]).replace("T", " "), "UTC"))
    parts.append(stat("Weather fetched", esc(str(weather.get("fetched_at") or "never")[:19]).replace("T", " "), esc("cache age " + fmt(weather.get("age_hours"), 1) + " h") if weather.get("age_hours") is not None else "no cached weather"))
    parts.append("</div>")
    parts.append(
        '<div class="flag info" style="margin-top:10px">'
        f"<b>{esc(DISCLAIMER)}</b> {esc(NO_ACCURACY)} "
        "Stage 1 shows less vegetation or colour difference, not a diagnosis. "
        "Close-up spots are possible patterns and need an operator or expert check. "
        "No disease is confirmed by this report. No pesticide dose, brand, yield or harvest window is given."
        "</div>"
    )
    inputs = run.get("inputs") or []
    if inputs:
        src = ", ".join(f"{i.get('file', '?')} ({i.get('origin', 'unknown')})" for i in inputs)
        parts.append(f'<p class="small">Inputs used: {esc(src)}. Hashes are in <code>manifest.json</code>.</p>')
    georef_mode = (stage1.get("georef") or {}).get("mode") or summary.get("georef_mode") or "unknown"
    if georef_mode != "corner_homography":
        parts.append(
            '<div class="flag warn" style="margin-top:8px">'
            '<b>Approximate corner placement in use.</b> Open <code>engine/tools/pick_corners.html</code> in your browser, '
            'pick 4 matching corners on the photo and KML polygon, save <code>inputs/corners.json</code>, and re-run <code>python -m engine analyze</code>.'
            '</div>'
        )
    if run.get("partial_reasons"):
        pass
    parts.append("</section>")
    return "".join(parts)


# ---------------------------------------------------------------------------
# at a glance
# ---------------------------------------------------------------------------
def glance_html(run: Dict[str, Any], stage1: Dict[str, Any], stage2: Dict[str, Any], weather: Dict[str, Any],
                health: Dict[str, Any], change: Dict[str, Any], soil: Optional[Dict[str, Any]]) -> str:
    s = stage1.get("summary") or {}
    closeups = stage2.get("closeups") or []
    spots = sum(int(c.get("spot_count") or 0) for c in closeups)
    max_aff = max([float(c.get("affected_share_pct") or 0.0) for c in closeups], default=0.0)
    areas = stage1.get("areas") or []
    worst = s.get("worst_zone") or "unknown"
    w_html = ""
    if weather.get("status") == "missing":
        w_html = badge("weather unknown", "warn")
    else:
        adv = (weather.get("water_advice") or {}).get("action", "unknown")
        w_html = badge(f"water advice: {adv}", "info") + f'<div class="s">{esc(weather.get("label", ""))}</div>'
    soil_html = badge("soil card: not entered", "warn") if not soil else badge("soil card: confirmed baseline", "ok")
    body = ['<p class="small"><b>Who scanned:</b> ' + esc(run.get("operator_name", "local_operator"))
            + f' ({esc(run.get("operator_role", "operator"))}) · <b>Model used:</b> '
            + esc(", ".join(m.get("name", "") for m in (run.get("models_enabled") or [])) or "rule-based only (leaf model disabled)")
            + ' · <b>Verified:</b> see human verification banner above. <span class="tiny muted">(Local identities are self-declared until backend login exists.)</span></p>']
    body.append('<div class="grid cols-4">')
    body.append(stat("Weak areas found", esc(s.get("poor_area_count", 0)), "ranked P1, P2, …"))
    body.append(stat("Weak area size", f'{fmt(s.get("poor_area_total_m2"), 1)} m²', f'{fmt(s.get("poor_area_share_pct"), 2)}% of the crop area'))
    body.append(stat("Green cover", f'{fmt(s.get("green_pct"), 1)}%', "of crop pixels (HSV classes)"))
    body.append(stat("Dry / yellow + brown", f'{fmt(s.get("dry_pct"), 1)}%', "of crop pixels"))
    body.append(stat("Worst zone", esc(worst), "lowest green cover"))
    body.append(stat("Position error", f'±{fmt(s.get("position_error_m"), 2)} m', esc(s.get("georef_mode", ""))))
    body.append(stat("Close-up spots", esc(spots), f"{len(closeups)} close-up photo(s)"))
    body.append(stat("Largest visible affected share", f"{fmt(max_aff, 2)}%", "of plant pixels in a close-up, not yield loss"))
    change_is_measured = (change.get("status") == "ok") and (change.get("previous_origin") == "captured")
    change_label = (change.get("summary") or {}).get("label", "Fly the same crop again to see change") if change_is_measured else "Fly the same crop again to see change"
    change_sub = change.get("status", "no_history") if change_is_measured else "entered history excluded"
    body.append(stat("Change vs previous scan", esc(change_label), esc(change_sub)))
    body.append(stat("Weather", w_html, "cached weather only; never fetched by this report"))
    body.append(stat("Soil card", soil_html, "entered values, baseline only"))
    body.append(stat("Top priority zone", esc((health.get("next_steps") or [{}])[0].get("title", "unknown"))[:60], "fusion ranking, STARTING VALUES weights"))
    body.append("</div>")
    body.append('<p class="small">Every number above is read from the engine output files in this run folder. Thresholds in '
                '<code>config.yaml</code> are STARTING VALUES. ' + esc(DISCLAIMER) + " " + esc(NO_ACCURACY) + "</p>")
    return section("01", "glance", "At a glance", "".join(body))


# ---------------------------------------------------------------------------
# process timeline
# ---------------------------------------------------------------------------
def timeline_html(run: Dict[str, Any]) -> str:
    steps = run.get("timings") or []
    slow_s = float(run.get("slow_step_s") or 30.0)
    rows: List[List[str]] = []
    classes: List[str] = []
    for st in steps:
        dur = float(st.get("duration_s") or 0.0)
        cls = "slow" if st.get("slow") else ("failed" if st.get("status") == "failed" else "")
        classes.append(cls)
        st_kind = _status_kind(st.get("status", ""))
        rows.append([
            f'<code>{esc(st.get("step"))}</code>',
            esc(st.get("label", "")),
            f'<span class="badge {esc(st.get("mode", "offline"))}">{esc(st.get("mode", ""))}</span>',
            f'<span class="badge {st_kind}">{esc(st.get("status", ""))}</span>',
            f'{dur:.2f} s' + (' <span class="badge warn">over ' + esc(f"{slow_s:g}") + ' s</span>' if st.get("slow") else ""),
            esc(st.get("detail", "")),
        ])
    slow = [st for st in steps if st.get("slow")]
    total = sum(float(st.get("duration_s") or 0.0) for st in steps)
    body = [table(["Step", "What it does", "Mode", "Status", "Time", "Detail"], rows, num_cols=(4,), row_classes=classes)]
    body.append('<div class="grid cols-4" style="margin-top:8px">')
    body.append(stat("Steps recorded", str(len(steps)), "each step timed"))
    body.append(stat("Total time", f"{total:.2f} s", "sum of steps"))
    body.append(stat("Slow-step limit", f"{slow_s:g} s", "config report.slow_step_s"))
    body.append(stat("Steps over the limit", str(len(slow)), esc(", ".join(st.get("step", "") for st in slow)) if slow else "none"))
    body.append("</div>")
    body.append('<p class="small">Rows highlighted in yellow took longer than ' + esc(f"{slow_s:g}") + ' s and are flagged as slow. '
                '“entered” means operator-entered records; “offline” means local computation; “online” or “cache” means fetched weather data was read.</p>')
    return section("02", "timeline", "Process timeline", "".join(body))


# ---------------------------------------------------------------------------
# Stage 1 walkthrough
# ---------------------------------------------------------------------------
def _cells_hist(stage1: Dict[str, Any]) -> str:
    cells = [c for c in ((stage1.get("cells") or {}).get("cells") or []) if not c.get("no_data")]
    if not cells:
        return ""
    bins = [0] * 10
    for c in cells:
        g = max(0.0, min(99.999, float(c.get("green_pct") or 0.0)))
        bins[int(g // 10)] += 1
    body = ['<svg viewBox="0 0 640 190" class="chart" role="img" aria-label="Distribution of green cover across 2 m cells" xmlns="http://www.w3.org/2000/svg">',
            '<text x="46" y="16" class="c-title">Green cover across 2 m cells (% of cell pixels in 10% bands)</text>']
    x0, plot_w, plot_h, top = 46, 582, 120, 30
    vmax = max(bins) or 1
    bw = plot_w / 10
    for i, b in enumerate(bins):
        bh = plot_h * b / vmax
        body.append(f'<rect x="{x0 + i * bw + 4:.1f}" y="{top + plot_h - bh:.1f}" width="{bw - 8:.1f}" height="{bh:.1f}" fill="#2f7d4f" opacity="0.8"/>')
        if b:
            body.append(f'<text x="{x0 + i * bw + bw / 2:.1f}" y="{top + plot_h - bh - 3:.1f}" text-anchor="middle" class="c-val">{b}</text>')
        body.append(f'<text x="{x0 + i * bw + bw / 2:.1f}" y="{top + plot_h + 16:.1f}" text-anchor="middle" class="c-tick">{i * 10}–{i * 10 + 10}</text>')
    body.append(f'<line x1="{x0}" y1="{top + plot_h}" x2="{x0 + plot_w}" y2="{top + plot_h}" class="c-axis"/>')
    body.append("</svg>")
    return "".join(body)


def stage1_html(stage1: Dict[str, Any], images: Dict[str, Any]) -> str:
    kml = stage1.get("kml") or {}
    geo = stage1.get("georef") or {}
    q = stage1.get("quality") or {}
    veg = stage1.get("vegetation") or {}
    cls = stage1.get("classes") or {}
    cells = stage1.get("cells") or {}
    zones = stage1.get("zones") or {}
    areas = stage1.get("areas") or []
    summary = stage1.get("summary") or {}
    merge = stage1.get("area_merge") or {}
    crop = stage1.get("crop") or {}
    imgs = stage1.get("images") or {}

    def rel(key: str) -> str:
        return str(imgs.get(key) or "")

    parts: List[str] = []
    parts.append('<p class="lead">Stage 1 reads the whole-crop survey photo with the KML boundary. It reports where vegetation looks '
                 'less green or more yellow/brown. That is a visible pattern, not a diagnosis.</p>')
    parts.append('<ol class="steps">')

    # 1 KML
    acre = kml.get("acres_comparison") or {}
    s1 = ['<h3>KML boundary and area</h3>']
    s1.append(table(["Measure", "Value"], [
        ["Source file", f'<code>{esc(kml.get("source", ""))}</code> {badge("origin: " + str(kml.get("origin", "captured")), "ok")}'],
        ["Parser", esc(kml.get("parser", ""))],
        ["Polygon vertices", esc(kml.get("vertex_count", ""))],
        ["Geodesic area (pyproj Geod)", f'{fmt(kml.get("geodesic_area_m2"), 2)} m²'],
        ["Area in acres / hectares", f'{fmt(kml.get("geodesic_area_acres"), 4)} acres · {fmt(kml.get("geodesic_area_hectares"), 4)} ha'],
        ["Perimeter", f'{fmt(kml.get("perimeter_m"), 2)} m'],
        ["Centroid (lon, lat)", esc(", ".join(str(v) for v in (kml.get("centroid_lonlat") or [])))],
        ["Acres entered in crop.json", esc(crop.get("acres_entered", "not supplied"))],
        ["Acres comparison", f'{esc(acre.get("note", ""))} (difference {fmt(acre.get("difference_pct"), 2)}%)'],
    ]))
    parts.append(f"<li>{''.join(s1)}</li>")

    # 2 georef
    s2 = ['<h3>Georeference into the local metre frame</h3>']
    s2.append(f'<p>{badge(geo.get("mode", ""), "info")} {esc(geo.get("label", ""))}</p>')
    s2.append(table(["Item", "Value"], [
        ["Mode", esc(geo.get("mode", ""))],
        ["Approximate placement", "yes (corner points not used)" if geo.get("approx") else "no (corner-matched homography)"],
        ["Corner points used", esc(geo.get("source_points", 0))],
        ["Reprojection RMS / max (px)", f'{fmt(geo.get("reprojection_rms_px"), 2)} / {fmt(geo.get("reprojection_max_px"), 2)}' if geo.get("reprojection_rms_px") is not None else "not applicable (approximate placement)"],
        ["Position error", f'±{fmt(geo.get("position_error_m"), 2)} m ({esc(geo.get("position_error_formula", ""))})'],
        ["Error terms (m)", esc(geo.get("error_terms_m"))],
        ["Local frame", esc((geo.get("frame") or {}).get("crs", ""))],
        ["Note", esc(geo.get("position_error_note") or geo.get("corner_notes") or "")],
    ]))
    if rel("original"):
        s2.append('<div class="figures">' + figure(rel("original"), "Survey photo as analysed (before overlay)", "Survey photo") +
                  figure(rel("ortho"), "Photo warped into the local metre frame and masked to the crop polygon", "Rectified crop") + "</div>")
    parts.append(f"<li>{''.join(s2)}</li>")

    # 3 quality
    s3 = ['<h3>Quality gate</h3>']
    s3.append(f'<p>{badge("quality " + str(q.get("label", "")), "ok" if q.get("passed") else "bad")} '
              f'blur (variance of Laplacian) {fmt(q.get("blur_score"), 1)} against a threshold of {fmt(q.get("blur_threshold"), 1)}; '
              f'mean brightness {fmt(q.get("mean_brightness"), 1)}; glare share {fmt(q.get("glare_pct"), 4)}; size {esc(q.get("width_px"))}×{esc(q.get("height_px"))} px. '
              'Thresholds are STARTING VALUES.</p>')
    rows = []
    for chk in q.get("checks") or []:
        rows.append([esc(chk.get("name")), esc(chk.get("value")), esc(chk.get("threshold")), badge("pass" if chk.get("passed") else "fail", "ok" if chk.get("passed") else "bad"), esc(chk.get("detail", ""))])
    s3.append(table(["Check", "Measured", "Threshold (STARTING VALUE)", "Result", "Basis"], rows))
    parts.append(f"<li>{''.join(s3)}</li>")

    # 4 crop mask
    s4 = ['<h3>Crop mask</h3>']
    ortho = stage1.get("ortho") or {}
    s4.append(f'<p>Orthophoto at {esc(ortho.get("px_per_m"))} px/m, extent {esc(ortho.get("extent_m"))} m in the local frame, '
              f'{esc((ortho.get("size_px") or [""])[0])}×{esc((ortho.get("size_px") or ["", ""])[1])} px. '
              f'Valid pixel share inside the crop polygon: {fmt(ortho.get("valid_pixel_share"), 4)}.</p>')
    if rel("crop_mask"):
        s4.append('<div class="figures">' + figure(rel("crop_mask"), "Crop polygon mask (white = inside the KML boundary)", "Crop mask") + "</div>")
    parts.append(f"<li>{''.join(s4)}</li>")

    # 5 vegetation
    thr = veg.get("threshold") or {}
    s5 = ['<h3>Vegetation indices and colour classes</h3>']
    s5.append(f'<p>ExG plant threshold: <b>{fmt(veg.get("exg_threshold"), 1)}</b> on the 0–255 pixel scale '
              f'(method {esc(thr.get("method", ""))}; {esc(thr.get("reason", ""))}). '
              f'Plant pixels (ExG above threshold, shadow removed): {fmt(veg.get("plant_pct_exg"), 2)}% of crop pixels. '
              f'Shadow: {fmt(veg.get("shadow_pct"), 2)}%. Mean ExG {fmt(veg.get("mean_exg"), 2)}, mean ExG on plant pixels {fmt(veg.get("mean_exg_plant"), 2)}; '
              f'mean VARI {fmt(veg.get("mean_vari"), 4)}, on plant pixels {fmt(veg.get("mean_vari_plant"), 4)}.</p>')
    shares = charts.bar_chart(["green", "yellow / dry", "brown", "soil", "shadow"],
                              [cls.get("green_pct"), cls.get("yellow_dry_pct"), cls.get("brown_pct"), cls.get("soil_pct"), cls.get("shadow_pct")],
                              title="Colour classes inside the crop polygon", unit="% of crop pixels", color=charts.GREEN, height=230)
    s5.append(shares)
    s5.append(graph_note(
        "Colour classes",
        f"Breaks down every pixel inside the crop boundary: healthy green foliage ({fmt(cls.get('green_pct'), 1)}%), "
        f"yellow/dry stress ({fmt(cls.get('yellow_dry_pct'), 1)}%), brown/necrotic tissue ({fmt(cls.get('brown_pct'), 1)}%), "
        f"bare soil ({fmt(cls.get('soil_pct'), 1)}%), and shadow ({fmt(cls.get('shadow_pct'), 1)}%). High yellow/brown shares indicate areas to inspect closely.",
    ))
    hist = veg.get("exg_hist") or {}
    s5.append(charts.histogram_svg(hist, title="ExG distribution inside the crop polygon (red dashed line = plant threshold)"))
    s5.append(graph_note(
        "ExG histogram",
        f"Excess Green (ExG = 2G − R − B) measures how green each pixel is. Pixels to the right of the red dashed threshold ({fmt(veg.get('exg_threshold'), 1)}) "
        "are classified as living plant canopy; pixels to the left are bare soil, dry residue, or shadow.",
    ))
    s5.append('<div class="figures">' + figure(rel("classes"), "HSV classes: green, yellow/dry, brown, soil, shadow", "Colour classes") +
              figure(rel("plant_mask"), "Plant mask (ExG above threshold, shadow removed)", "Plant mask") +
              figure(rel("exg_heat"), "ExG heat map inside the crop polygon", "ExG heat map") + "</div>")
    parts.append(f"<li>{''.join(s5)}</li>")

    # 6 cells
    s6 = ['<h3>2 m analysis cells</h3>']
    s6.append(f'<p>{esc(cells.get("count"))} cells of {esc(cells.get("size_m"))} m covering the crop: median green {fmt(cells.get("median_green_pct"), 2)}%, '
              f'MAD {fmt(cells.get("mad_green_pct"), 2)}%, poor-cell cut {fmt(cells.get("green_cut_pct"), 2)}% '
              f'(median − {esc(cells.get("mad_k"))} × MAD) and absolute floor {fmt(cells.get("green_floor_pct"), 1)}%. '
              f'Cells with no data: {esc(cells.get("no_data_cells", 0))}. Poor cells: <b>{esc(cells.get("poor_cell_count", 0))}</b> '
              f'(green below both the cut and the floor). These are STARTING VALUES.</p>')
    s6.append(_cells_hist(stage1))
    s6.append(graph_note(
        "2 m cell green-cover distribution",
        f"Each bar counts 2 m × 2 m field cells by their green canopy percentage. Cells below both the adaptive MAD cut "
        f"({fmt(cells.get('green_cut_pct'), 1)}%) and the floor ({fmt(cells.get('green_floor_pct'), 1)}%) are flagged as poor cells for priority inspection.",
    ))
    s6.append('<div class="figures">' + figure(rel("cell_grid"), "2 m cell grid; poor cells hatched red; grey = no data", "Cell grid") + "</div>")
    parts.append(f"<li>{''.join(s6)}</li>")

    # 7 zones
    s7 = ['<h3>6 × 6 zone grid (A1–F6)</h3>']
    s7.append(f'<p>{esc(zones.get("data_zone_count"))} zones with data. Worst zone (lowest green cover): <b>{esc(zones.get("worst_zone"))}</b>. '
              f'Rule: {esc(zones.get("label_rule", ""))}.</p>')
    s7.append('<div class="figures">' + figure(rel("zone_heatmap"), "Zone heat map; green = green cover, exclamation mark = zone with poor cells", "Zone heat map") + "</div>")
    zrows = []
    for z in zones.get("list") or []:
        if z.get("no_data"):
            continue
        zrows.append([f'<b>{esc(z["zone_id"])}</b>', fmt(z.get("green_pct"), 1), fmt(z.get("yellow_pct"), 1), fmt(z.get("brown_pct"), 1),
                      fmt(z.get("soil_pct"), 1), fmt(z.get("exg_mean"), 1), fmt(z.get("vari_mean"), 4), esc(z.get("poor_cell_count", 0)), esc(z.get("cell_count", 0))])
    s7.append(table(["Zone", "Green %", "Yellow %", "Brown %", "Soil %", "ExG mean", "VARI mean", "Poor cells", "Cells"], zrows, num_cols=(1, 2, 3, 4, 5, 6, 7, 8)))
    parts.append(f"<li>{''.join(s7)}</li>")

    # 8 areas
    s8 = ['<h3>Ranked weak areas</h3>']
    s8.append(f'<p>{esc(merge.get("method_note", ""))}. Components smaller than {esc((stage1.get("area_merge") or {}).get("min_area_m2", "the minimum"))} m² are dropped; '
              f'dropped small pieces: {esc(merge.get("dropped_small_components", 0))}. Rule: {esc(merge.get("priority_rule", ""))}. '
              f'Total: <b>{esc(summary.get("poor_area_count", 0))} areas, {fmt(summary.get("poor_area_total_m2"), 2)} m² ({fmt(summary.get("poor_area_share_pct"), 2)}% of the crop area)</b>. '
              'Areas are possible weak areas, not confirmed disease patches.</p>')
    arows = []
    for a in areas:
        crop_img = rel(a.get("crop_image") or "")
        arows.append([
            f'<b>{esc(a["area_id"])}</b> (rank {esc(a.get("rank"))})'
            + (f'<div style="margin-top:4px"><img src="{esc(crop_img)}" alt="Photo crop around area {esc(a["area_id"])}" style="max-width:120px;border-radius:6px;border:1px solid var(--line)"></div>' if crop_img else ""),
            esc(a.get("zone_id")), f'{fmt(a.get("area_m2"), 2)} m²', esc(a.get("cell_count")),
            f'{fmt(a.get("x_m"), 2)}, {fmt(a.get("y_m"), 2)}', esc(a.get("confidence")) + f'<div class="tiny">{esc(a.get("confidence_rule", ""))}</div>',
            f'{fmt(a.get("mean_green_pct"), 1)}%', f'{fmt(a.get("mean_dry_pct"), 1)}%', f'{fmt(a.get("mean_brown_pct"), 1)}%',
            fmt(a.get("severity"), 3), fmt(a.get("priority_score"), 3), f'±{fmt(a.get("position_error_m"), 2)} m',
        ])
    s8.append(table(["Area", "Zone", "Area m²", "Cells", "x, y (m)", "Confidence", "Green", "Dry", "Brown", "Severity", "Priority", "Position error"], arows, num_cols=(2, 3, 4, 6, 7, 8, 9, 10, 11)))
    if not areas:
        s8.append('<p>No area passed the poor-cell rule in this run. That does not prove the crop is healthy.</p>')
    parts.append(f"<li>{''.join(s8)}</li>")

    # 9 overlays
    s9 = ['<h3>Before / after overlay</h3>']
    if rel("before") and rel("after"):
        s9.append('<div class="ba-slider" data-range="ba-range-1" role="img" aria-label="Before and after overlay: drag to compare">'
                  f'<img src="{esc(rel("before"))}" alt="Survey photo before overlay">'
                  f'<div class="after"><img src="{esc(rel("after"))}" alt="Survey photo with zone grid and weak areas highlighted"></div>'
                  '<span class="tag before">before</span><span class="tag after">after</span></div>'
                  '<div class="ba-controls"><label for="ba-range-1">Drag to compare</label>'
                  '<input id="ba-range-1" type="range" min="0" max="100" value="50" aria-label="Before and after split position"></div>')
    s9.append('<p class="small">The after image dims the area outside the crop polygon, draws the 6×6 zone grid and outlines the ranked weak areas (P1 …). '
              'Without a range slider (for example in print) the after image is drawn as the base overlay.</p>')
    s9.append('<div class="figures">' + figure(rel("after"), "After overlay (weak areas outlined and numbered)", "After overlay") + "</div>")
    parts.append(f"<li>{''.join(s9)}</li>")
    parts.append("</ol>")

    lim = stage1.get("limitations") or []
    if lim:
        parts.append('<div class="flag warn"><b>Stage 1 limits.</b><ul class="clean">' + "".join(f"<li>{esc(x)}</li>" for x in lim) + "</ul></div>")
    return section("03", "stage1", "Stage 1 walkthrough", "".join(parts), badge("OFFLINE", "ok"))


# ---------------------------------------------------------------------------
# crop map
# ---------------------------------------------------------------------------
def crop_map_html(stage1: Dict[str, Any], stage2: Dict[str, Any]) -> str:
    body: List[str] = []
    body.append('<p class="lead">Top-down crop map in the local metre frame: 6×6 zones coloured by green cover, poor 2 m cells hatched red, '
                'ranked weak areas outlined and numbered (the number is the area rank), the dashed blue circle shows the position error around the centroid, '
                'and blue diamonds are placed close-ups.</p>')
    body.append(charts.crop_map_svg(stage1, stage2))
    body.append('<div class="legend"><span><i class="hatch"></i>poor 2 m cell</span><span><i class="zone"></i>zone fill: pale = low green cover, dark green = high</span>'
                '<span>red circle with number = weak area rank</span><span>blue diamond = placed close-up</span><span>dashed blue circle = position error ±</span></div>')
    body.append('<p class="small">The frame is a local azimuthal-equidistant frame centred on polygon vertex A; the polygon edge A→B is the x axis. '
                'It is not rotated to north, so the map carries no north arrow. Positions from a corner-matched homography are more trustworthy than positions '
                'from the approximate rectangle placement, which assumes the photo frames the crop bounding rectangle.</p>')
    geo = stage1.get("georef") or {}
    body.append(table(["Map setting", "Value"], [
        ["Georeference mode", esc(geo.get("mode", ""))],
        ["Position error", f'±{fmt(geo.get("position_error_m"), 2)} m'],
        ["Origin (lon, lat)", esc(", ".join(str(v) for v in ((geo.get("frame") or {}).get("origin_lonlat") or [])))],
        ["Scale", f'{esc((stage1.get("ortho") or {}).get("px_per_m"))} px per metre in the orthophoto; the map carries a 5 m scale bar'],
        ["Crop area (KML geodesic)", f'{fmt((stage1.get("summary") or {}).get("crop_area_m2"), 2)} m² = {fmt((stage1.get("summary") or {}).get("crop_area_acres"), 4)} acres'],
    ]))
    placed = [c for c in (stage2.get("closeups") or []) if (c.get("location") or {}).get("status") == "placed"]
    if not placed:
        body.append('<div class="flag info">Close-up locations: <b>location not set</b> for every close-up. No reliable match was found in the whole-crop photo and no manual placement was given in <code>placements.json</code>.</div>')
    return section("04", "cropmap", "Crop map", "".join(body), badge("local frame, metres · not rotated to north", "info"))


# ---------------------------------------------------------------------------
# Stage 2 evidence cards
# ---------------------------------------------------------------------------
def _closeup_card(c: Dict[str, Any], stage1: Dict[str, Any]) -> str:
    ev = c.get("evidence") or {}
    q = c.get("quality") or {}
    loc = c.get("location") or {}
    imgs = c.get("images") or {}
    soil_c = c.get("soil_condition") or {}
    soil_state = str(soil_c.get("state") or soil_c.get("dominant_state") or "not measured")
    soil_kind = {
        "likely dry": "warn",
        "likely wet": "info",
        "likely wet / shaded": "info",
        "ok / moderate": "ok",
        "moderate": "ok",
    }.get(soil_state, "")
    soil_vis = soil_c.get("soil_visible_pct")
    soil_cal = soil_c.get("calibration_label") or "uncalibrated estimate"
    soil_summary = soil_c.get("summary") or (
        f"Bare soil visible: {float(soil_vis):.1f}% of frame ({soil_cal})."
        if soil_vis is not None
        else "Bare-soil surface cue not available."
    )
    sure = str(ev.get("sure", "weak"))
    sure_kind = {"weak": "", "some": "warn", "clear difference": "bad", "strong": "bad"}.get(sure, "")
    rows: List[str] = []
    rows.append(f'<div class="closeup-head"><b>{esc(c.get("closeup_id"))}</b> · <code>{esc(c.get("image"))}</code> '
                f'{badge("origin: " + str(c.get("origin", "captured")), "ok")} '
                f'{badge("quality " + str(q.get("label", "unknown")), "ok" if q.get("passed") else "bad")} '
                f'{badge("sure: " + sure, sure_kind)} {badge("how much: " + str(ev.get("how_much", "none")), "info")} '
                f'{badge("soil: " + soil_state, soil_kind)}</div>')
    rows.append('<div class="closeup-body"><div>')
    figs = []
    for key, cap in (("original", "Close-up as captured"), ("annotated", "Brown / dark spot candidates outlined"), ("classes", "HSV classes"), ("plant_mask", "Plant mask (ExG threshold)")):
        if imgs.get(key):
            figs.append(figure(imgs[key], cap, cap))
    rows.append("".join(figs) + "</div><div>")
    evd = ['<div class="evidence"><h4>Evidence card (possible pattern)</h4><dl>',
           f'<dt>What we saw</dt><dd>{esc(ev.get("what_we_saw", ""))}</dd>',
           f'<dt>Sureness</dt><dd><b>{esc(sure)}</b> — {esc(ev.get("sure_rule", ""))}</dd>',
           f'<dt>How much</dt><dd><b>{esc(ev.get("how_much", "none"))}</b>; visible affected area {fmt(ev.get("affected_share_pct"), 3)}% of plant pixels '
           f'(brown or dark spot areas inside the plant mask; this is visible affected area, not yield loss)</dd>',
           f'<dt>Soil surface</dt><dd><b>{esc(soil_state)}</b> — {esc(soil_summary)} <span class="tiny">{esc(soil_c.get("note") or soil_c.get("reason") or "")}</span></dd>',
           f'<dt>Next</dt><dd><b>{esc(ev.get("needs", "needs an operator or expert check"))}</b>. {esc(DISCLAIMER)}</dd>',
           '</dl>']
    causes = ev.get("possible_causes") or []
    if causes:
        evd.append('<h4>Possible causes to check</h4><ul class="clean">')
        for cause in causes:
            evd.append(f'<li><b>{esc(cause.get("label"))}</b> — {esc(cause.get("evidence"))} <span class="tiny">Would confirm: {esc(cause.get("what_would_confirm"))}</span></li>')
        evd.append("</ul>")
    evd.append('<p class="rule">Rules in use: ' + esc(c.get("spot_rule") and "brown or dark region inside the plant mask, opened/closed with small kernels, area limits and a shadow cut as set in config.yaml (STARTING VALUES)") + '. '
               + esc(ev.get("sure_rule", "")) + "</p></div>")
    rows.append("".join(evd))
    rows.append(table(["Measurement", "Value"], [
        ["Plant pixels in frame", f'{fmt(c.get("plant_pct_of_frame"), 2)}%'],
        ["Spot candidates", esc(c.get("spot_count", 0))],
        ["Spot areas (px)", esc(", ".join(str(s.get("area_px")) for s in (c.get("spots") or [])[:20])) or "none"],
        ["Visible affected share", f'{fmt(c.get("affected_share_pct"), 3)}% of plant pixels'],
        ["Classes of plant pixels", f'green {fmt((c.get("classes_pct_of_plant") or {}).get("green_pct"), 1)}%, yellow/dry {fmt((c.get("classes_pct_of_plant") or {}).get("yellow_dry_pct"), 1)}%, brown {fmt((c.get("classes_pct_of_plant") or {}).get("brown_pct"), 1)}%'],
        ["Soil surface condition", f'{esc(soil_state)} (exposed {fmt(soil_c.get("soil_share_pct"), 1)}%, LAB L {fmt(soil_c.get("median_lab_l"), 1) if soil_c.get("median_lab_l") is not None else "N/A"}, cracks {fmt(soil_c.get("crack_pct"), 2)}%)'],
        ["Quality (blur / brightness / glare)", f'{fmt(q.get("blur_score"), 1)} / {fmt(q.get("mean_brightness"), 1)} / {fmt(q.get("glare_pct"), 4)}'],
        ["Size (px)", f'{esc(q.get("width_px"))}×{esc(q.get("height_px"))}'],
    ]))
    # location
    if loc.get("status") == "placed":
        proof = loc.get("proof_note") or ""
        rows.append(f'<p class="small"><b>Location:</b> placed at local x, y = {fmt(loc.get("x_m"), 2)}, {fmt(loc.get("y_m"), 2)} m '
                    f'(lon, lat {esc(loc.get("lonlat"))}); source: {esc(loc.get("source"))}. {esc(proof)}</p>')
        auto = loc.get("auto_match") or {}
        rows.append(f'<p class="tiny">Auto-match: method {esc(auto.get("method", ""))}, good matches {esc(auto.get("good_matches", 0))}, inliers {esc(auto.get("inliers", 0))}, '
                    f'accepted {esc(auto.get("accepted"))} ({esc(auto.get("reason", ""))}). Match rule: {esc(loc.get("rule", ""))} (STARTING VALUES).</p>')
    else:
        auto = loc.get("auto_match") or {}
        rows.append(f'<div class="flag warn"><b>Location not set.</b> No reliable feature match was accepted (good matches {esc(auto.get("good_matches", 0))}, '
                    f'inliers {esc(auto.get("inliers", 0))}; {esc(auto.get("reason", ""))}) and no manual placement was given. '
                    f'{esc(loc.get("rule", ""))} (STARTING VALUES).</div>')
    model = c.get("model")
    if model:
        dis_badge = ' <span class="badge warn">needs a person to check</span>' if ev.get("hint_disagreement") else ""
        rows.append(f'<p class="small"><b>Leaf model hint:</b> {esc(model.get("model", "leaf_classifier"))} — probabilities {esc(model.get("mean_probabilities"))}; '
                    f'positive tile share {fmt(model.get("positive_share"), 3)}. <b>model hint, public leaf data, not validated on this survey</b> (no accuracy claimed).{dis_badge}</p>')
    else:
        note = "leaf_classifier is disabled: weights and a metrics file with trained=true are required (see Models section)."
        if c.get("model_error"):
            note += " Model error: " + str(c.get("model_error"))
        rows.append(f'<p class="small"><b>Leaf model:</b> not used. {esc(note)} The card above uses rule-based colour and spot evidence only.</p>')
    from .report_sections import verification_controls_html
    rows.append(verification_controls_html("closeup", str(c.get("closeup_id") or ""), str(loc.get("zone_id") or ""), c.get("_verification")))
    rows.append("</div></div>")
    return f'<div class="closeup" id="card-{esc(c.get("closeup_id"))}">' + "".join(rows) + "</div>"


def stage2_html(stage2: Dict[str, Any], stage1: Dict[str, Any]) -> str:
    closeups = stage2.get("closeups") or []
    parts: List[str] = []
    parts.append('<p class="lead">Stage 2 reads each close-up photo. For every close-up it builds an evidence card: what was seen, how sure the rule can be, '
                 'how much visible area is affected, possible causes to check, and where the photo sits on the crop. Close-ups are single frames; '
                 'three close-ups cannot measure accuracy.</p>')
    if not closeups:
        parts.append('<div class="flag warn">No close-up photos were analysed in this run.</div>')
    for c in closeups:
        if c.get("error"):
            parts.append(f'<div class="flag bad">{esc(c.get("closeup_id"))}: {esc(c.get("error"))}</div>')
            continue
        parts.append(_closeup_card(c, stage1))
    lim = stage2.get("limitations") or []
    if lim:
        parts.append('<div class="flag warn"><b>Stage 2 limits.</b><ul class="clean">' + "".join(f"<li>{esc(x)}</li>" for x in lim) + "</ul></div>")
    parts.append('<p class="small">All close-up cards: <b>' + esc(DISCLAIMER) + "</b> " + esc(NO_ACCURACY) + "</p>")
    return section("05", "stage2", "Stage 2 close-up evidence cards", "".join(parts), badge("OFFLINE", "ok"))


def ai_leaf_disease_html(
    stage2: Dict[str, Any],
    run: Dict[str, Any],
    eval_data: Optional[Dict[str, Any]] = None,
    uav_eval: Optional[Dict[str, Any]] = None,
    uav_charts: Optional[Dict[str, str]] = None,
    survey_closeup: Optional[Dict[str, Any]] = None,
) -> str:
    """Render the AI Leaf Disease Classification section in the HTML report."""
    closeups = stage2.get("closeups") or []
    ai_records: List[Dict[str, Any]] = []
    for c in closeups:
        m = c.get("ai_classification") or c.get("model")
        if isinstance(m, dict) and m:
            ai_records.append({"closeup": c, "model": m})

    parts: List[str] = []
    parts.append(
        '<p class="lead">Close-up potato leaf classification using '
        '<b>ConvNeXt-Small Potato Disease Classifier</b> (<code>ixrbhii/potato-disease-convnext</code>). '
        'This is an image-level classifier for potato leaves only (Early Blight, Healthy, Late Blight) '
        'and never replaces operator verification.</p>'
    )

    if not ai_records:
        parts.append(
            '<div class="flag warn"><b>Model inference not performed.</b> '
            'No close-up AI leaf disease classification was recorded in this run. '
            'Use <code>POST /api/disease/predict</code> on targeted close-up potato leaf photos.</div>'
        )
        parts.append(
            table(
                ["Field", "Value"],
                [
                    ["Model name", "ConvNeXt-Small Potato Disease Classifier"],
                    ["Model ID", "<code>ixrbhii/potato-disease-convnext</code>"],
                    ["Inference status", badge("not_performed", "warn")],
                    ["Image analysed", "None"],
                    ["Predicted class", "N/A"],
                    ["Model score", "N/A"],
                    ["Class scores", "N/A"],
                    ["Image quality", "N/A"],
                    ["AOI association", "N/A"],
                    ["Verification status", badge("pending", "warn")],
                ],
            )
        )
    else:
        for rec in ai_records:
            c = rec["closeup"]
            m = rec["model"]
            q = c.get("quality") or {}
            loc = c.get("location") or {}
            inf_status = str(m.get("inference_status") or m.get("status") or "possible_disease")
            if inf_status == "model_unavailable":
                parts.append('<div class="flag warn"><b>AI classification unavailable.</b></div>')
            elif inf_status == "uncertain":
                parts.append('<div class="flag warn"><b>Insufficient evidence for reliable classification.</b> Capture a clearer potato leaf image.</div>')

            scores = m.get("class_scores") or []
            if not scores and isinstance(m.get("mean_probabilities"), dict):
                scores = [
                    {"label": k, "score": v}
                    for k, v in sorted(m["mean_probabilities"].items(), key=lambda kv: kv[1], reverse=True)
                ]
            scores_txt = ", ".join(
                f"{esc(s.get('label'))}: {float(s.get('score', 0)) * 100:.1f}%"
                for s in scores
            ) or "N/A"
            aoi_txt = loc.get("zone_id") or loc.get("area_id") or m.get("aoi_id") or "unassigned"
            ver_status = m.get("verification_status") or "pending"
            parts.append(
                table(
                    ["Field", "Value"],
                    [
                        ["Model name", "ConvNeXt-Small Potato Disease Classifier"],
                        ["Model ID", f'<code>{esc(m.get("model_id", "ixrbhii/potato-disease-convnext"))}</code>'],
                        ["Inference status", badge(esc(inf_status), "warn" if inf_status in ("uncertain", "model_unavailable") else "info")],
                        ["Image analysed", f'<code>{esc(c.get("image") or c.get("closeup_id"))}</code>'],
                        ["Predicted class", f'<b>{esc(m.get("predicted_class") or "N/A")}</b>'],
                        ["Model score", fmt(m.get("model_score"), 4) if m.get("model_score") is not None else "N/A"],
                        ["Class scores", scores_txt],
                        ["Image quality", badge(esc(q.get("label", "unknown")), "ok" if q.get("passed") else "bad")],
                        ["AOI association", esc(aoi_txt)],
                        ["Verification status", badge(esc(ver_status), "ok" if ver_status == "verified" else "warn")],
                    ],
                )
            )

    if isinstance(survey_closeup, dict) and survey_closeup:
        items = survey_closeup.get("items") or ([survey_closeup] if survey_closeup.get("image_id") else [])
        if items:
            parts.append("<h3>Survey Close-Up Verification (Survey Images 1, 2 &amp; 3)</h3>")
            parts.append(
                '<div class="flag info"><b>Real ConvNeXt-Small inference on survey field photos:</b> '
                'Scores reflect model predictions, not a confirmed diagnosis or severity. '
                'All three Survey Images (<code>1.png</code>, <code>2.png</code>, <code>3.png</code>) are multi-plant low-altitude row-crop views rather than single-leaf close-ups; '
                'capture a closer single-leaf photograph for verification. Provisional screening threshold: '
                f'{fmt(survey_closeup.get("confidence_threshold", 0.45), 2)} (not a diagnostic cutoff).</div>'
            )
            rows_sc = []
            for item in items:
                sc_scores = item.get("class_scores") or []
                sc_scores_txt = ", ".join(
                    f"{esc(s.get('label'))}: {float(s.get('score', 0)) * 100:.1f}%"
                    for s in sc_scores
                ) or "N/A"
                op = item.get("operator_review") or {}
                op_status = str(op.get("status") or "pending")
                rev_lbl = str(op.get("display_label") or "Operator review pending")
                rev_cls = "ok" if op_status == "healthy_on_inspection" else ("bad" if op_status == "suspected_disease" else "warn")
                sd = item.get("soil_data") or {}
                if sd.get("available"):
                    shc = sd.get("soil_health_card") or {}
                    soil_txt = (
                        f"Zone {esc(sd.get('zone_id'))}: {fmt(sd.get('measured_moisture_vwc_pct'), 1)}% VWC; "
                        f"SHC N {esc(shc.get('nitrogen_kg_ha'))}/P {esc(shc.get('phosphorus_kg_ha'))}/pH {esc(shc.get('ph'))}"
                    )
                else:
                    soil_txt = f"Unavailable ({esc(sd.get('visual_observation') or 'no linked soil reading')})"
                pc = item.get("priority_calculation") or {}
                prio_txt = (
                    f"{fmt(pc.get('base_priority'), 4)} + {fmt(pc.get('operator_adjustment'), 2)} op + "
                    f"{fmt(pc.get('soil_adjustment'), 2)} soil = <b>{fmt(pc.get('final_priority'), 4)}</b> "
                    f"({esc(pc.get('final_band'))})"
                    if pc
                    else "N/A"
                )
                rows_sc.append([
                    f'<code>{esc(item.get("image_id"))}</code>',
                    f'<b>{esc(item.get("assessment_label") or item.get("predicted_class") or "N/A")}</b><br><span class="tiny">{sc_scores_txt}</span>',
                    badge(esc(rev_lbl), rev_cls),
                    soil_txt,
                    prio_txt,
                    "No expert diagnosis yet; closer leaf photo requested",
                ])
            parts.append(
                table(
                    ["Image", "Model Screening (Unmodified)", "Operator Observation", "Soil Evidence", "Inspection Priority", "Expert Confirmation"],
                    rows_sc,
                )
            )

    if isinstance(eval_data, dict) and eval_data:
        bench = eval_data.get("author_reported_benchmark") or {}
        parts.append("<h3>Model Evaluation: Author Benchmark vs. AgriVyaan Measured Results</h3>")
        parts.append(
            '<div class="flag info"><b>Author-reported benchmark (NOT AgriVyaan field accuracy):</b> '
            f'{esc(bench.get("source", "ixrbhii/potato-disease-convnext"))} — '
            f'Accuracy {fmt(float(bench.get("accuracy", 0.96)) * 100, 1)}%, '
            f'Macro F1 {fmt(bench.get("macro_f1", 0.971), 3)} on {esc(bench.get("held_out_test_images", 247))} held-out leaf images.</div>'
        )
        cu_eval = eval_data.get("closeup_survey_evaluation") or {}
        cu_rows = []
        for item in cu_eval.get("results") or []:
            pred = item.get("prediction") or {}
            q_item = item.get("quality") or {}
            scores_s = ", ".join(
                f"{esc(s.get('label'))}: {float(s.get('score', 0)) * 100:.1f}%"
                for s in (pred.get("class_scores") or [])
            ) or "N/A"
            cu_rows.append([
                f'<code>{esc(item.get("image"))}</code>',
                badge(esc(q_item.get("status", "unknown")), "ok" if q_item.get("passed") else "warn"),
                f'<b>{esc(pred.get("predicted_class") or "N/A")}</b>',
                fmt(pred.get("model_score"), 4) if pred.get("model_score") is not None else "N/A",
                scores_s,
                f'{fmt(pred.get("inference_time_ms"), 1)} ms' if pred.get("inference_time_ms") is not None else "N/A",
            ])
        if cu_rows:
            parts.append(f'<h4>Close-up Survey Image Test ({esc(cu_eval.get("source", ""))})</h4>')
            parts.append(table(["Image", "Quality", "Predicted Class", "Score", "Class Scores", "Latency"], cu_rows))

        uav = eval_data.get("uav_field_patch_evaluation") or {}
        uav_m = uav.get("metrics") or {}
        if uav_m:
            parts.append(f'<h4>Labelled UAV Field-Patch Evaluation ({esc(uav.get("source", ""))})</h4>')
            parts.append(f'<p class="small">{esc(uav.get("note", ""))} Mean inference latency: <b>{fmt(uav.get("mean_inference_time_ms"), 2)} ms</b>.</p>')
            parts.append(
                table(
                    ["Metric", "Value"],
                    [
                        ["Total images evaluated", esc(uav_m.get("total_images"))],
                        ["Correct predictions", esc(uav_m.get("correct"))],
                        ["Measured accuracy", f'{fmt(float(uav_m.get("accuracy", 0)) * 100, 2)}%'],
                    ],
                )
            )
            pc = uav_m.get("per_class") or {}
            pc_rows = []
            for cls, vals in pc.items():
                p_val = float(vals.get("precision", 0))
                r_val = float(vals.get("recall", 0))
                f1_val = (2 * p_val * r_val / (p_val + r_val)) if (p_val + r_val) > 0 else 0.0
                pc_rows.append([
                    esc(cls),
                    esc(vals.get("support")),
                    esc(vals.get("tp")),
                    esc(vals.get("fp")),
                    esc(vals.get("fn")),
                    f"{p_val * 100:.2f}%",
                    f"{r_val * 100:.2f}%",
                    f"{f1_val * 100:.2f}%",
                ])
            if pc_rows:
                parts.append(table(["Class", "Support", "TP", "FP", "FN", "Precision", "Recall", "F1 Score"], pc_rows))
            cm = uav_m.get("confusion_matrix") or {}
            if cm:
                labels_cm = list(cm.keys())
                cm_rows = [
                    [f'<b>True: {esc(t)}</b>'] + [esc(cm[t].get(p, 0)) for p in labels_cm]
                    for t in labels_cm
                ]
                parts.append("<h4>Confusion Matrix</h4>")
                parts.append(table(["Actual \\ Predicted"] + [f"Pred: {l}" for l in labels_cm], cm_rows))

    if isinstance(uav_eval, dict) and uav_eval.get("metrics"):
        sp = uav_eval.get("split_strategy") or {}
        um = uav_eval["metrics"]
        am = um.get("aerial_alternaria_classifier") or {}
        mb = um.get("majority_baseline") or {}
        vm = um.get("vegetation_anomaly") or {}
        cm_u = um.get("combined_pipeline") or {}
        aoi_nb = (uav_eval.get("aoi_evaluation") or {}).get("no_buffer") or {}
        parts.append("<h3>Independent UAV Potato Alternaria 2022 Evaluation (Zero Data Leakage)</h3>")
        parts.append(
            f'<div class="flag info"><b>Date-grouped split:</b> Train {esc(sp.get("train_dates"))} (n={esc(sp.get("train_count"))}) · '
            f'Val {esc(sp.get("val_dates"))} (n={esc(sp.get("val_count"))}) · '
            f'Untouched Test {esc(sp.get("test_dates"))} (n={esc(sp.get("test_count"))}). '
            f'Model: <code>{esc(uav_eval.get("model_version"))}</code> (frozen val threshold {esc(am.get("frozen_val_threshold"))}).</div>'
        )
        parts.append(
            table(
                ["Pipeline", "Accuracy", "Precision", "Recall", "F1 Score", "Balanced Acc", "ROC-AUC"],
                [
                    ["Majority Baseline (All 0)", f"{float(mb.get('accuracy') or 0)*100:.2f}%", "N/A", "0.00%", "0.00%", "50.00%", "—"],
                    ["Vegetation Anomaly (ExG/VARI/HSV)", f"{float(vm.get('accuracy') or 0)*100:.2f}%", f"{float(vm.get('precision') or 0)*100:.2f}%", f"{float(vm.get('recall') or 0)*100:.2f}%", f"{float(vm.get('f1_score') or 0)*100:.2f}%", f"{float(vm.get('balanced_accuracy') or 0)*100:.2f}%", "—"],
                    ["<b>Fine-Tuned Aerial Classifier</b>", f"<b>{float(am.get('accuracy') or 0)*100:.2f}%</b>", f"<b>{float(am.get('precision') or 0)*100:.2f}%</b>", f"<b>{float(am.get('recall') or 0)*100:.2f}%</b>", f"<b>{float(am.get('f1_score') or 0)*100:.2f}%</b>", f"<b>{float(am.get('balanced_accuracy') or 0)*100:.2f}%</b>", esc(am.get("roc_auc"))],
                    ["Combined (Veg + Aerial)", f"{float(cm_u.get('accuracy') or 0)*100:.2f}%", f"{float(cm_u.get('precision') or 0)*100:.2f}%", f"{float(cm_u.get('recall') or 0)*100:.2f}%", f"{float(cm_u.get('f1_score') or 0)*100:.2f}%", f"{float(cm_u.get('balanced_accuracy') or 0)*100:.2f}%", "—"],
                ],
            )
        )
        if aoi_nb:
            parts.append(
                f'<p class="small"><b>AOI Patch Evaluation:</b> {esc(aoi_nb.get("patches_flagged_pct"))}% patches flagged · '
                f'{esc(aoi_nb.get("disease_positive_captured"))}/{esc(am.get("support_pos"))} ({esc(aoi_nb.get("disease_positive_captured_pct"))}%) '
                f'disease-positive patches captured · {esc(aoi_nb.get("patch_inspection_reduction_pct"))}% patch inspection reduction.</p>'
            )
        if isinstance(uav_charts, dict) and uav_charts:
            figs_uav = []
            for key, cap in [
                ("confusion_matrix", "UAV Test Confusion Matrix"),
                ("metrics_comparison", "Model & Pipeline Comparison"),
                ("roc_pr_curves", "ROC & Precision-Recall Curves"),
                ("aoi_coverage", "AOI Coverage vs Recall"),
            ]:
                if uav_charts.get(key):
                    figs_uav.append(figure(uav_charts[key], cap, cap))
            if figs_uav:
                parts.append('<div class="figures figures-eval">' + "".join(figs_uav) + "</div>")
                parts.append(graph_note(
                    "UAV & ML Evaluation Charts",
                    "Confusion Matrix shows true vs predicted healthy/diseased patches; Metrics Comparison contrasts vegetation-only, aerial CNN, and combined pipelines; "
                    "ROC & Precision-Recall curves show detection sensitivity across thresholds; AOI Coverage shows how flagging only top weak areas captures most disease patches while cutting manual inspection.",
                ))

    parts.append(
        '<div class="flag info"><b>Limitations:</b> '
        'Supports potato leaf close-ups only. Does not detect bounding boxes or disease severity. '
        'Author reported test accuracy (96.0% on 247 held-out images; macro F1 0.971; CC BY 4.0, IXR / agritechixr) '
        'is not AgriVyaan field accuracy. Operator verification is required.</div>'
    )
    return section("05c", "ai-leaf-disease", "AI Leaf Disease Classification", "".join(parts))
