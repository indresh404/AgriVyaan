"""Report sections, part 2: change, weather, soil, causes, actions, models, sources."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import charts
from .report_parts1 import DISCLAIMER, NO_ACCURACY, badge, esc, figure, fmt, graph_note, section, stat, table

DIRECTION_BADGE = {"worse": "bad", "better": "ok", "same": "info", "not enough data": "warn"}


# ---------------------------------------------------------------------------
# change over time
# ---------------------------------------------------------------------------
def change_html(change: Dict[str, Any], stage1: Dict[str, Any], records: Optional[Dict[str, Any]]) -> str:
    parts: List[str] = []
    mem_view = (records or {}).get("memory_view") or {}
    measured_cnt = int(mem_view.get("measured_scan_count") or 0)
    status = change.get("status")
    can_trend = (status == "ok") and (change.get("previous_origin") == "captured") and measured_cnt >= 2

    parts.append(
        f'<p class="lead">Digital field memory separates <b>measured scans</b> (<code>origin: captured</code>) from '
        f'<b>entered records</b> (<code>origin: entered</code>). Measured scans recorded: {measured_cnt}. '
        f'Result: {badge(esc(change.get("label", "Fly the same crop again to see change")), "ok" if can_trend else "warn")}</p>'
    )
    if not can_trend:
        parts.append(
            '<div class="flag warn"><b>Fly the same crop again to see change.</b> '
            + esc(change.get("reason", "Fewer than two measured scans (origin: captured) exist for this crop."))
            + " Entered records below are shown for context only and never count toward change or <code>times_seen</code>.</div>"
        )
    else:
        fld = change.get("field") or {}
        prev = change.get("previous_scan") or {}
        parts.append('<div class="grid cols-4">')
        parts.append(stat("Previous measured scan", esc(prev.get("scan_id")), f'{esc(prev.get("origin", "captured"))} · {fmt(fld.get("days_before"), 1)} days before'))
        parts.append(stat("Green cover change", f'{fmt(fld.get("green_delta_pct"), 2)} pts', f'previous {fmt(fld.get("previous_green_pct"), 2)}% → current {fmt(fld.get("current_green_pct"), 2)}%'))
        parts.append(stat("Weak area count", f'{esc(fld.get("previous_poor_area_count"))} → {esc(fld.get("current_poor_area_count"))}', "previous → current measured"))
        parts.append(stat("Weak area size change", f'{fmt(fld.get("poor_area_delta_m2"), 2)} m²', f'previous {fmt(fld.get("previous_poor_area_total_m2"), 2)} m² → current {fmt(fld.get("current_poor_area_total_m2"), 2)} m²'))
        parts.append("</div>")
        summ = change.get("summary") or {}
        parts.append(f'<p class="small">Zones worse: {esc(summ.get("worse", 0))} · same: {esc(summ.get("same", 0))} · better: {esc(summ.get("better", 0))} · '
                     f'not enough data: {esc(summ.get("not_enough_data", 0))}. Rule: {esc(change.get("rule", ""))}.</p>')
        zrows = [[f'<b>{esc(z["zone_id"])}</b>', badge(esc(z.get("direction", "")), DIRECTION_BADGE.get(str(z.get("direction")), "")),
                  fmt(z.get("change_score"), 4), esc(z.get("change_confidence", "")), esc(z.get("reason", ""))] for z in (change.get("zones") or [])]
        parts.append(table(["Zone", "Direction", "Change score", "Confidence", "Reason"], zrows, num_cols=(2,)))
        series = mem_view.get("green_series") or []
        if len(series) >= 2:
            parts.append(charts.line_chart(
                [{"name": "Green cover %", "values": [s.get("green_pct") for s in series], "color": charts.GREEN}],
                title="Green cover across measured scans", unit="%", labels=[str(s.get("flown_at") or "") for s in series],
            ))
            parts.append(graph_note(
                "Green cover trend",
                "Plots whole-field green canopy percentage across actual drone flights (origin: captured). A downward slope signals canopy loss or stress; an upward slope confirms recovery.",
            ))
        spot_upd = (records or {}).get("spot_memory_update") or {}
        rec_zones = spot_upd.get("recovered_zones") or []
        if rec_zones:
            parts.append(f'<p class="small"><b>Recovered zones:</b> {esc(", ".join(rec_zones))}</p>')

    # Separate panel for entered records
    if records and records.get("scans"):
        hist_rows = []
        for sc in records["scans"]:
            sm = sc.get("summary") or {}
            hist_rows.append([esc(sc.get("scan_id")), esc(sc.get("offset_days")), esc(str(sc.get("flown_at", ""))[:10]), esc(sm.get("green_pct")),
                              esc(sm.get("poor_area_count")), fmt(sm.get("poor_area_total_m2"), 2), badge("entered", "warn")])
        parts.append("<h3>Entered earlier records (not measured scans)</h3>")
        parts.append(table(["Record", "Days before survey", "Date", "Green %", "Weak areas", "Weak area m²", "Origin"], hist_rows, num_cols=(1, 3, 4, 5)))
    mem = (records or {}).get("memory") or []
    if mem:
        mrows = []
        for m in mem:
            pl = m.get("payload") or {}
            orig = m.get("origin", "entered")
            what = pl.get("what") or pl.get("text") or pl.get("note") or pl.get("summary") or str({k: v for k, v in pl.items() if k in ("zone_id", "green_pct", "area_m2", "times_seen")})
            mrows.append([esc(m.get("event_type")), esc(str(m.get("event_at", ""))[:10]), esc(m.get("times_seen") or 1) if orig == "captured" else "—", esc(what)[:160], esc(str(m.get("expires_at", ""))[:10]), badge(orig, "ok" if orig == "captured" else "warn")])
        parts.append("<h3>Crop memory (expires after 180 days)</h3>")
        parts.append(table(["Kind", "Recorded", "Times seen", "What was recorded", "Expires", "Origin"], mrows))
    return section("06", "change", "Field memory & change over time", "".join(parts))


# ---------------------------------------------------------------------------
# weather
# ---------------------------------------------------------------------------
def _daily(times: Sequence[str], values: Sequence[Optional[float]]) -> Tuple[List[str], List[Optional[float]]]:
    totals: Dict[str, float] = {}
    seen: Dict[str, bool] = {}
    for t, v in zip(times, values):
        day = str(t)[:5]
        seen[day] = True
        if v is not None:
            try:
                totals[day] = totals.get(day, 0.0) + float(v)
            except (TypeError, ValueError):
                pass
    days = list(seen.keys())
    return days, [round(totals.get(d, 0.0), 2) if d in totals else None for d in days]


def weather_html(weather: Dict[str, Any]) -> str:
    parts: List[str] = []
    st = weather.get("status")
    attribution = weather.get("attribution", "Weather data by Open-Meteo.com")
    if st == "missing":
        parts.append(f'<div class="flag warn"><b>Weather unknown.</b> {esc(weather.get("reason", "No cached weather."))} '
                     'All weather rules were skipped: no water advice, no blight-weather risk and no soil-moisture label are shown.</div>')
        parts.append('<p class="small">The engine runs fully offline. Fetch weather as a separate step with <code>python -m engine.cli fetch-online</code> while online; '
                     'the next <code>analyze</code> reads the cache and shows charts with the fetch time and age. Weather is gridded model data, not an on-farm measurement.</p>')
        return section("07", "weather", "Weather and water advice", "".join(parts), badge("weather unknown", "warn"))

    parts.append(f'<p class="lead">Cached weather for grid cell <code>{esc(weather.get("grid_key", ""))}</code> near {esc(weather.get("grid_lat_lon"))}. '
                 f'{badge("origin: fetched", "info")} {esc(weather.get("source", ""))} — <b>{esc(attribution)}</b>.</p>')
    stale = bool(weather.get("stale"))
    parts.append(f'<div class="flag {"warn" if stale else "info"}"><b>Fetched:</b> {esc(weather.get("fetched_at"))} '
                 f'(forecast {esc(weather.get("forecast_fetched_at"))}; archive {esc(weather.get("archive_fetched_at"))}). '
                 f'<b>Age at run time:</b> {fmt(weather.get("age_hours"), 2)} h. '
                 + ('This cache is older than the refresh window; run <code>fetch-online</code> when online to refresh.' if stale else
                    'The cache is within the refresh window (threshold in config.yaml is a STARTING VALUE).') + '</div>')
    ind = weather.get("indicators") or {}
    bal = weather.get("balance") or {}
    parts.append("<h3>Derived indicators</h3>")
    parts.append(table(["Indicator", "Value", "Rule (STARTING VALUE)"], [
        ["Humid hours (RH ≥ " + fmt(ind.get("humid_threshold_pct"), 0) + "%) in last " + esc(ind.get("humid_window_hours", 72)) + " h", esc(ind.get("humid_hours_72h") if ind.get("humid_hours_72h") is not None else "unknown"), "RH ≥ humid_rh_pct"],
        ["Rain last 7 days", (fmt(ind.get("rain_7d_mm"), 2) + " mm") if ind.get("rain_7d_mm") is not None else "unknown", "7-day sum"],
        ["Forecast rain next 3 days", (fmt(ind.get("forecast_rain_3d_mm"), 2) + " mm") if ind.get("forecast_rain_3d_mm") is not None else "unknown", "3-day forecast sum"],
        ["Dry-spell days", f'{esc(ind.get("dry_spell_days") if ind.get("dry_spell_days") is not None else "unknown")}', esc(ind.get("dry_spell_rule", "consecutive days < 1.0 mm"))],
        ["Frost flag (next 7 days)", esc(ind.get("frost_flag") if ind.get("frost_flag") is not None else "unknown") + f' <span class="tiny">min {fmt(ind.get("next7_min_c"), 1)} °C; {esc(ind.get("frost_days_next7", 0))} day(s)</span>', "T ≤ frost_temp_c"],
        ["Heat flag (next 7 days)", esc(ind.get("heat_flag") if ind.get("heat_flag") is not None else "unknown") + f' <span class="tiny">max {fmt(ind.get("next7_max_c"), 1)} °C; {esc(ind.get("heat_days_next7", 0))} day(s)</span>', "T ≥ heat_temp_c"],
        ["Water balance since last watering (rain − ET₀)", f'{fmt(bal.get("balance_mm"), 2)} mm <span class="tiny">rain {fmt(bal.get("rain_mm"), 2)} mm − ET₀ {fmt(bal.get("et0_mm"), 2)} mm over {esc(bal.get("hours"))} h</span>', "rain − ET₀"],
        ["Topsoil moisture (latest 24 h mean)", f'{fmt(weather.get("soil_moisture"), 4)} → <b>{esc(weather.get("soil_moisture_label", "unknown"))}</b> <span class="tiny">only likely dry / ok / likely wet</span>', "gridded model value"],
    ]))
    adv = weather.get("water_advice") or {}
    btn = {"Water now": "bad", "Wait": "warn", "Enough": "ok"}.get(str(adv.get("action")), "")
    parts.append("<h3>Water advice card</h3>")
    parts.append(f'<div class="evidence"><p>{badge("Water advice: " + str(adv.get("action", "unknown")), btn)} '
                 f'{badge("thresholds: STARTING VALUES", "warn")} {badge("rules skipped" if adv.get("rules_skipped") else "rules applied", "warn" if adv.get("rules_skipped") else "ok")}</p>'
                 f'<p><b>Reason:</b> {esc(adv.get("reason", ""))}</p>'
                 f'<p class="small"><b>Consistent recommendation:</b> Check root-zone moisture before watering. '
                 f'Rule: {esc(adv.get("rule", ""))}. Last watering record: {esc(str((adv.get("inputs") or {}).get("last_watering_date") or "not recorded"))}. '
                 f'{esc(adv.get("note", ""))} Advice depends on unreviewed rules and gridded data; check by hand before acting.</p></div>')
    bl = weather.get("blight")
    if bl:
        parts.append("<h3>Blight-weather risk</h3>")
        parts.append(f'<p>Weather risk score <b>{fmt(bl.get("weather_risk"), 3)}</b> · status {badge(str(bl.get("status", "unknown")), "info")} · '
                     f'rules {badge(str(bl.get("reviewed_label", "unreviewed")), "warn")}. {esc(bl.get("rules_note", ""))}</p>')
        if bl.get("description"):
            parts.append(f'<p class="small">Late blight pattern: {esc(bl["description"].get("late_blight", ""))} Early blight pattern: {esc(bl["description"].get("early_blight", ""))} '
                         'Weather risk is indicative and never a diagnosis.</p>')
        reasons = bl.get("reasons") or []
        if reasons:
            parts.append('<ul class="clean">' + "".join(f"<li>{esc(r)}</li>" for r in reasons) + "</ul>")
    ch = weather.get("charts")
    if ch and ch.get("time"):
        times = ch["time"]
        parts.append("<h3>Hourly forecast charts (cached forecast, recent hours and next days)</h3>")
        parts.append(charts.line_chart([
            {"name": "Temperature °C", "values": ch.get("temperature_c"), "color": charts.ORANGE},
            {"name": "Dew point °C", "values": ch.get("dew_point_c"), "color": charts.BLUE},
        ], title="Temperature and dew point", unit="°C", labels=times))
        parts.append(graph_note(
            "Temperature vs dew point",
            "When air temperature (orange) drops close to the dew point (blue), moisture condenses on leaves. Prolonged leaf wetness in cool-mild temperatures increases Late Blight risk.",
        ))
        parts.append(charts.line_chart([
            {"name": "Relative humidity %", "values": ch.get("humidity_pct"), "color": charts.BLUE},
        ], title="Relative humidity", unit="%", labels=times))
        parts.append(graph_note(
            "Relative humidity",
            "Tracks hourly atmospheric humidity (%). Sustained hours above 85–90% favour fungal spore germination on potato foliage.",
        ))
        days, rain = _daily(times, ch.get("precipitation_mm") or [])
        if days:
            parts.append(charts.bar_chart(days, rain, title="Precipitation by day", unit="mm", color=charts.BLUE, height=210))
            parts.append(graph_note(
                "Daily precipitation",
                "Total rainfall (mm) per day. Upcoming rain reduces irrigation need but increases splash dispersal of leaf pathogens.",
            ))
        parts.append(charts.line_chart([
            {"name": "Topsoil moisture", "values": ch.get("soil_moisture"), "color": charts.GREEN},
            {"name": "Soil temperature °C", "values": ch.get("soil_temperature_c"), "color": charts.PURPLE},
        ], title="Topsoil moisture and soil temperature", unit="m³/m³ and °C", labels=times))
        parts.append(graph_note(
            "Topsoil moisture & soil temperature",
            "Modelled 0–7 cm soil moisture (m³/m³, green) and soil temperature (°C, purple). Helps verify whether dry canopy patches match dry topsoil before irrigating.",
        ))
    arch = weather.get("archive_summary")
    if arch:
        parts.append("<h3>Archive summary for the survey window</h3>")
        parts.append(table(["Measure", "Value"], [
            ["Period", f'{esc(arch.get("start_date"))} to {esc(arch.get("end_date"))} ({esc(arch.get("hours"))} hours)'],
            ["Rain total", fmt(arch.get("rain_mm"), 2) + " mm"],
            ["Reference ET₀ total / mean per day", f'{fmt(arch.get("et0_mm"), 2)} mm / {fmt(arch.get("mean_et0_mm_per_day"), 2)} mm per day'],
            ["Mean temperature", fmt(arch.get("mean_temperature_c"), 2) + " °C"],
            ["Mean relative humidity", fmt(arch.get("mean_humidity_pct"), 2) + " %"],
            ["Mean dew point", fmt(arch.get("mean_dew_point_c"), 2) + " °C"],
            ["Maximum wind speed", fmt(arch.get("max_wind_kmh"), 1) + " km/h"],
            ["Mean soil temperature (0–7 cm)", fmt(arch.get("soil_temperature_mean_c"), 2) + " °C"],
            ["Mean soil moisture (0–7 cm)", fmt(arch.get("soil_moisture_mean"), 4)],
        ]))
    unknowns = weather.get("unknowns") or []
    if unknowns:
        parts.append('<p class="small">Weather unknowns: ' + esc(", ".join(unknowns)) + "</p>")
    parts.append(f'<p class="small">{esc(attribution)}. Weather is gridded model data for about a 1 km cell, not an on-site measurement. '
                 'Weather rules in <code>data/blight_weather_rules.json</code> and thresholds in <code>config.yaml</code> are STARTING VALUES and unreviewed. '
                 f'{esc(DISCLAIMER)}</p>')
    return section("07", "weather", "Weather and water advice", "".join(parts), badge("origin: fetched", "info"))


# ---------------------------------------------------------------------------
# soil card
# ---------------------------------------------------------------------------
def soil_html(soil_card: Optional[Dict[str, Any]], soil_meta: Optional[Dict[str, Any]] = None) -> str:
    parts: List[str] = []
    if not soil_card or not isinstance(soil_card.get("values"), dict):
        parts.append('<div class="flag warn"><b>Soil card: unknown.</b> No confirmed soil card is stored. Only a confirmed card is used; drafts never feed advice.</div>')
        return section("08", "soil", "Soil card", "".join(parts), badge("not entered", "warn"))
    values = soil_card.get("values") or {}
    td = soil_card.get("test_date") or {}
    parts.append(f'<p class="lead">{badge("origin: entered", "warn")} {badge("status: " + str(soil_card.get("status", "confirmed")), "ok")} '
                 f'{badge("baseline only", "info")} Values were typed or prepared by the operator from the printed Soil Health Card. '
                 f'They are a baseline from about {esc(td.get("days_before_survey", "unknown"))} days before the survey, not today\'s soil.</p>')
    parts.append('<div class="grid cols-4">')
    parts.append(stat("Test date", f'{esc(td.get("days_before_survey", "unknown"))} days before survey', esc(td.get("source", ""))))
    parts.append(stat("Card number", esc(soil_card.get("card_number", "unknown"))))
    parts.append(stat("Lab name", esc(soil_card.get("lab_name", "unknown"))))
    parts.append(stat("Reference id", esc(soil_card.get("reference_id", "unknown"))))
    parts.append("</div>")
    rows = []
    low = []
    for param, v in values.items():
        if not isinstance(v, dict):
            continue
        rating = str(v.get("rating") or "unknown")
        rb = badge(rating, "warn" if rating in ("Low", "Acidic", "Slightly acidic") else ("bad" if rating in ("Critical", "Injurious") else "ok"))
        if rating == "Low":
            low.append(param)
        rows.append([f"<b>{esc(param)}</b>", fmt(v.get("value"), 4).rstrip("0").rstrip(".") if isinstance(v.get("value"), float) else esc(v.get("value")), esc(v.get("unit", "")), rb])
    parts.append("<h3>Entered values and printed ratings</h3>")
    parts.append(table(["Parameter", "Value", "Unit", "Rating (as on card)"], rows, num_cols=(1,)))
    if low:
        parts.append('<div class="flag warn"><b>Low ratings on the card:</b> ' + esc(", ".join(low)) + '. These are baseline ratings only and do not diagnose the current crop. '
                     'Confirm with a fresh soil test this season.</div>')
    parts.append(f'<p class="small">{esc(soil_card.get("note", ""))} {esc(soil_card.get("rating_source", ""))}.</p>')
    recs = soil_card.get("recommendation_lines") or []
    if recs:
        parts.append("<h3>Recommendation lines from the card (in words only)</h3><ul class=\"clean\">")
        parts.extend(f"<li>{esc(r)}</li>" for r in recs)
        parts.append("</ul>")
        parts.append(f'<p class="small">{esc(soil_card.get("recommendation_note", "No doses or product brands."))} No pesticide, dose or brand is given by this engine.</p>')
    return section("08", "soil", "Soil card", "".join(parts), badge("origin: entered · baseline", "warn"))


# ---------------------------------------------------------------------------
# possible causes
# ---------------------------------------------------------------------------
def causes_html(causes: Dict[str, Any]) -> str:
    parts: List[str] = []
    reviewed = bool(causes.get("agronomist_reviewed"))
    parts.append(f'<p class="lead">{badge(str(causes.get("reviewed_label", "not reviewed by an agronomist")), "ok" if reviewed else "warn")} '
                 f'Rules file: <code>{esc(causes.get("rules_file", ""))}</code>. Possible causes are things to check; none is a diagnosis. '
                 'The unknown entry is always listed so the list never implies certainty.</p>')
    found = causes.get("causes") or []
    for c in found:
        score = float(c.get("score") or 0.0)
        ev = "".join(f'<li>{esc(e.get("text"))} <span class="tiny">weight {esc(e.get("weight"))}</span></li>' for e in (c.get("evidence") or []))
        parts.append(f'<div class="cause"><h4>{esc(c.get("label"))} {badge("possible cause to check, not a diagnosis", "warn")}</h4>'
                     f'<div class="scorebar"><span style="width:{max(4.0, min(100.0, score * 100.0)):.1f}%"></span></div>'
                     f'<p class="small">Rule score {fmt(score, 2)} · {esc(c.get("label_kind", ""))} · source: {esc(c.get("source", ""))}</p>'
                     f'<ul class="clean">{ev}</ul><p class="small"><b>What would confirm it:</b> {esc(c.get("would_confirm", ""))}</p></div>')
    if not found:
        parts.append('<p>No cause rule reached its starting threshold. That does not mean the crop is healthy; see the unknown entry.</p>')
    unk = causes.get("unknown") or {}
    parts.append(f'<div class="cause unknown"><h4>{esc(unk.get("label", "Unknown (not enough evidence)"))} {badge("always listed", "warn")}</h4>'
                 f'<p class="small">{esc(unk.get("would_confirm", ""))}. Missing signals: '
                 + esc(", ".join(sorted({s for e in (causes.get("evaluated") or []) for s in (e.get("missing_signals") or [])})) or "none recorded")
                 + ".</p></div>")
    parts.append('<p class="small">Rules reuse STARTING VALUES in <code>data/cause_rules.json</code>; cause rules are not reviewed by an agronomist. '
                 + esc(DISCLAIMER) + "</p>")
    return section("09", "causes", "Possible causes", "".join(parts))


# ---------------------------------------------------------------------------
# what to do / health
# ---------------------------------------------------------------------------
def actions_html(health: Dict[str, Any]) -> str:
    parts: List[str] = []
    cond = health.get("condition") or {}
    parts.append(f'<p class="lead">{badge("possible pattern, not a diagnosis", "warn")} {badge("verification: " + str((health.get("verification") or {}).get("status", "unverified")), "warn")}</p>')
    parts.append('<div class="grid cols-2">')
    parts.append(f'<div class="stat"><div class="k">Condition</div><div class="s"><b>{esc(cond.get("label", ""))}</b> — {esc(cond.get("detail", ""))}</div></div>')
    spots = health.get("spots") or {}
    parts.append(f'<div class="stat"><div class="k">Spots on close-ups</div><div class="s">{esc(spots.get("closeups_with_spots", 0))} of {esc(spots.get("closeup_count", 0))} close-ups show spots; '
                 f'total candidates {esc(spots.get("total_spots", 0))}; largest visible affected share {fmt(spots.get("max_affected_share_pct"), 3)}%. {esc(spots.get("label", ""))}. {esc(spots.get("note", ""))}</div></div>')
    water = health.get("water") or {}
    parts.append(f'<div class="stat"><div class="k">Water</div><div class="s"><b>{esc(water.get("advice", "unknown"))}</b> — {esc(water.get("reason", ""))} '
                 f'Topsoil moisture label: {esc(water.get("soil_moisture_label", "unknown"))}. Last watering record: {esc(str(water.get("last_watering_date") or "not recorded"))}. '
                 f'{badge("thresholds: STARTING VALUES", "warn")} {esc(water.get("note", ""))}</div></div>')
    pest = health.get("pest") or {}
    parts.append(f'<div class="stat"><div class="k">Pest</div><div class="s">{esc(pest.get("label", "unknown (not assessed by photos)"))}. {esc(pest.get("note", ""))}</div></div>')
    wr = health.get("weather_risk") or {}
    parts.append(f'<div class="stat"><div class="k">Weather risk (blight-weather rule)</div><div class="s">status {esc(wr.get("status", "unknown"))}; weather risk {fmt(wr.get("weather_risk"), 3)}; rules {esc(wr.get("reviewed_label", "unreviewed"))}. {esc(wr.get("note", ""))}</div></div>')
    gs = health.get("growth_stage") or {}
    parts.append(f'<div class="stat"><div class="k">Growth stage</div><div class="s">{esc(gs.get("stage", "unknown"))} (days since planting: {esc(gs.get("days_since_planting", "unknown"))}). {esc(gs.get("note", ""))}</div></div>')
    hw = health.get("harvest_window") or {}
    parts.append(f'<div class="stat"><div class="k">Harvest window</div><div class="s">{esc(hw.get("label", "not estimated"))}. {esc(hw.get("note", ""))}</div></div>')
    parts.append("</div>")
    parts.append("<h3>Suggested next steps for the operator</h3>")
    steps = health.get("next_steps") or []
    if steps:
        parts.append('<div class="grid cols-2">')
        for s in steps:
            parts.append(f'<div class="stat"><div class="s"><b>{esc(s.get("title", ""))}</b><br>{esc(s.get("detail", ""))}<br><span class="tiny">Source: {esc(s.get("source", ""))}</span></div></div>')
        parts.append("</div>")
    ver = health.get("verification") or {}
    parts.append(f'<div class="flag warn"><b>{esc(ver.get("label", "Possible pattern only."))}</b> ' + " ".join(esc(x) for x in (ver.get("statements") or [])) + f' {esc(ver.get("note", ""))}</div>')
    summ = health.get("summaries") or {}
    read = summ.get("readability_en") or {}
    parts.append("<h3>Plain-language summary</h3>")
    parts.append('<div class="summary-box"><b>English</b>'
                 + ("".join(f"<p>{esc(s.strip())}.</p>" for s in str(summ.get("en", "")).split(". ") if s.strip()))
                 + f'<p class="tiny">Sentences: {esc(summ.get("en_sentences"))}; longest sentence {esc(summ.get("en_max_words_in_sentence"))} words (limit {esc(summ.get("sentence_max_words_limit"))}). '
                 f'Readability (textstat): Flesch reading ease {fmt(read.get("flesch_reading_ease"), 1)}, Gunning Fog {fmt(read.get("gunning_fog"), 2)} '
                 f'(target about {fmt(summ.get("fog_target"), 1)}, allowed up to {fmt(summ.get("fog_max_allowed"), 1)}), Flesch–Kincaid grade {fmt(read.get("flesch_kincaid_grade"), 1)}.</p>'
                 f'<b>हिन्दी (Hindi)</b><div class="hi" lang="hi">{esc(summ.get("hi", ""))}</div>'
                 f'<p class="tiny">{esc(summ.get("note", ""))} Longest Hindi sentence: {esc(summ.get("hi_max_words_in_sentence"))} words.</p></div>')
    unk = health.get("unknowns") or []
    if unk:
        parts.append("<h3>Unknowns in this run</h3><ul class=\"clean\">" + "".join(f"<li>{esc(u)}</li>" for u in unk) + "</ul>")
    return section("10", "actions", "What to do", "".join(parts))


# ---------------------------------------------------------------------------
# compare (offline vs online) & fusion
# ---------------------------------------------------------------------------
def compare_html(compare_data: Dict[str, Any]) -> str:
    parts: List[str] = []
    avail = bool(compare_data.get("available"))
    changed = bool(compare_data.get("changed"))
    parts.append(f'<p class="lead" id="compare-summary">{esc(compare_data.get("summary") or "Offline and online comparison.")}</p>')
    if not avail:
        parts.append('<div class="flag warn"><b>Online data unavailable.</b> Only the offline run is available in this report.</div>')
    elif not changed:
        parts.append('<div class="flag info"><b>No decision changed.</b> Online data did not change any decision for this survey.</div>')
    else:
        rows = compare_data.get("rows") or []
        if rows:
            trows = [[f'<b>{esc(r.get("field"))}</b>', esc(r.get("offline")), esc(r.get("online"))] for r in rows]
            parts.append(table(["Output", "Offline", "Online"], trows))
    ex = compare_data.get("changed_decision_example")
    if isinstance(ex, dict):
        parts.append('<div class="flag info"><b>Fusion changed a decision:</b> Zone <code>' + esc(ex.get("zone_id"))
                     + f'</code> moved from rank {esc(ex.get("offline_rank"))} ({esc(ex.get("offline_band"))}) to rank '
                     + f'{esc(ex.get("online_rank"))} ({esc(ex.get("online_band"))}).</div>')
    return section("10b", "compare", "Offline vs Online Compare", "".join(parts))


def fusion_html(fusion: Dict[str, Any], weather: Dict[str, Any], soil_card: Optional[Dict[str, Any]],
                change: Dict[str, Any], stage2: Dict[str, Any], compare_data: Dict[str, Any],
                env_risk_data: Optional[Dict[str, Any]] = None) -> str:
    parts: List[str] = []
    weights = fusion.get("weights") or {}
    w_avail = (weather or {}).get("status") in ("ok", "partial")
    c_avail = (change or {}).get("status") == "ok"
    s_avail = bool(soil_card and isinstance(soil_card.get("values"), dict))
    n_avail = bool((fusion.get("neighbour") or {}).get("available"))
    sp_avail = bool((stage2.get("summary") or {}).get("placed_count"))

    parts.append(f'<p class="lead">{badge("STARTING VALUES", "warn")} Priority combines aerial, change, weather, growth stage, soil, memory, and environmental disaster-risk inputs. '
                 f'{esc(fusion.get("note", ""))}</p>')

    # Environmental Risk Fusion (Open-Meteo Rainfall + NDMA SACHET RSS)
    er = env_risk_data if isinstance(env_risk_data, dict) else {}
    rain_fc = er.get("rainfall_forecast") or {}
    sachet_feed = er.get("sachet_feed") or {}
    matched_alerts = er.get("matched_alerts") or []
    advisories = er.get("advisories") or []
    overall_er = str(er.get("overall_environmental_risk") or "risk unknown")
    sachet_status = str(sachet_feed.get("data_status") or "unavailable")
    sachet_stale = bool(sachet_feed.get("is_stale", True))
    sachet_avail = sachet_status in ("live", "cached")

    w_ind = (weather or {}).get("indicators") or {}
    rain_3d = w_ind.get("forecast_rain_3d_mm")
    rain_24h = rain_fc.get("next_24h_rain_mm")
    rain_48h = rain_fc.get("next_48h_rain_mm")

    er_badge_kind = "bad" if overall_er == "HIGH" else ("warn" if overall_er in ("MODERATE", "risk unknown", "partial (alerts unavailable)") else "ok")
    sachet_badge_txt = f"{sachet_status} (cached/stale)" if (sachet_status == "cached" or (sachet_stale and sachet_status != "unavailable")) else sachet_status
    sachet_badge_kind = "ok" if sachet_status == "live" else "warn"

    sachet_note = sachet_feed.get("limitation") or (
        "NDMA SACHET public RSS endpoints returned text/html (portal SPA) or offline mode is active; "
        "no live CAP/RSS XML alerts were parsed (status: risk unknown / alerts unavailable)."
    )
    rain_txt = (
        f"24h: {fmt(rain_24h, 1)} mm · 48h: {fmt(rain_48h, 1)} mm · 3d: {fmt(rain_3d, 1)} mm"
        if rain_24h is not None
        else (f"3d: {fmt(rain_3d, 2)} mm" if rain_3d is not None else "unavailable (risk unknown)")
    )
    rain_rule = (
        "Heavy rain forecast. Check soil moisture before irrigating."
        if ((rain_24h is not None and float(rain_24h) >= 30.0) or (rain_3d is not None and float(rain_3d) >= 30.0))
        else "No heavy rain threshold (>= 30 mm) exceeded; verify root-zone moisture before irrigating."
        if (rain_24h is not None or rain_3d is not None)
        else "Rainfall forecast unavailable (risk unknown)."
    )
    parts.append(f'<h3>Environmental Risk Fusion (Open-Meteo Rainfall + NDMA SACHET Alerts) {badge("Risk: " + overall_er, er_badge_kind)}</h3>')
    parts.append(
        table(
            ["Signal", "Status / Value", "Deterministic Rule / Action"],
            [
                ["Open-Meteo rain forecast", esc(rain_txt), esc(rain_rule)],
                ["NDMA SACHET disaster alerts", badge(sachet_badge_txt, sachet_badge_kind) + f' · matched: {len(matched_alerts)} (expired filtered: {esc(sachet_feed.get("expired_filtered_count", 0))}, outside area: {esc(sachet_feed.get("outside_area_filtered_count", 0))})', esc(sachet_note)],
                ["Dam release & flood rule", "Requires verified release + downstream evidence", "If downstream exposure is unknown, report 'Downstream exposure unknown'. Never invent arrival times."],
                ["Cyclone rule", "Matched polygon / district + valid window", "Cyclone warning: avoid unsafe fieldwork."],
            ],
        )
    )
    if matched_alerts:
        al_rows = []
        for al in matched_alerts:
            al_rows.append([
                badge(esc(al.get("hazard_type", "advisory")), "bad" if al.get("exposure_status") in ("verified_downstream", "in_flood_alert_area", "in_cyclone_alert_area") else "warn"),
                esc(al.get("affected_area", "")),
                f'{esc(al.get("issue_time", "N/A"))} → {esc(al.get("expiry_time", "N/A"))}',
                esc(al.get("reason", al.get("title", ""))),
                esc(al.get("suggested_action", "")),
                f'<a href="{esc(al.get("source_link", "https://sachet.ndma.gov.in/"))}">Source</a>',
            ])
        parts.append("<h4>Matched Disaster &amp; Flood Alerts</h4>")
        parts.append(table(["Hazard", "Affected Area", "Validity Window", "Reason", "Suggested Action", "Source"], al_rows))
    elif advisories:
        adv_rows = [[esc(a.get("rule")), badge(esc(a.get("severity")), "warn"), esc(a.get("reason")), esc(a.get("suggested_action"))] for a in advisories]
        parts.append("<h4>Active Deterministic Environmental Advisories</h4>")
        parts.append(table(["Rule", "Severity", "Reason", "Suggested Action"], adv_rows))

    # 1. Inputs table
    in_rows = [
        ["Aerial anomaly", "Stage 1 photo", "Both", "Current scan", fmt(weights.get("anomaly"), 2), badge("active", "ok")],
        ["Change since last scan", "local.db history", "Both", "Entered record", fmt(weights.get("change"), 2), badge("active" if c_avail else "unavailable", "ok" if c_avail else "warn")],
        ["Weather risk", "Open-Meteo", "Online / cache", esc((weather or {}).get("fetched_at") or "unknown"), fmt(weights.get("weather"), 2), badge("active" if w_avail else "unavailable", "ok" if w_avail else "warn")],
        ["Disaster & flood alerts", "NDMA SACHET + Rain", "Online / cache", esc(sachet_feed.get("fetched_at") or "unavailable"), "Advisory gate", badge(sachet_badge_txt, sachet_badge_kind)],
        ["Growth stage", "Crop calendar", "Both", "Sowing date", fmt(weights.get("stage"), 2), badge("active", "ok")],
        ["Soil-card prior", "Entered card", "Both", "Baseline", "Prior only", badge("active" if s_avail else "not entered", "ok" if s_avail else "warn")],
        ["Spot memory", "Stage 2 / memory", "Both", "180-day window", fmt(weights.get("days_since_checked"), 2), badge("active" if sp_avail else "baseline", "info")],
        ["Neighbour alert", "neighbours.json", "Offline local", "Simulated local", fmt(weights.get("neighbour"), 2), badge("simulated" if n_avail else "unavailable", "warn")],
    ]
    parts.append("<h3>Fusion inputs</h3>")
    parts.append(table(["Input", "Source", "Availability", "Freshness", "Weight (STARTING VALUE)", "State"], in_rows, num_cols=(4,)))

    # 2. Animated flow diagram (inline SVG, offline)
    parts.append("<h3>Fusion data flow</h3>")
    w_anom = fmt(weights.get("anomaly"), 2)
    w_chg = fmt(weights.get("change"), 2)
    w_wea = fmt(weights.get("weather"), 2)
    w_stg = fmt(float(weights.get("stage") or 0) + float(weights.get("recency") or 0), 2)
    top_z = (fusion.get("top_three") or [{}])[0]
    top_lbl = f"{top_z.get('zone_id', '—')} ({fmt(top_z.get('priority'), 2)})" if top_z.get("zone_id") else "Ranked"
    dis_active = sachet_avail or bool(matched_alerts) or (overall_er not in ("risk unknown",))
    dis_lbl = f"{overall_er} · {len(matched_alerts)} alert(s)" if matched_alerts else f"{overall_er} · {sachet_status}"
    parts.append(
        '<div class="fusion-flow-wrap">'
        '<svg class="fusion-flow-svg" viewBox="0 0 760 248" role="img" aria-label="Fusion inputs including disaster alerts flowing to zone priority and actions">'
        '<defs><marker id="farr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 1 L9 5 L0 9 Z" fill="#34d399"/></marker></defs>'
        '<path class="fn-wire" fill="none" stroke="#34d399" stroke-width="2" d="M180 30 C235 30, 235 124, 286 124" marker-end="url(#farr)"/>'
        f'<path class="fn-wire {"" if c_avail else "fn-muted"}" fill="none" stroke="#34d399" stroke-width="2" d="M180 77 C235 77, 235 124, 286 124" marker-end="url(#farr)"/>'
        f'<path class="fn-wire {"" if w_avail else "fn-muted"}" fill="none" stroke="#34d399" stroke-width="2" d="M180 124 L286 124" marker-end="url(#farr)"/>'
        f'<path class="fn-wire {"" if dis_active else "fn-muted"}" fill="none" stroke="#fbbf24" stroke-width="2" d="M180 171 C235 171, 235 124, 286 124" marker-end="url(#farr)"/>'
        '<path class="fn-wire" fill="none" stroke="#34d399" stroke-width="2" d="M180 218 C235 218, 235 124, 286 124" marker-end="url(#farr)"/>'
        '<path class="fn-wire" fill="none" stroke="#34d399" stroke-width="2" d="M454 124 L506 124" marker-end="url(#farr)"/>'
        '<path class="fn-wire" fill="none" stroke="#34d399" stroke-width="2" d="M626 124 L658 124" marker-end="url(#farr)"/>'
        f'<g class="fn-node"><rect x="14" y="12" width="166" height="36" rx="6" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="97" y="28" text-anchor="middle" font-weight="700" font-size="11" fill="#ecfdf5">Aerial anomaly</text><text x="97" y="42" text-anchor="middle" font-size="10" fill="#a7f3d0">weight {esc(w_anom)} · active</text></g>'
        f'<g class="fn-node {"" if c_avail else "fn-muted"}"><rect x="14" y="59" width="166" height="36" rx="6" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="97" y="75" text-anchor="middle" font-weight="700" font-size="11" fill="#ecfdf5">Change vs last</text><text x="97" y="89" text-anchor="middle" font-size="10" fill="#a7f3d0">weight {esc(w_chg)} · {"active" if c_avail else "unavailable"}</text></g>'
        f'<g class="fn-node {"" if w_avail else "fn-muted"}" id="fn-weather"><rect x="14" y="106" width="166" height="36" rx="6" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="97" y="122" text-anchor="middle" font-weight="700" font-size="11" fill="#ecfdf5">Weather risk</text><text x="97" y="136" text-anchor="middle" font-size="10" fill="#a7f3d0">weight {esc(w_wea)} · {"active" if w_avail else "unavailable"}</text></g>'
        f'<g class="fn-node {"" if dis_active else "fn-muted"}" id="fn-disaster"><rect x="14" y="153" width="166" height="36" rx="6" fill="#1f1a0d" stroke="#d97706" stroke-width="1.5"/><text x="97" y="169" text-anchor="middle" font-weight="700" font-size="11" fill="#fef3c7">Disaster &amp; Flood (SACHET)</text><text x="97" y="183" text-anchor="middle" font-size="10" fill="#fde68a">{esc(dis_lbl)}</text></g>'
        f'<g class="fn-node"><rect x="14" y="200" width="166" height="36" rx="6" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="97" y="216" text-anchor="middle" font-weight="700" font-size="11" fill="#ecfdf5">Stage &amp; memory</text><text x="97" y="230" text-anchor="middle" font-size="10" fill="#a7f3d0">weight {esc(w_stg)} · active</text></g>'
        '<g class="fn-core"><rect x="290" y="90" width="164" height="68" rx="10" fill="#183a28" stroke="#34d399" stroke-width="2"/><text x="372" y="118" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">Priority &amp; Risk Fusion</text><text x="372" y="137" text-anchor="middle" font-size="10" fill="#a7f3d0">zone score + hazard rules</text></g>'
        f'<g class="fn-node"><rect x="510" y="90" width="116" height="68" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="568" y="118" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">Zone Rank</text><text x="568" y="137" text-anchor="middle" font-size="10" fill="#a7f3d0">Top: {esc(top_lbl)}</text></g>'
        '<g class="fn-node"><rect x="662" y="90" width="88" height="68" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="706" y="118" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">Actions</text><text x="706" y="137" text-anchor="middle" font-size="10" fill="#a7f3d0">Walk + Safety</text></g>'
        '</svg></div>'
    )

    # 3. Per-zone stacked bars + why top zone is first
    zones = fusion.get("zones") or []
    parts.append("<h3>Per-zone priority breakdown</h3>")
    parts.append('<div id="fusion-bars" class="fusion-bars"></div>')
    top = (fusion.get("top_three") or [])
    if top:
        parts.append('<div class="grid cols-3" id="fusion-why-cards">')
        for idx, z in enumerate(top, start=1):
            why = "; ".join(str(x) for x in (z.get("why") or [])[:3])
            parts.append(f'<div class="stat"><div class="k">#{idx} · {esc(z.get("zone_id"))} ({esc(z.get("band"))})</div>'
                         f'<div class="s">Priority <b>{fmt(z.get("priority"), 3)}</b> — {esc(why)}</div></div>')
        parts.append("</div>")

    # 4. Rank comparison offline vs online
    shifts = compare_data.get("rank_shifts") or []
    if shifts:
        srows = []
        for r in shifts[:12]:
            sh = int(r.get("shift") or 0)
            arrow = f"↑ {sh}" if sh > 0 else (f"↓ {abs(sh)}" if sh < 0 else "—")
            srows.append([f'<b>{esc(r.get("zone_id"))}</b>', esc(r.get("offline_rank")), esc(r.get("online_rank")), arrow, esc(r.get("offline_band")), esc(r.get("online_band"))])
        parts.append("<h3>Rank comparison (offline vs online)</h3>")
        parts.append(table(["Zone", "Offline rank", "Online rank", "Shift", "Offline band", "Online band"], srows, num_cols=(1, 2)))

    # 5. What-if weights exploration (interactive JS)
    parts.append('<h3>What-if weights <span class="badge warn">exploration, not saved</span></h3>')
    parts.append('<div id="fusion-whatif" class="fusion-whatif"></div>')

    return section("10c", "fusion", "Fusion priority breakdown", "".join(parts))


def ai_simulation_html(
    run: Dict[str, Any],
    stage1: Dict[str, Any],
    stage2: Dict[str, Any],
    weather: Dict[str, Any],
    fusion: Dict[str, Any],
    causes: Dict[str, Any],
) -> str:
    s1 = stage1.get("summary") or {}
    s2 = stage2.get("summary") or {}
    qual = stage1.get("quality") or {}
    cls = stage1.get("classes") or {}
    top_zones = fusion.get("top_three") or []
    top_z_txt = ", ".join(f"{z.get('zone_id')} ({fmt(z.get('priority'), 2)})" for z in top_zones) or "none"

    parts: List[str] = []
    parts.append(
        '<p class="lead">Interactive end-to-end explanation of how the AgriVyaan AI engine processes this survey, '
        'paired with a live 12-month field impact simulation. Runs 100% offline in this page.</p>'
    )

    # 1. Interactive AI Process Graph
    parts.append('<h3>1. Live AI Processing Pipeline (Click any stage or press Play)</h3>')
    parts.append(
        '<div class="aisim-toolbar">'
        '<button type="button" class="btn" id="aisim-play">▶ Play live pipeline</button>'
        '<span class="tiny" id="aisim-step-status">Click any node below to inspect formulas and real values from this run.</span>'
        '</div>'
    )
    parts.append(
        '<div class="aisim-graph-wrap">'
        '<svg class="aisim-svg" id="aisim-svg" viewBox="0 0 920 190" role="img" aria-label="Interactive AI processing pipeline graph">'
        '<defs><marker id="aiarr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto">'
        '<path d="M0 1 L9 5 L0 9 Z" fill="#34d399"/></marker></defs>'
        '<path class="aisim-wire" data-from="0" data-to="1" fill="none" stroke="#34d399" stroke-width="2" d="M115 62 L151 62" marker-end="url(#aiarr)"/>'
        '<path class="aisim-wire" data-from="1" data-to="2" fill="none" stroke="#34d399" stroke-width="2" d="M260 62 L296 62" marker-end="url(#aiarr)"/>'
        '<path class="aisim-wire" data-from="2" data-to="3" fill="none" stroke="#34d399" stroke-width="2" d="M415 62 L451 62" marker-end="url(#aiarr)"/>'
        '<path class="aisim-wire" data-from="3" data-to="4" fill="none" stroke="#34d399" stroke-width="2" d="M565 62 L601 62" marker-end="url(#aiarr)"/>'
        '<path class="aisim-wire" data-from="4" data-to="5" fill="none" stroke="#34d399" stroke-width="2" d="M715 62 L751 62" marker-end="url(#aiarr)"/>'
        '<path class="aisim-wire" data-from="5" data-to="6" fill="none" stroke="#34d399" stroke-width="2" d="M827 94 L827 131 L494 131" marker-end="url(#aiarr)"/>'
        '<g class="aisim-node active" data-step="0" tabindex="0"><rect x="10" y="30" width="105" height="64" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="62" y="54" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">1. Inputs</text><text x="62" y="74" text-anchor="middle" font-size="10" fill="#a7f3d0">Photo + KML</text></g>'
        '<g class="aisim-node" data-step="1" tabindex="0"><rect x="155" y="30" width="105" height="64" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="207" y="54" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">2. Quality</text><text x="207" y="74" text-anchor="middle" font-size="10" fill="#a7f3d0">Blur &amp; glare</text></g>'
        '<g class="aisim-node" data-step="2" tabindex="0"><rect x="300" y="30" width="115" height="64" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="357" y="54" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">3. Stage 1</text><text x="357" y="74" text-anchor="middle" font-size="10" fill="#a7f3d0">ExG / VARI / HSV</text></g>'
        '<g class="aisim-node" data-step="3" tabindex="0"><rect x="455" y="30" width="110" height="64" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="510" y="54" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">4. Weak Areas</text><text x="510" y="74" text-anchor="middle" font-size="10" fill="#a7f3d0">MAD clusters</text></g>'
        '<g class="aisim-node" data-step="4" tabindex="0"><rect x="605" y="30" width="110" height="64" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="660" y="54" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">5. Stage 2</text><text x="660" y="74" text-anchor="middle" font-size="10" fill="#a7f3d0">Spot tiles</text></g>'
        '<g class="aisim-node" data-step="5" tabindex="0"><rect x="755" y="30" width="145" height="64" rx="8" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="827" y="54" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">6. Context</text><text x="827" y="74" text-anchor="middle" font-size="10" fill="#a7f3d0">Weather + Soil + Change</text></g>'
        '<g class="aisim-node" data-step="6" tabindex="0"><rect x="330" y="102" width="160" height="58" rx="10" fill="#102117" stroke="#2e7d52" stroke-width="1.5"/><text x="410" y="126" text-anchor="middle" font-weight="700" font-size="12" fill="#ecfdf5">7. Priority Fusion</text><text x="410" y="145" text-anchor="middle" font-size="10" fill="#a7f3d0">Ranked zones &amp; guide</text></g>'
        '</svg></div>'
    )
    parts.append('<div id="aisim-detail" class="evidence"></div>')

    # Embed real run values for the JS pipeline explainer
    import json as _json
    ai_payload = {
        "steps": [
            {
                "title": "1. Inputs & Georeference",
                "what": "Reads full_crop image, close-ups, and crop.kml polygon; builds a local metre coordinate frame (origin at corner A).",
                "formula": "Homography H maps image pixels to local metres; falls back to approximate rectangle if corners.json is absent.",
                "measured": f"Mode: {s1.get('georef_mode', 'unknown')} · Position error: ±{fmt(s1.get('position_error_m'), 2)} m · Crop area: {fmt(s1.get('crop_area_m2') or (stage1.get('kml') or {}).get('geodesic_area_m2'), 1)} m²",
            },
            {
                "title": "2. Image Quality Gate",
                "what": "Checks sharpness (Laplacian variance), brightness, and glare before any vegetation math runs.",
                "formula": "blur_score = var(Laplacian(gray)); pass if blur >= threshold and glare <= max_glare (STARTING VALUES).",
                "measured": f"Quality: {qual.get('label', 'unknown')} · Passed: {qual.get('passed', False)}",
            },
            {
                "title": "3. Stage 1 Vegetation Indices & HSV Classes",
                "what": "Computes Excess Green (ExG = 2G - R - B) and VARI per pixel, separates plants from soil, and classifies green, yellow, brown, and soil.",
                "formula": "ExG = 2*G - R - B; VARI = (G - R) / (G + R - B + eps).",
                "measured": f"Green: {fmt(cls.get('green_pct', s1.get('green_pct')), 1)}% · Yellow: {fmt(cls.get('yellow_pct'), 1)}% · Brown: {fmt(cls.get('brown_pct'), 1)}% · Soil: {fmt(cls.get('soil_pct'), 1)}%",
            },
            {
                "title": "4. Weak-Area Clustering",
                "what": "Aggregates pixels into 2 m × 2 m cells, finds cells significantly below crop median green %, and groups connected cells into ranked areas.",
                "formula": "poor_cell = green < median - mad_k * MAD AND green < green_floor_pct (STARTING VALUES).",
                "measured": f"Weak areas: {s1.get('poor_area_count', 0)} · Total weak area: {fmt(s1.get('poor_area_total_m2'), 2)} m² ({fmt(s1.get('poor_area_share_pct'), 2)}% of crop)",
            },
            {
                "title": "5. Stage 2 Close-up Spot Candidates",
                "what": "Scans close-up leaf photos for dark/brown lesion-like spot candidates and estimates visible affected share.",
                "formula": "HSV dark/brown lesion mask + connected-component filtering; possible pattern only, not a lab diagnosis.",
                "measured": f"Close-ups: {s2.get('closeup_count', 0)} · With spots: {s2.get('closeups_with_spots', 0)} · Total candidates: {s2.get('total_spots', 0)}",
            },
            {
                "title": "6. Weather, Soil & Change Context",
                "what": "Combines gridded Open-Meteo weather/ET0 balance, confirmed Soil Health Card baseline, and previous scan change from local.db.",
                "formula": "Water balance = rain - ET0; humid hours = count(RH >= threshold); change = zone delta minus whole-crop delta.",
                "measured": f"Weather: {weather.get('label', 'unknown')} · Causes evaluated: {len(causes.get('causes') or [])}",
            },
            {
                "title": "7. Priority Fusion & Walk-through Map",
                "what": "Fuses anomaly, change, weather risk, growth stage, neighbour alert, and recency into zone triage bands (escalate / review / monitor).",
                "formula": "priority = clamp01(sum(weight_i * component_i)); outputs ranked walk-through targets.",
                "measured": f"Top zones: {top_z_txt} · Run status: {run.get('status', 'unknown')}",
            },
        ]
    }
    ai_json_str = _json.dumps(ai_payload, ensure_ascii=False).replace("</", "<\\/")
    parts.append(f'<script type="application/json" id="aisim-pipeline-data">{ai_json_str}</script>')
    return section("10d", "ai-sim", "AI Process Graph", "".join(parts))


def flight_plan_html(flight_plan: Optional[Dict[str, Any]]) -> str:
    """Section: Smart battery flight plan (estimate only)."""
    fp = flight_plan or {}
    flights = fp.get("flights") or []
    pending = fp.get("pending_spots") or []
    assump = fp.get("assumptions") or {}
    parts: List[str] = [
        f'<div class="flag warn"><b>Estimate only — not flown or tested.</b> {esc(fp.get("warning", "Usable flight time is an unmeasured ESTIMATE until timed with the real payload."))}</div>',
        '<p class="small">Assumptions (STARTING VALUES / ESTIMATES): '
        f'usable flight time <b>{esc(assump.get("usable_flight_minutes", 4.5))} min</b> (ESTIMATE), '
        f'cruise speed {esc(assump.get("cruise_speed_mps", 4.0))} m/s, '
        f'hover/spot {esc(assump.get("hover_seconds_per_spot", 18.0))} s, '
        f'return reserve {fmt(float(assump.get("return_reserve_pct", 0.30)) * 100.0, 0)}%, '
        f'batteries {esc(assump.get("num_batteries", 2))}.</p>',
    ]
    if flights:
        rows = [
            [
                f'Battery {esc(fl.get("battery"))}',
                ", ".join(f'{sp.get("area_id")} ({sp.get("zone_id")})' for sp in (fl.get("spots") or [])) or "none",
                f'{fmt(fl.get("travel_distance_m"), 1)} m',
                f'{fmt(fl.get("estimated_time_s"), 1)} s / {fmt(fl.get("budget_s"), 1)} s',
                f'{fmt(fl.get("margin_s"), 1)} s',
            ]
            for fl in flights
        ]
        parts.append(table(["Flight", "Spot order", "Distance", "Est. time / Budget", "Reserve margin"], rows))
    else:
        parts.append('<p class="small">No inspection spots scheduled.</p>')
    if pending:
        parts.append('<p class="small"><b>Pending for next flight:</b> ' + esc(", ".join(f'{p.get("area_id")} ({p.get("zone_id")})' for p in pending)) + "</p>")
    parts.append('<p class="tiny muted">Exports: <code>flight_plan.csv</code> and <code>flight_plan.waypoints</code> (marked NOT FLOWN OR TESTED). The planner never controls a drone.</p>')
    return section("08b", "flight-plan", "Flight plan (estimate)", "".join(parts), badge("ESTIMATE", "warn"))


def audit_and_sync_html(audit_data: Optional[Dict[str, Any]], sync_status: Optional[Dict[str, Any]]) -> str:
    """Sections: Tamper-evident audit trail & offline sync queue status."""
    aud = audit_data or {}
    chain = aud.get("chain") or {}
    events = aud.get("events") or []
    intact = bool(chain.get("intact", True))
    chain_lbl = chain.get("status_label") or ("chain intact" if intact else "broken")
    parts: List[str] = [
        f'<p class="lead">Audit hash chain: {badge(esc(chain_lbl), "ok" if intact else "bad")} · '
        f'{esc(chain.get("total_events", len(events)))} event(s) · '
        '<a href="audit.json" download="audit.json">Download audit.json</a></p>',
        '<p class="small">Local actor names and roles are self-declared until cloud backend login binds events to real user IDs.</p>',
    ]
    if events:
        erows = [
            [
                esc(str(e.get("ts", ""))[:19]).replace("T", " "),
                f'{esc(e.get("actor_name"))} ({esc(e.get("actor_role"))})',
                esc(e.get("action")),
                f'{esc(e.get("entity"))}:{esc(e.get("entity_id"))}',
                f'<code>{esc(str(e.get("hash", ""))[:12])}…</code>',
            ]
            for e in events[-20:]
        ]
        parts.append(table(["Time (UTC)", "Actor", "Action", "Entity", "Hash"], erows))

    ss = sync_status or {}
    parts.append("<h3>Offline sync queue status</h3>")
    parts.append(
        '<div class="grid cols-4">'
        + stat("Pending", esc(ss.get("pending", 0)), "queued in outbox")
        + stat("Sent", esc(ss.get("sent", 0)), "acknowledged")
        + stat("Failed", esc(ss.get("failed", 0)), "waiting backoff")
        + stat("Backend endpoint", "Not connected yet", "tested against local test double")
        + "</div>"
    )
    return section("10e", "audit-sync", "Audit trail & sync status", "".join(parts), badge("HASH-CHAINED", "ok" if intact else "bad"))


def appendix_business_html() -> str:
    """Appendix: What-if business model (assumptions), moved out of the main AI section."""
    parts: List[str] = [
        '<p class="lead">Interactive 12-month what-if simulation. Every number below is an unvalidated assumption, not a measured field outcome.</p>',
        '<div id="aisim-controls" class="fusion-whatif"></div>',
        '<div id="aisim-kpis" class="grid cols-4" style="margin-top:12px"></div>',
        '<div id="aisim-charts" class="grid cols-2" style="margin-top:12px"></div>',
        '<div class="flag warn" style="margin-top:10px"><b>Every assumption listed:</b> '
        '<ul>'
        '<li>Same seeded conditions compare Traditional manual scouting vs AgriVyaan drone scan + targeted operator verification.</li>'
        '<li>Scouting cadence, missed-detection rate, and treatment timing are illustrative what-if sliders, not field trials.</li>'
        '<li>Battery capacity limit uses the unmeasured ESTIMATE until real payload flight time is timed.</li>'
        '<li>Operational cost, crop value, and savings figures are unverified estimates for planning only; no yield or profit is claimed for this survey.</li>'
        '</ul></div>',
    ]
    return section("A1", "appendix-business", "Appendix: What-if business model (assumptions)", "".join(parts), badge("ASSUMPTIONS ONLY", "warn"))


# ---------------------------------------------------------------------------
# models and real metrics
# ---------------------------------------------------------------------------
def _metric_rows(data: Any, prefix: str = "") -> List[List[str]]:
    rows: List[List[str]] = []
    if isinstance(data, dict):
        for k, v in data.items():
            key = f"{prefix}{k}"
            if isinstance(v, dict):
                if all(not isinstance(x, (dict, list)) for x in v.values()) and v:
                    rows.append([esc(key), esc("; ".join(f"{a}: {b}" for a, b in v.items()))])
                else:
                    rows.append([esc(key), esc("{…}")])
                    rows.extend(_metric_rows(v, key + "."))
            elif isinstance(v, list):
                if all(not isinstance(x, (dict, list)) for x in v):
                    rows.append([esc(key), esc("; ".join(str(x) for x in v))])
                else:
                    rows.append([esc(key), esc(f"{len(v)} item(s)")])
                    for i, item in enumerate(v[:40]):
                        rows.extend(_metric_rows(item, f"{key}[{i}]."))
            else:
                rows.append([esc(key), esc(v)])
    elif isinstance(data, list):
        for i, item in enumerate(data[:40]):
            rows.extend(_metric_rows(item, f"{prefix}[{i}]."))
    return rows


def models_html(models: List[Dict[str, Any]], existing_metrics: List[Dict[str, Any]], new_metrics: List[Dict[str, Any]], ml_note: str = "") -> str:
    parts: List[str] = []
    parts.append(f'<p class="lead">A model runs only when its <code>enabled</code> flag is true, its weights file exists and its metrics file exists with '
                 f'<code>trained: true</code>. On this survey no model is treated as validated. {esc(NO_ACCURACY)}</p>')
    rows = []
    for m in models:
        rows.append([f'<b>{esc(m.get("name"))}</b>', esc(m.get("kind", "")), esc(", ".join(m.get("classes") or [])),
                     badge("enabled" if m.get("enabled") else "disabled", "ok" if m.get("enabled") else "warn"),
                     esc(m.get("reason", "")), f'<code>{esc(m.get("path", ""))}</code><div class="tiny">{esc(m.get("metrics_path", ""))}</div>'])
    parts.append("<h3>Model registry (models/registry.json)</h3>")
    parts.append(table(["Model", "Kind", "Classes", "State", "Why", "Weights / metrics files"], rows))
    parts.append("<h3>Real measured metrics already in backend/ml/metrics (read only, not edited by the engine)</h3>")
    parts.append('<p class="small">These files are dataset and pipeline checks from earlier work. They are reported as recorded, with wording normalised where a key '
                 'contained a non-neutral word. They are not accuracy figures for a trained classifier and they are not accuracy on this survey.</p>')
    for item in existing_metrics:
        parts.append(f'<h4><code>{esc(item.get("file"))}</code></h4>')
        parts.append(table(["Field", "Recorded value"], _metric_rows(item.get("data"))))
    if new_metrics:
        parts.append("<h3>Model metrics written by the training module (backend/ml/metrics)</h3>")
        for item in new_metrics:
            parts.append(f'<h4><code>{esc(item.get("file"))}</code></h4>')
            parts.append(table(["Field", "Recorded value"], _metric_rows(item.get("data"))))
    else:
        parts.append('<p class="small">No model metrics file with trained=true exists yet, so every model stays disabled. Training commands are documented in '
                     '<code>engine/ml/README.md</code> and <code>engine/README.md</code>; training needs optional packages that are not installed in the base engine environment.</p>')
    if ml_note:
        parts.append(f'<p class="small">{esc(ml_note)}</p>')
    return section("11", "models", "Models and real metrics", "".join(parts))


# ---------------------------------------------------------------------------
# data sources, hashes, unknowns, limitations
# ---------------------------------------------------------------------------
def sources_html(run: Dict[str, Any], health: Dict[str, Any], weather: Dict[str, Any], stage1: Dict[str, Any],
                 stage2: Dict[str, Any], change: Dict[str, Any], guide: Optional[Dict[str, Any]] = None) -> str:
    parts: List[str] = []
    inputs = run.get("inputs") or []
    rows = []
    for i in inputs:
        rows.append([f'<code>{esc(i.get("file", ""))}</code>', esc(i.get("role", "")), badge("origin: " + str(i.get("origin", "")), "info"),
                     esc(i.get("origin_plain", "")), esc(i.get("bytes", "")), f'<code class="tiny">{esc(i.get("sha256", ""))}</code>'])
    parts.append("<h3>Inputs used in this run</h3>")
    parts.append(table(["File", "Role", "Origin", "Where it comes from", "Bytes", "SHA-256"], rows, num_cols=(4,)))
    parts.append('<div class="grid cols-3" style="margin-top:8px">')
    parts.append(f'<div class="stat"><div class="k">Captured</div><div class="s">Survey photos and KML boundary, captured on site. Origin: captured.</div></div>')
    parts.append(f'<div class="stat"><div class="k">Fetched</div><div class="s">Weather data, fetched online from Open-Meteo.com grid models and cached locally. Origin: fetched. '
                 f'{esc(weather.get("attribution", "Weather data by Open-Meteo.com"))}.</div></div>')
    parts.append('<div class="stat"><div class="k">Entered</div><div class="s">Earlier scans, watering log, crop notes, crop details and the Soil Health Card: values entered by the operator. Origin: entered.</div></div>')
    parts.append("</div>")
    guide = guide or {}
    if guide.get("target_source_mode") == "entered":
        parts.append('<p class="small"><b>Walk-through places:</b> chosen by the operator (guide_targets.json). Origin: entered.</p>')
    elif guide.get("targets"):
        parts.append('<p class="small"><b>Walk-through places:</b> selected from this run\'s measured areas and close-up evidence. Origin: engine output.</p>')
    parts.append("<h3>Hashes</h3>")
    parts.append('<p class="small">SHA-256 of every input file, every output file in this run folder and the configuration used is stored in <code>manifest.json</code> '
                 '(<code>config_used.json</code> is the configuration snapshot; its hash is recorded there too). Input origin and plain wording are stored in <code>run.json</code>.</p>')
    parts.append("<h3>Unknowns</h3><ul class=\"clean\">")
    unk = list(health.get("unknowns") or [])
    for u in unk:
        parts.append(f"<li>{esc(u)}</li>")
    parts.append("</ul>")
    lim: List[str] = []
    lim.extend(stage1.get("limitations") or [])
    lim.extend(stage2.get("limitations") or [])
    lim.extend(run.get("limitations") or [])
    parts.append("<h3>Data architecture (three layers)</h3>")
    parts.append(
        '<div class="grid cols-3">'
        '<div class="stat"><div class="k">1. Local Engine (Offline)</div><div class="s">SQLite <code>store/local.db</code> (mirrored + verifications, audit_events, outbox, file_map) and <code>outputs/&lt;run_id&gt;/</code>.</div></div>'
        '<div class="stat"><div class="k">2. Cloud Postgres (Shared truth)</div><div class="s">Mirrored tables (crops, scans, findings, crop_memory, soil_health, reports) synced idempotently via UUIDs.</div></div>'
        '<div class="stat"><div class="k">3. Cloud Storage (Private buckets)</div><div class="s"><code>scan-images</code>, <code>proofs</code>, <code>soil-cards</code>, <code>report-files</code>, <code>models</code> at <code>&lt;user_id&gt;/&lt;crop_id&gt;/&lt;scan_id&gt;/&lt;file&gt;</code>.</div></div>'
        '</div>'
    )
    parts.append("<h3>Limitations</h3><ul class=\"clean\">")
    for x in lim:
        parts.append(f"<li>{esc(x)}</li>")
    parts.append("</ul>")
    parts.append(f'<p class="small"><b>{esc(DISCLAIMER)}</b> <b>{esc(NO_ACCURACY)}</b> Nothing in this report confirms a disease. '
                 'Cause rules, blight-weather rules, growth-stage rules, water-advice thresholds and every other threshold are STARTING VALUES and need review by an agronomist or KVK. '
                 'The engine gives no pesticide dose or brand, no yield figure and no harvest-window estimate.</p>')
    return section("12", "sources", "Data sources, hashes, unknowns and limitations", "".join(parts))

def guide_html(guide: Dict[str, Any], ground_meta: Optional[Dict[str, Any]]) -> str:
    guide = guide or {}
    targets = guide.get("targets") or []
    counts = guide.get("target_counts") or {}
    ground = guide.get("ground") or ground_meta or {}
    notes = guide.get("notes") or []
    # embed JSON safely
    import json, html
    def safe_json(obj):
        s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        return s.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    payload = {
        "schema": guide.get("schema"),
        "ground": {
            "image": (ground.get("image") or "ground.png"),
            "image_path": (ground.get("image_path") or "ground.png"),
            "data_uri": ground.get("data_uri"),
            "width_px": ground.get("width_px"),
            "height_px": ground.get("height_px"),
            "px_per_m": ground.get("px_per_m"),
            "origin_x_m": ground.get("origin_x_m"),
            "origin_y_m": ground.get("origin_y_m"),
            "extent_m": ground.get("extent_m"),
            "polygon_frame_m": ground.get("polygon_frame_m") or ((guide.get("frame") or {}).get("polygon_frame_m") or []),
            "georef_mode": ground.get("georef_mode"),
            "position_error_m": ground.get("position_error_m"),
            "is_approximate": ground.get("is_approximate"),
        },
        "frame": guide.get("frame") or {},
        "categories": guide.get("categories") or [],
        "config": guide.get("config") or {},
        "targets": targets,
        "target_counts": counts,
        "position_error_m": guide.get("position_error_m"),
        "cells_3d": guide.get("cells_3d") or [],
        "notes": notes,
    }
    data_json = safe_json(payload)
    # chips
    chips = []
    for k, label in [("water_needed","Water Needed"),("pest_damaged","Pest Damaged"),("healthy","Healthy"),("weak_growth","Weak Growth")]:
        n = int(counts.get(k) or 0)
        chips.append(f'<span class="badge {"ok" if k=="healthy" else "warn" if n else "info"}">{esc(label)}: {n}</span>')
    chips_html = '<div class="chips" style="margin-bottom:8px">' + "".join(chips) + '</div>'
    foot = (
        '<p class="small" style="margin-top:8px">'
        'Ground image is the real survey photo. Plants in the 3D view are drawn from measured green cover and are illustrative, not individual real plants. '
        'Elevation is not measured, the ground is flat. The watering click is an on-screen checklist tick only (not actual irrigation verification). It does not control any equipment.'
        '</p>'
    )
    body = chips_html + '<div class="guide-wrap"><div id="guide-root"></div></div>' + foot
    body += '<script type="application/json" id="guide-data">' + data_json + '</script>'
    return section("5b", "guide", "Walk-through map", body, badge("interactive", "info"))
