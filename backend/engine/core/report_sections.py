"""Report section builders for Inspection Plan and Soil Surface & Water."""
from __future__ import annotations

from html import escape
from typing import Any, Dict, List


def _esc(val: Any) -> str:
    return escape("" if val is None else str(val), quote=True)


def _plain4(en: Dict[str, str], hi: Dict[str, str]) -> str:
    labels = [
        ("did", "What we did", "हमने क्या किया"),
        ("found", "What we found", "हमें क्या मिला"),
        ("means", "What it means", "इसका क्या मतलब है"),
        ("todo", "What to do", "क्या करें"),
    ]
    cols = []
    for k, en_lbl, hi_lbl in labels:
        cols.append(
            f'<div>'
            f'<h4><span class="lang-en">{en_lbl}</span><span class="lang-hi">{hi_lbl}</span></h4>'
            f'<p class="lang-en">{_esc(en.get(k, ""))}</p>'
            f'<p class="lang-hi">{_esc(hi.get(k, ""))}</p>'
            f'</div>'
        )
    return '<div class="plain-4">' + "".join(cols) + "</div>"


def _dl_histogram_svg(hist: Dict[str, Any]) -> str:
    counts = hist.get("counts") or []
    edges = hist.get("edges") or []
    if not counts or len(edges) < 2:
        return '<p class="muted">No bare-soil lightness histogram available.</p>'
    W, H = 560, 170
    pL, pR, pT, pB = 38, 16, 18, 30
    pw, ph = W - pL - pR, H - pT - pB
    max_c = max(1, max(counts))
    lo, hi = float(edges[0]), float(edges[-1])
    span = max(1e-6, hi - lo)
    bw = pw / len(counts)
    bars = []
    for i, c in enumerate(counts):
        bh = (c / max_c) * ph
        x = pL + i * bw
        y = pT + ph - bh
        mid = (edges[i] + edges[i + 1]) / 2.0
        col = "#d97706" if mid >= float(hist.get("dry_dl", 12.0)) else ("#2563eb" if mid <= float(hist.get("wet_dl", -12.0)) else "#4b7f52")
        bars.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(1.0, bw - 1.5):.1f}" height="{bh:.1f}" fill="{col}" rx="1"/>')

    def _x_for(v: float) -> float:
        return pL + ((v - lo) / span) * pw

    wet_x = _x_for(float(hist.get("wet_dl", -12.0)))
    dry_x = _x_for(float(hist.get("dry_dl", 12.0)))
    return (
        f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Histogram of bare-soil lightness difference dL">'
        f'<line x1="{pL}" y1="{pT + ph}" x2="{W - pR}" y2="{pT + ph}" stroke="currentColor" stroke-opacity="0.4"/>'
        f'<line x1="{pL}" y1="{pT}" x2="{pL}" y2="{pT + ph}" stroke="currentColor" stroke-opacity="0.4"/>'
        + "".join(bars)
        + f'<line x1="{wet_x:.1f}" y1="{pT}" x2="{wet_x:.1f}" y2="{pT + ph}" stroke="#2563eb" stroke-width="2" stroke-dasharray="4 3"/>'
        + f'<text x="{wet_x:.1f}" y="{pT + 10}" font-size="10" fill="#2563eb" text-anchor="middle">wet ({hist.get("wet_dl")})</text>'
        + f'<line x1="{dry_x:.1f}" y1="{pT}" x2="{dry_x:.1f}" y2="{pT + ph}" stroke="#d97706" stroke-width="2" stroke-dasharray="4 3"/>'
        + f'<text x="{dry_x:.1f}" y="{pT + 10}" font-size="10" fill="#d97706" text-anchor="middle">dry ({hist.get("dry_dl")})</text>'
        + f'<text x="{pL}" y="{H - 8}" font-size="10" fill="currentColor">{lo:.0f}</text>'
        + f'<text x="{W / 2:.1f}" y="{H - 8}" font-size="10" fill="currentColor" text-anchor="middle">dL (OpenCV LAB L vs median)</text>'
        + f'<text x="{W - pR}" y="{H - 8}" font-size="10" fill="currentColor" text-anchor="end">{hi:.0f}</text>'
        + "</svg>"
    )


def verification_controls_html(
    target_type: str,
    target_id: str,
    zone_id: str = "",
    decision: Optional[Dict[str, Any]] = None,
) -> str:
    """Render Accept / Reject (reason) / Ask expert / Undo controls for a spot or close-up."""
    d = decision or {}
    st = str(d.get("operator_status") or "pending")
    reason = str(d.get("reject_reason") or "")
    note = str(d.get("note") or "")
    badge_cls = {
        "accepted_possible": "ok",
        "expert_confirmed": "ok",
        "rejected": "bad",
        "needs_expert": "warn",
    }.get(st, "")
    reasons_opts = "".join(
        f'<option value="{_esc(r)}"{" selected" if r == reason else ""}>{_esc(r)}</option>'
        for r in ("shadow", "soil", "healthy leaf", "water", "path or object", "other")
    )
    return (
        f'<div class="verify-box" data-verify-box data-target-type="{_esc(target_type)}" '
        f'data-target-id="{_esc(target_id)}" data-zone-id="{_esc(zone_id)}" data-status="{_esc(st)}">'
        f'<div class="verify-head">'
        f'<span class="badge {badge_cls}" data-verify-badge>Status: {_esc(st)}</span>'
        f'<span class="tiny muted" data-verify-sync></span>'
        f'</div>'
        f'<div class="verify-actions no-print">'
        f'<button type="button" class="btn btn-sm" data-verify-action="accepted_possible">Accept as possible</button>'
        f'<select class="verify-reason" aria-label="Reject reason" data-verify-reason>{reasons_opts}</select>'
        f'<button type="button" class="btn btn-sm" data-verify-action="rejected">Reject</button>'
        f'<button type="button" class="btn btn-sm" data-verify-action="needs_expert">Ask for expert</button>'
        f'<input type="text" class="verify-note" aria-label="Note (optional)" title="Note (optional)" value="{_esc(note)}" data-verify-note>'
        f'<button type="button" class="btn btn-sm" data-verify-action="pending">Undo</button>'
        f'</div>'
        f'</div>'
    )


def _why_flagged_html(exp: Optional[Dict[str, Any]]) -> str:
    if not exp:
        return ""
    ind_rows = "".join(
        f'<tr><td>{_esc(r.get("name"))}</td><td>{_esc(r.get("spot_value"))}</td>'
        f'<td>{_esc(r.get("crop_median"))}</td><td>{_esc(r.get("threshold"))}</td>'
        f'<td><span class="badge {"ok" if r.get("passed") else "warn"}">{"ok" if r.get("passed") else "below"}</span></td></tr>'
        for r in (exp.get("indicators") or [])
    )
    contrib_bars = "".join(
        f'<div class="fbar-row" style="opacity:{"1" if c.get("available") else "0.45"}">'
        f'<strong>{_esc(c.get("input"))}</strong>'
        f'<div class="fbar-track"><div class="fbar-seg fbar-anom" style="width:{min(100.0, max(0.0, float(c.get("contribution") or 0)*100.0)):.1f}%"></div></div>'
        f'<span>{float(c.get("contribution") or 0):+.3f}</span>'
        f'<small class="muted">w={_esc(c.get("weight"))} · {_esc(c.get("freshness"))}</small></div>'
        for c in (exp.get("contributions") or [])
    )
    cf = exp.get("counterfactual") or {}
    nbrs = ", ".join(
        f'{_esc(n.get("zone_id"))} (score {_esc(n.get("priority"))}, green {_esc(n.get("green_pct"))}%)'
        for n in (exp.get("why_not_neighbours") or [])
    ) or "none"
    conf = exp.get("confidence") or {}
    return (
        f'<details class="why-flagged"><summary><strong>Why was this flagged?</strong> (triage score {_esc(exp.get("triage_score"))})</summary>'
        f'<div class="why-body">'
        f'<table><thead><tr><th>Indicator</th><th>Spot</th><th>Crop median</th><th>Rule</th><th>Check</th></tr></thead><tbody>{ind_rows}</tbody></table>'
        f'<div class="fusion-bars" style="margin:8px 0">{contrib_bars}</div>'
        f'<p class="tiny"><strong>Rule fired:</strong> {_esc(exp.get("rule_fired"))}</p>'
        f'<p class="tiny"><strong>Counterfactual:</strong> {_esc(cf.get("text"))}</p>'
        f'<p class="tiny"><strong>Why not neighbours:</strong> {nbrs}</p>'
        f'<p class="tiny"><strong>Confidence parts:</strong> valid_fraction={_esc(conf.get("valid_fraction"))}, '
        f'blur={_esc(conf.get("blur_score"))}, pos_error=±{_esc(conf.get("position_error_m"))} m. '
        f'{_esc(conf.get("confirm_or_reject"))}</p>'
        f'</div></details>'
    )


def inspection_plan_html(
    inspection: Dict[str, Any],
    stage1: Dict[str, Any],
    verifications: Optional[Dict[str, Any]] = None,
    explain: Optional[Dict[str, Any]] = None,
) -> str:
    spots = inspection.get("spots") or []
    excluded = inspection.get("excluded") or []
    walk = inspection.get("walk_order") or {}
    steps = walk.get("steps") or []
    img_rel = inspection.get("image") or (stage1.get("images") or {}).get("inspection") or ""
    all_rel = inspection.get("annotated_all_image") or (stage1.get("images") or {}).get("annotated_all") or ""

    en = {
        "did": "We ranked weak areas and cut false alarms.",
        "found": f"We picked {len(spots)} spot(s) to check first." if spots else "No inspection spots crossed the limit.",
        "means": "Walk these spots to see what happened.",
        "todo": "Follow the walk route and check leaves.",
    }
    hi = {
        "did": "हमने कमजोर हिस्सों को क्रम में रखा।",
        "found": f"जाँच के लिए {len(spots)} मुख्य स्थान चुने गए।" if spots else "कोई मुख्य स्थान सीमा से ऊपर नहीं मिला।",
        "means": "खेत में जाकर इन स्थानों को देखें।",
        "todo": "रास्ते के अनुसार पत्तियां और मिट्टी देखें।",
    }

    map_parts = []
    if all_rel:
        map_parts.append(
            f'<figure class="figure"><img src="{_esc(all_rel)}" alt="Full crop detection map showing healthy, less growth, possible pattern, dry soil, wet soil, water or shadow, and walk route">'
            f'<figcaption>All detections on one map: healthy (green), less growth (amber), possible pattern (red), dry soil (orange hatch), wet soil (blue hatch), standing water/shadow (purple), and walk route (yellow dashed).</figcaption></figure>'
        )
    if img_rel:
        map_parts.append(
            f'<figure class="figure"><img src="{_esc(img_rel)}" alt="Numbered inspection spots and walk route">'
            f'<figcaption>Clean inspection map: only top {inspection.get("max_spots", 5)} spots and walk route ({_esc(walk.get("total_distance_m", 0))} m).</figcaption></figure>'
        )
    map_block = '<div class="grid-2">' + "".join(map_parts) + "</div>" if map_parts else ""

    walk_rows = "".join(
        f'<tr><td>#{st["spot_number"]}</td><td>{_esc(st["area_id"])}</td><td>{_esc(st["zone_id"])}</td>'
        f'<td>{st["x_m"]}, {st["y_m"]}</td><td>{st["step_m"]} m</td></tr>'
        for st in steps
    ) or '<tr><td colspan="5">No spots to walk.</td></tr>'

    ver_items = (verifications or {}).get("items") or {}
    exp_spots = (explain or {}).get("spots") or {}
    how_to_read = (explain or {}).get("how_to_read") or ""
    cards = "".join(
        f'<div class="spot-card" data-spot-card="{_esc(s["area_id"])}">'
        f'<h4>Spot #{s["spot_number"]} · {_esc(s["area_id"])} (Zone {_esc(s["zone_id"])}) '
        f'<span class="badge">{_esc(s["sure"])}</span></h4>'
        f'<p><strong>Position:</strong> x={s["x_m"]} m, y={s["y_m"]} m (±{_esc(s.get("position_error_m"))} m) · Area {s["area_m2"]} m²</p>'
        f'<p><strong>What looks different:</strong> {_esc(s["what_looks_different"])}</p>'
        f'<p><strong>What to look at:</strong> {_esc(s["what_to_look_at"])}</p>'
        f'<p><strong>Possible causes:</strong> {_esc("; ".join(s.get("possible_causes") or []))}</p>'
        f'<p><strong>Suggested action:</strong> {_esc(s["suggested_action"])}</p>'
        f'<p><strong>Water card:</strong> {_esc((s.get("water_card") or {}).get("card_label", "Not enough information"))} '
        f'<small>({_esc((s.get("water_card") or {}).get("reason", ""))})</small></p>'
        f'<p class="tiny muted">Rule: {_esc(s.get("sure_rule"))}</p>'
        + _why_flagged_html(exp_spots.get(str(s["area_id"])))
        + verification_controls_html("spot", str(s["area_id"]), str(s.get("zone_id") or ""), ver_items.get(f"spot:{s['area_id']}"))
        + f'</div>'
        for s in spots
    )

    excl_html = (
        "<p><strong>Excluded false alarms:</strong> "
        + ", ".join(f'{_esc(e["area_id"])} ({_esc("; ".join(e.get("reasons") or []))})' for e in excluded)
        + "</p>"
        if excluded else "<p><strong>Excluded false alarms:</strong> none</p>"
    )

    return (
        '<section class="card" id="inspection-plan">'
        '<h2><span class="lang-en">Where to inspect first</span><span class="lang-hi">पहले कहाँ जाँच करें</span></h2>'
        + _plain4(en, hi)
        + map_block
        + '<h3>Walk order (from corner A)</h3>'
        + '<table><thead><tr><th>Order</th><th>Area</th><th>Zone</th><th>Position (x, y m)</th><th>Walk step</th></tr></thead>'
        + f'<tbody>{walk_rows}</tbody></table>'
        + excl_html
        + (f'<div class="flag info"><strong>How to read this:</strong> {_esc(how_to_read)}</div>' if how_to_read else "")
        + f'<div class="spot-grid">{cards}</div>'
        + f'<p class="tiny muted">{_esc(inspection.get("limits_note", "One photo shows one moment. Positions are approximate."))}</p>'
        + "</section>"
    )


def surface_dryness_html(
    dryness: Dict[str, Any],
    dfusion: Dict[str, Any],
    calibration: Dict[str, Any],
    modes: Dict[str, Any],
) -> str:
    usable = bool(dryness.get("usable"))
    cal_lbl = dryness.get("calibration_label") or "uncalibrated estimate"
    vis_pct = dryness.get("soil_visible_pct", 0.0)
    dom = dryness.get("dominant_state", "soil not visible")
    wsum = dfusion.get("weather_summary") or {}
    w_age = wsum.get("age_hours")
    age_txt = f"Weather {float(w_age):.1f} h old" if w_age is not None else "Weather unknown"

    en = {
        "did": "We checked bare soil lightness and cracks.",
        "found": f"Visible soil is {vis_pct} percent. Most looks {dom}." if usable else "Leaves hide most soil here.",
        "means": "This is an uncalibrated surface estimate only." if not dryness.get("calibrated") else "Surface dryness matched your ground readings.",
        "todo": f"Water card says {dfusion.get('card_label', 'Not enough information')}. Check soil by hand.",
    }
    hi = {
        "did": "हमने खुली मिट्टी की चमक और दरारें देखीं।",
        "found": f"खुली मिट्टी {vis_pct}% है। अधिकतर भाग {dom} दिखता है।" if usable else "पत्तियों ने अधिकतर मिट्टी ढक रखी है।",
        "means": "यह केवल सतह का बिना-कैलिब्रेट अनुमान है।" if not dryness.get("calibrated") else "सतही सूखापन आपकी जमीनी रीडिंग से मिलाया गया।",
        "todo": f"पानी कार्ड: {dfusion.get('card_label', 'Not enough information')}। हाथ से मिट्टी जाँचें।",
    }

    chips = (
        f'<div class="chips" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px">'
        f'<span class="badge warn">{_esc(cal_lbl)}</span>'
        f'<span class="badge">Soil visible: {_esc(vis_pct)}%</span>'
        f'<span class="badge">{_esc(age_txt)}</span>'
        f'<span class="badge">{_esc(dfusion.get("rules_label", "rules not yet reviewed"))}</span>'
        f'</div>'
    )

    imgs = dryness.get("images") or {}
    fig_parts = []
    for key, cap in (("overlay", "Surface dryness overlay (hatch patterns + colour)"), ("lightness", "Bare-soil lightness (dL)"), ("cracks", "Detected crack hint mask")):
        if imgs.get(key):
            fig_parts.append(f'<figure class="figure"><img src="{_esc(imgs[key])}" alt="{_esc(cap)}"><figcaption>{_esc(cap)}</figcaption></figure>')
    gallery = '<div class="grid-3">' + "".join(fig_parts) + "</div>" if fig_parts else ""

    hist_svg = _dl_histogram_svg(dryness.get("histogram") or {})
    zones_grid = "".join(
        f'<div class="zone-cell"><strong>{_esc(z["zone_id"])}</strong><br>{_esc(z["dominant_state"])}<br><small>{_esc(z["confidence"])}</small></div>'
        for z in (dryness.get("zones") or [])[:36]
    )

    # Decision matrix table
    matrix_rows = [
        ("dry_little_rain_high_et0", "likely dry", "little rain, high ET0", "Water soon"),
        ("dry_recent_rain", "likely dry", "good rain in last 1-2 days", "Surface dry, check deeper first"),
        ("dry_forecast_rain", "likely dry", "rain forecast in 1-2 days", "Wait and look again"),
        ("ok_dry_spell_sensitive", "ok", "dry spell + sensitive stage", "Check by hand"),
        ("wet_heavy_rain", "likely wet", "heavy recent rain", "Wait, check drainage"),
        ("water_or_shadow_any", "possible standing water or shadow", "any", "Go and look"),
        ("hidden_dry_spell", "soil not visible", "dry spell", "Weather-only estimate, low confidence"),
        ("hidden_recent_rain", "soil not visible", "recent rain", "Wait"),
    ]
    matched_id = dfusion.get("matched_rule_id")
    m_html = "".join(
        f'<tr class="{"matrix-row-match" if rid == matched_id else ""}">'
        f'<td>{_esc(img_s)}</td><td>{_esc(w_s)}</td><td>{_esc(out_s)}</td></tr>'
        for rid, img_s, w_s, out_s in matrix_rows
    )

    # Offline vs online water comparison
    off_w = ((modes.get("offline") or {}).get("dryness_fusion") or {}).get("card_label")
    on_w = ((modes.get("online") or {}).get("dryness_fusion") or {}).get("card_label")
    if (modes.get("online") or {}).get("status") == "ok" and off_w and on_w:
        comp_txt = "Online weather changed this decision." if off_w != on_w else "Online data did not change any decision."
    else:
        comp_txt = "Offline weather only (online comparison unavailable)."

    # Ground reading sheet (printable)
    vis_cells = [c for c in (dryness.get("cells") or []) if c.get("state") != "soil not visible"][:8]
    sheet_rows = "".join(
        f'<tr><td>{_esc(c["cell_id"])}</td><td>{_esc(c.get("zone_id"))}</td><td>{c["x_m"]}, {c["y_m"]}</td>'
        f'<td>{_esc(c["state"])}</td><td>dry / moist / wet</td><td>________</td><td></td></tr>'
        for c in vis_cells
    ) or '<tr><td colspan="7">No bare-soil cells found; pick 4 to 10 open spots in the field.</td></tr>'

    cal_steps = "".join(f"<li>{_esc(s)}</li>" for s in (calibration.get("steps") or []))
    cal_block = (
        f'<p><strong>Calibration:</strong> {_esc(calibration.get("label", "uncalibrated: add 4 to 10 ground readings"))}</p>'
        + (f"<ol>{cal_steps}</ol>" if not calibration.get("calibrated") else "")
    )

    return (
        '<section class="card" id="surface-dryness">'
        '<h2><span class="lang-en">Soil surface and water</span><span class="lang-hi">मिट्टी की सतह और पानी</span></h2>'
        + chips
        + _plain4(en, hi)
        + f'<div class="spot-card" style="margin-bottom:12px">'
          f'<h3>Water card: {_esc(dfusion.get("card_label", "Not enough information"))} <span class="badge warn">{_esc(dfusion.get("rules_label", "rules not yet reviewed"))}</span></h3>'
          f'<p>{_esc(dfusion.get("reason", ""))} · Confidence: <strong>{_esc(dfusion.get("confidence", "weak"))}</strong></p>'
          f'<p class="tiny">{_esc(dfusion.get("modelled_soil_moisture_note", ""))} · Compare: {_esc(comp_txt)}</p>'
          f'<p class="tiny muted">{_esc(dfusion.get("limits_note", ""))}</p>'
          f'</div>'
        + gallery
        + f'<div class="chart">{hist_svg}</div>'
        + (f'<h3>Zones (6×6)</h3><div class="zone-grid-6">{zones_grid}</div>' if zones_grid else "")
        + '<h3>Weather inputs used</h3>'
        + f'<p>Rain last 3d: {_esc(wsum.get("rain_last_3d_mm"))} mm · Rain last 7d: {_esc(wsum.get("rain_last_7d_mm"))} mm · '
          f'Days since rain: {_esc(wsum.get("days_since_rain"))} · Dry spell: {_esc(wsum.get("dry_spell_days"))} d · '
          f'Water balance: {_esc(wsum.get("water_balance_mm"))} mm · Forecast 2d rain: {_esc(wsum.get("forecast_rain_2d_mm"))} mm · '
          f'Heat hours: {_esc(wsum.get("heat_hours"))}</p>'
        + '<h3>Decision matrix</h3>'
        + '<table><thead><tr><th>Image</th><th>Weather</th><th>Output</th></tr></thead>'
        + f'<tbody>{m_html}</tbody></table>'
        + cal_block
        + '<div class="reading-sheet">'
          '<h3>Printable ground reading sheet (4 to 10 spots)</h3>'
          '<p class="tiny">Check soil 2 cm deep at these cells and enter into <code>engine/inputs/ground_readings.json</code>.</p>'
          '<table><thead><tr><th>Cell</th><th>Zone</th><th>x, y (m)</th><th>Image estimate</th><th>Finger feel</th><th>Probe / value</th><th>Notes</th></tr></thead>'
          f'<tbody>{sheet_rows}</tbody></table>'
          '</div>'
        + "</section>"
    )
