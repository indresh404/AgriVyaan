"""Weather fetching and derived indicators (Open-Meteo).

Online use only: ``fetch_online`` is called by the separate ``fetch-online``
command. ``analyze`` calls ``build_weather_context``, which reads the local
cache and never opens a network connection. With no cache entry the weather
is ``unknown`` and all weather-based rules are skipped.

Variable names follow the Open-Meteo forecast and archive APIs as checked on
2026-12-24 (see config.yaml): forecast uses soil_temperature_0cm and
soil_moisture_0_to_1cm, archive uses soil_temperature_0_to_7cm and
soil_moisture_0_to_7cm. TO VERIFY against the live API and local review.

All thresholds are STARTING VALUES from config.yaml. Nothing here is a
diagnosis, and no water amount is given in litres.
"""
from __future__ import annotations

import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

import httpx

from engine.core.util import (
    app_import,
    now_iso,
    now_utc,
    parse_date,
    parse_iso,
    read_json,
    rnd,
    write_json,
)
from engine.online.network import offline_only

KINDS = ("forecast", "archive")


# ---------------------------------------------------------------------------
# cache
# ---------------------------------------------------------------------------
def grid_key(cfg, lat: float, lon: float) -> Tuple[str, float, float]:
    """~1 km grid key: latitude/longitude rounded to 2 decimals."""
    digits = int(cfg.get("weather.grid_decimals", 2))
    glat, glon = round(float(lat), digits), round(float(lon), digits)
    return f"{glat:.{digits}f}_{glon:.{digits}f}", glat, glon


def cache_path(cfg, kind: str, grid: str) -> Path:
    return cfg.cache_dir / f"weather_{kind}_{grid}.json"


def cache_entry_key(kind: str, grid: str) -> str:
    return f"{kind}:{grid}"


def read_cached(cfg, lat: float, lon: float, kind: str) -> Optional[Dict[str, Any]]:
    grid, _glat, _glon = grid_key(cfg, lat, lon)
    entry = read_json(cache_path(cfg, kind, grid), None)
    if not isinstance(entry, dict) or not isinstance(entry.get("payload"), dict):
        return None
    return entry


def save_cached(cfg, entry: Dict[str, Any], *, to_db: bool = True) -> Path:
    path = cache_path(cfg, entry["kind"], entry["grid_key"])
    write_json(path, entry)
    if to_db:
        try:
            from engine.store import local_db

            conn = local_db.connect(cfg.db_path)
            local_db.weather_cache_put(conn, {
                "cache_key": entry["cache_key"],
                "grid_key": entry["grid_key"],
                "lat": entry["lat"],
                "lon": entry["lon"],
                "kind": entry["kind"],
                "fetched_at": entry["fetched_at"],
                "source": entry.get("source"),
                "payload": entry["payload"],
                "origin": "fetched",
            })
            conn.close()
        except Exception:
            # The file cache is the source of truth for analyze; the table is a mirror.
            pass
    return path


# ---------------------------------------------------------------------------
# online fetch (separate step)
# ---------------------------------------------------------------------------
def _get_json(url: str, params: Dict[str, Any], *, timeout_s: float, retries: int, backoff_s: float) -> Dict[str, Any]:
    last_exc: Optional[BaseException] = None
    attempts = max(1, int(retries) + 1)
    for attempt in range(attempts):
        try:
            with httpx.Client(timeout=float(timeout_s), follow_redirects=True) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                data = resp.json()
                if not isinstance(data, dict):
                    raise ValueError("unexpected response shape")
                if data.get("error"):
                    raise RuntimeError(str(data.get("reason") or "API error"))
                return data
        except Exception as exc:  # noqa: BLE001 - recorded, retried, never printed with secrets
            last_exc = exc
            if attempt + 1 < attempts:
                time.sleep(max(0.0, float(backoff_s)) * (attempt + 1))
    raise RuntimeError(f"{type(last_exc).__name__}: {last_exc}")


def forecast_params(cfg, lat: float, lon: float) -> Dict[str, Any]:
    return {
        "latitude": lat,
        "longitude": lon,
        "hourly": str(cfg.get("weather.forecast_hourly")),
        "past_days": int(cfg.get("weather.forecast_past_days", 7)),
        "forecast_days": int(cfg.get("weather.forecast_days", 7)),
        "timezone": "GMT",
    }


def archive_params(cfg, lat: float, lon: float, anchor_date: str) -> Dict[str, Any]:
    anchor = parse_date(anchor_date) or now_utc().date()
    start = anchor - timedelta(days=int(cfg.get("weather.archive_days_before", 7)))
    end = anchor + timedelta(days=int(cfg.get("weather.archive_days_after", 0)))
    return {
        "latitude": lat,
        "longitude": lon,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "hourly": str(cfg.get("weather.archive_hourly")),
        "timezone": "GMT",
    }


def fetch_online(
    cfg,
    lat: float,
    lon: float,
    anchor_date: Any,
    *,
    now: Optional[datetime] = None,
    kinds: Iterable[str] = KINDS,
) -> Dict[str, Any]:
    """Fetch forecast and archive weather, write the local cache. Never raises."""
    now = now or now_utc()
    fetched_at = now.replace(microsecond=0).isoformat()
    grid, glat, glon = grid_key(cfg, lat, lon)
    report: Dict[str, Any] = {
        "status": "ok",
        "grid_key": grid,
        "requested_lat_lon": [round(float(lat), 6), round(float(lon), 6)],
        "requested_at": fetched_at,
        "kinds": {},
        "attribution": str(cfg.get("weather.attribution", "Weather data by Open-Meteo.com")),
        "origin": "fetched",
    }
    if offline_only(cfg):
        report["status"] = "offline"
        report["detail"] = "OFFLINE_ONLY is set; nothing was fetched"
        return report

    timeout_s = float(cfg.get("network.request_timeout_s", 20.0))
    retries = int(cfg.get("network.retries", 3))
    backoff_s = float(cfg.get("network.retry_backoff_s", 1.5))
    anchor_text = anchor_date.isoformat() if isinstance(anchor_date, (date, datetime)) else str(anchor_date)

    for kind in kinds:
        try:
            if kind == "forecast":
                url = str(cfg.get("weather.forecast_base", "https://api.open-meteo.com/v1/forecast"))
                params = forecast_params(cfg, float(lat), float(lon))
            elif kind == "archive":
                base = str(cfg.get("weather.archive_base", "https://archive-api.open-meteo.com")).rstrip("/")
                url = base + "/v1/archive"
                params = archive_params(cfg, float(lat), float(lon), anchor_text)
            else:
                raise ValueError(f"unknown weather kind {kind}")
            payload = _get_json(url, params, timeout_s=timeout_s, retries=retries, backoff_s=backoff_s)
            entry = {
                "cache_key": cache_entry_key(kind, grid),
                "grid_key": grid,
                "lat": glat,
                "lon": glon,
                "kind": kind,
                "fetched_at": fetched_at,
                "source": url,
                "source_name": "Open-Meteo.com",
                "attribution": report["attribution"],
                "origin": "fetched",
                "request": {"lat": round(float(lat), 6), "lon": round(float(lon), 6), "params": params},
                "payload": payload,
            }
            path = save_cached(cfg, entry)
            report["kinds"][kind] = {
                "status": "ok",
                "cache_file": path.name,
                "fetched_at": fetched_at,
                "hours": len((payload.get("hourly") or {}).get("time") or []),
            }
        except Exception as exc:  # noqa: BLE001
            report["kinds"][kind] = {
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
                "fetched_at": None,
            }
    states = [v["status"] for v in report["kinds"].values()]
    if all(s == "ok" for s in states):
        report["status"] = "ok"
    elif any(s == "ok" for s in states):
        report["status"] = "partial"
    else:
        report["status"] = "unavailable"
    return report


# ---------------------------------------------------------------------------
# payload helpers
# ---------------------------------------------------------------------------
def hourly(payload: Optional[Dict[str, Any]]) -> Dict[str, List[Any]]:
    if not isinstance(payload, dict):
        return {}
    h = payload.get("hourly") or {}
    return h if isinstance(h, dict) else {}


def _times(payload: Optional[Dict[str, Any]]) -> List[datetime]:
    out: List[datetime] = []
    for t in hourly(payload).get("time") or []:
        dt = parse_iso(t)
        if dt is not None:
            out.append(dt)
    return out


def _first_col(payload: Optional[Dict[str, Any]], names: Iterable[str]) -> List[Any]:
    h = hourly(payload)
    for n in names:
        if n in h and isinstance(h[n], list):
            return h[n]
    return []


def _col(payload, *names: str) -> List[Any]:
    return _first_col(payload, names)


def _numeric(values: Iterable[Any]) -> List[float]:
    out = []
    for v in values:
        if v is None:
            continue
        try:
            out.append(float(v))
        except (TypeError, ValueError):
            continue
    return out


def _mean(values: Iterable[Any]) -> Optional[float]:
    vals = _numeric(values)
    return round(sum(vals) / len(vals), 3) if vals else None


def _sum(values: Iterable[Any]) -> float:
    return round(sum(_numeric(values)), 3)


def _last_valid(values: List[Any]) -> Optional[float]:
    for v in reversed(values):
        if v is not None:
            try:
                return float(v)
            except (TypeError, ValueError):
                continue
    return None


def _window_indices(times: List[datetime], start: datetime, end: datetime, *, inclusive_start: bool = False) -> List[int]:
    out = []
    for i, t in enumerate(times):
        if (t >= start if inclusive_start else t > start) and t <= end:
            out.append(i)
    return out


def _aligned(payload: Optional[Dict[str, Any]], name: str) -> Tuple[List[datetime], List[Any]]:
    times = _times(payload)
    col = _col(payload, name)
    n = min(len(times), len(col)) if col else 0
    return times[:n], col[:n]


# ---------------------------------------------------------------------------
# derived indicators (pure functions)
# ---------------------------------------------------------------------------
def humid_hours(payload: Optional[Dict[str, Any]], *, rh_pct: float = 90.0, window_hours: int = 72,
                now: Optional[datetime] = None) -> Optional[int]:
    times, col = _aligned(payload, "relative_humidity_2m")
    if not times:
        return None
    end = now or times[-1]
    start = end - timedelta(hours=int(window_hours))
    idx = [i for i in _window_indices(times, start, end) if i < len(col)]
    return int(sum(1 for i in idx if col[i] is not None and float(col[i]) >= float(rh_pct)))


def window_sum(payload: Optional[Dict[str, Any]], name: str, *, days: float, now: Optional[datetime] = None) -> Optional[float]:
    times, col = _aligned(payload, name)
    if not times:
        return None
    end = now or times[-1]
    start = end - timedelta(days=float(days))
    idx = [i for i in _window_indices(times, start, end) if i < len(col)]
    if not idx:
        return None
    return _sum(col[i] for i in idx)


def daily_rain(payload: Optional[Dict[str, Any]]) -> Dict[date, float]:
    times, col = _aligned(payload, "precipitation")
    out: Dict[date, float] = {}
    for t, v in zip(times, col):
        if v is None:
            continue
        out[t.date()] = out.get(t.date(), 0.0) + float(v)
    return out


def dry_spell_days(payload: Optional[Dict[str, Any]], *, min_rain_mm: float = 1.0, max_days: int = 7,
                   now: Optional[datetime] = None) -> Optional[int]:
    """Consecutive days ending at the latest day (or today) with rain below the limit."""
    if not hourly(payload):
        return None
    totals = daily_rain(payload)
    if not totals:
        return None
    end_day = (now.date() if now else max(totals))
    count = 0
    day = end_day
    for _ in range(int(max_days)):
        if totals.get(day, 0.0) < float(min_rain_mm):
            count += 1
            day = day - timedelta(days=1)
        else:
            break
    return count


def rain_7d(payload: Optional[Dict[str, Any]], *, days: int = 7, now: Optional[datetime] = None) -> Optional[float]:
    return window_sum(payload, "precipitation", days=days, now=now)


def forecast_window(payload: Optional[Dict[str, Any]], name: str, *, days: float, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Sum/min/max of one variable over the next ``days`` (hours after now)."""
    times, col = _aligned(payload, name)
    if not times:
        return {"sum": None, "min": None, "max": None, "hours": 0}
    base = now or times[-1]
    end = base + timedelta(days=float(days))
    idx = [i for i in _window_indices(times, base, end) if i < len(col)]
    vals = _numeric(col[i] for i in idx)
    if not vals:
        return {"sum": None, "min": None, "max": None, "hours": 0}
    return {"sum": round(sum(vals), 3), "min": round(min(vals), 3), "max": round(max(vals), 3), "hours": len(vals)}


def frost_heat_flags(payload: Optional[Dict[str, Any]], *, frost_c: float = 2.0, heat_c: float = 35.0,
                     days: float = 7, now: Optional[datetime] = None) -> Dict[str, Any]:
    times, temp = _aligned(payload, "temperature_2m")
    if not times:
        return {"frost": None, "heat": None, "min_c": None, "max_c": None, "frost_days": None, "heat_days": None}
    base = now or times[-1]
    end = base + timedelta(days=float(days))
    idx = [i for i in _window_indices(times, base, end) if i < len(temp) and temp[i] is not None]
    frost_days, heat_days = set(), set()
    vals = []
    for i in idx:
        v = float(temp[i])
        vals.append(v)
        if v <= float(frost_c):
            frost_days.add(times[i].date())
        if v >= float(heat_c):
            heat_days.add(times[i].date())
    return {
        "frost": bool(frost_days),
        "heat": bool(heat_days),
        "min_c": round(min(vals), 2) if vals else None,
        "max_c": round(max(vals), 2) if vals else None,
        "frost_days": len(frost_days),
        "heat_days": len(heat_days),
    }


def soil_moisture_label(value: Optional[float], cfg) -> str:
    if value is None:
        return "unknown"
    dry = float(cfg.get("weather.water.soil_moisture_dry_below", 0.15))
    wet = float(cfg.get("weather.water.soil_moisture_wet_above", 0.35))
    v = float(value)
    if v < dry:
        return "likely dry"
    if v > wet:
        return "likely wet"
    return "ok"


def soil_snapshot(payload: Optional[Dict[str, Any]], now: Optional[datetime] = None) -> Dict[str, Optional[float]]:
    """Latest 24 h mean topsoil moisture and soil temperature (forecast or archive names)."""
    times = _times(payload)
    end = now or (times[-1] if times else None)
    out: Dict[str, Optional[float]] = {"soil_moisture": None, "soil_temperature_c": None}
    if not times or end is None:
        return out
    start = end - timedelta(hours=24)
    idx = set(_window_indices(times, start, end, inclusive_start=True))
    if not idx:
        idx = set(range(max(0, len(times) - 24), len(times)))
    for key, names in (
        ("soil_moisture", ("soil_moisture_0_to_1cm", "soil_moisture_0_to_7cm")),
        ("soil_temperature_c", ("soil_temperature_0cm", "soil_temperature_0_to_7cm")),
    ):
        col = _col(payload, *names)
        vals = _numeric(col[i] if i < len(col) else None for i in sorted(idx))
        out[key] = round(sum(vals) / len(vals), 4) if vals else None
    return out


def water_balance(payloads: Iterable[Optional[Dict[str, Any]]], since: datetime, until: datetime) -> Dict[str, Any]:
    """Rain minus reference evapotranspiration between two times, merging payloads without double count."""
    merged: Dict[datetime, Dict[str, float]] = {}
    for payload in payloads:
        if not payload:
            continue
        times, rain = _aligned(payload, "precipitation")
        _, et0 = _aligned(payload, "et0_fao_evapotranspiration")
        times_e, _ = _aligned(payload, "et0_fao_evapotranspiration")
        for i, t in enumerate(times):
            if not (since < t <= until):
                continue
            bucket = merged.setdefault(t, {"rain": 0.0, "et0": 0.0, "has_rain": 0.0, "has_et0": 0.0})
            if i < len(rain) and rain[i] is not None:
                bucket["rain"] = float(rain[i])
                bucket["has_rain"] = 1.0
        for i, t in enumerate(times_e):
            if not (since < t <= until):
                continue
            if i < len(et0) and et0[i] is not None:
                bucket = merged.setdefault(t, {"rain": 0.0, "et0": 0.0, "has_rain": 0.0, "has_et0": 0.0})
                bucket["et0"] = float(et0[i])
                bucket["has_et0"] = 1.0
    if not merged:
        return {"rain_mm": None, "et0_mm": None, "balance_mm": None, "hours": 0}
    rain_total = sum(v["rain"] for v in merged.values() if v["has_rain"])
    et0_total = sum(v["et0"] for v in merged.values() if v["has_et0"])
    return {
        "rain_mm": round(rain_total, 2),
        "et0_mm": round(et0_total, 2),
        "balance_mm": round(rain_total - et0_total, 2),
        "hours": len(merged),
    }


def water_advice(
    cfg,
    *,
    balance_mm: Optional[float],
    soil_moisture: Optional[float],
    forecast_rain_3d_mm: Optional[float],
    last_watering_date: Optional[str] = None,
    reference_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Deterministic water advice card: Water now / Wait / Enough. No amounts."""
    w = cfg.get("weather.water", {})
    dry_below = float(w.get("balance_dry_below_mm", -8.0))
    wet_above = float(w.get("balance_wet_above_mm", 10.0))
    skip_mm = float(w.get("forecast_rain_skip_mm", 5.0))
    m_dry = float(w.get("soil_moisture_dry_below", 0.15))
    m_wet = float(w.get("soil_moisture_wet_above", 0.35))
    label = soil_moisture_label(soil_moisture, cfg)
    thresholds = {
        "balance_dry_below_mm": dry_below,
        "balance_wet_above_mm": wet_above,
        "forecast_rain_skip_mm": skip_mm,
        "soil_moisture_dry_below": m_dry,
        "soil_moisture_wet_above": m_wet,
        "status": "STARTING VALUES, not reviewed by an agronomist",
    }
    if balance_mm is None and soil_moisture is None and forecast_rain_3d_mm is None:
        return {
            "action": "unknown",
            "label": "water advice unavailable",
            "reason": "No cached weather data. Run fetch-online first; weather rules were skipped.",
            "rules_skipped": True,
            "soil_moisture_label": label,
            "thresholds": thresholds,
            "inputs": {"balance_mm": None, "soil_moisture": None, "forecast_rain_3d_mm": None,
                       "last_watering_date": last_watering_date, "reference_date": reference_date},
            "note": "General advice only; no water amount is given.",
        }
    inputs = {
        "balance_mm": balance_mm,
        "soil_moisture": soil_moisture,
        "soil_moisture_label": label,
        "forecast_rain_3d_mm": forecast_rain_3d_mm,
        "last_watering_date": last_watering_date,
        "reference_date": reference_date,
    }
    if forecast_rain_3d_mm is not None and forecast_rain_3d_mm >= skip_mm:
        action = "Wait"
        reason = f"Rain of about {forecast_rain_3d_mm:.1f} mm is likely in the next 3 days (>= {skip_mm:.1f} mm). Check again after rain."
    elif balance_mm is not None and balance_mm < dry_below:
        action = "Water now"
        reason = f"Rain minus reference evaporation since the last watering is {balance_mm:.1f} mm (below {dry_below:.1f} mm)."
    elif label == "likely dry":
        action = "Water now"
        reason = f"Topsoil moisture looks likely dry (below {m_dry:.2f} m3/m3 in the gridded data)."
    elif balance_mm is not None and balance_mm > wet_above:
        action = "Enough"
        reason = f"Rain minus reference evaporation is {balance_mm:.1f} mm (above {wet_above:.1f} mm); no water needed now."
    elif label == "likely wet":
        action = "Enough"
        reason = f"Topsoil moisture looks likely wet (above {m_wet:.2f} m3/m3 in the gridded data); no water needed now."
    else:
        action = "Wait"
        reason = f"Water balance is within {dry_below:.1f} to {wet_above:.1f} mm and no heavy rain is likely in the next 3 days."
    return {
        "action": action,
        "label": action,
        "reason": reason,
        "rules_skipped": False,
        "soil_moisture_label": label,
        "thresholds": thresholds,
        "inputs": inputs,
        "rule": (
            f"Wait if forecast rain next 3 days >= {skip_mm} mm; Water now if rain - ET0 since last watering < {dry_below} mm "
            f"or topsoil moisture < {m_dry}; Enough if balance > {wet_above} mm or moisture > {m_wet}; otherwise Wait."
        ),
        "note": "General advice only. It uses gridded weather data and the last watering record, not a soil probe. No water amount is given.",
    }


def blight_risk(cfg, forecast_payload: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Reuse the existing backend rule function for a consistent blight weather risk."""
    if not forecast_payload or not hourly(forecast_payload):
        return None
    # The existing app data file carries a UTF-8 BOM, which the existing loader
    # (plain utf-8 read) rejects. It is left untouched; the same rules live in
    # engine/data/blight_weather_rules.json without a BOM, so point the module's
    # DATA_PATH at the engine copy for this call only.
    engine_rules_path = cfg.data_dir / "blight_weather_rules.json"
    rules = read_json(engine_rules_path, {}) or {}
    try:
        wmod = app_import("app.services.fusion.weather")
        if engine_rules_path.is_file() and hasattr(wmod, "DATA_PATH"):
            wmod.DATA_PATH = engine_rules_path
        res = wmod.compute_weather_risk({"hourly": forecast_payload.get("hourly") or {}})
    except Exception as exc:  # noqa: BLE001
        return {"weather_risk": None, "status": "error", "error": f"{type(exc).__name__}: {exc}", "reviewed": False, "reviewed_label": "unreviewed"}
    reviewed = bool(rules.get("agronomist_reviewed", False))
    out = dict(res)
    out["reviewed"] = reviewed
    out["reviewed_label"] = "reviewed" if reviewed else "unreviewed"
    out["rules_note"] = "STARTING VALUES from data/blight_weather_rules.json; TO VERIFY with an agronomist or KVK."
    out["description"] = {
        "late_blight": (rules.get("late_blight") or {}).get("description"),
        "early_blight": (rules.get("early_blight") or {}).get("description"),
    }
    return out


# ---------------------------------------------------------------------------
# cached context used by analyze (no network)
# ---------------------------------------------------------------------------
def _entry_summary(entry: Optional[Dict[str, Any]], *, now: datetime, ttl_hours: float) -> Optional[Dict[str, Any]]:
    if not entry:
        return None
    fetched = parse_iso(entry.get("fetched_at"))
    age = None if fetched is None else round(max(0.0, (now - fetched).total_seconds() / 3600.0), 3)
    return {
        "kind": entry.get("kind"),
        "grid_key": entry.get("grid_key"),
        "fetched_at": entry.get("fetched_at"),
        "age_hours": age,
        "stale": bool(age is not None and age > float(ttl_hours)),
        "ttl_hours": float(ttl_hours),
        "source": entry.get("source"),
        "source_name": entry.get("source_name", "Open-Meteo.com"),
        "attribution": entry.get("attribution", "Weather data by Open-Meteo.com"),
        "origin": "fetched",
        "cache_file": f"weather_{entry.get('kind')}_{entry.get('grid_key')}.json",
    }


def _chart_series(forecast: Optional[Dict[str, Any]], now: datetime) -> Optional[Dict[str, Any]]:
    if not forecast:
        return None
    times = _times(forecast)
    if not times:
        return None
    start = now - timedelta(days=2)
    keep = [i for i, t in enumerate(times) if start <= t <= times[-1]]
    if not keep:
        keep = list(range(len(times)))
    labels = [times[i].strftime("%m-%d %H:%M") for i in keep]

    def take(*names: str) -> List[Optional[float]]:
        col = _col(forecast, *names)
        out: List[Optional[float]] = []
        for i in keep:
            if i < len(col) and col[i] is not None:
                try:
                    out.append(round(float(col[i]), 3))
                except (TypeError, ValueError):
                    out.append(None)
            else:
                out.append(None)
        return out

    return {
        "time": labels,
        "temperature_c": take("temperature_2m"),
        "humidity_pct": take("relative_humidity_2m"),
        "dew_point_c": take("dew_point_2m"),
        "precipitation_mm": take("precipitation"),
        "soil_moisture": take("soil_moisture_0_to_1cm"),
        "soil_temperature_c": take("soil_temperature_0cm"),
        "et0_mm": take("et0_fao_evapotranspiration"),
        "wind_kmh": take("wind_speed_10m"),
    }


def compute_weather_context(
    cfg,
    *,
    forecast: Optional[Dict[str, Any]],
    archive: Optional[Dict[str, Any]],
    now: Optional[datetime] = None,
    anchor_date: Any = None,
    last_watering_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Pure builder from cached payloads to the weather.json structure."""
    now = now or now_utc()
    ttl = float(cfg.get("weather.cache_ttl_hours", 2.0))
    base = {
        "origin": "fetched" if (forecast or archive) else None,
        "attribution": str(cfg.get("weather.attribution", "Weather data by Open-Meteo.com")),
        "thresholds_status": "STARTING VALUES in config.yaml; rules not reviewed by an agronomist",
        "source": "Open-Meteo.com (gridded weather model data, about 1 km cache grid). Not an on-site measurement.",
        "fetched_at": None,
        "age_hours": None,
        "stale": False,
        "cache": {"forecast": _entry_summary(forecast, now=now, ttl_hours=ttl),
                  "archive": _entry_summary(archive, now=now, ttl_hours=ttl)},
    }
    if not forecast and not archive:
        advice = water_advice(cfg, balance_mm=None, soil_moisture=None, forecast_rain_3d_mm=None,
                              last_watering_date=last_watering_date,
                              reference_date=str(anchor_date) if anchor_date else None)
        return {
            **base,
            "status": "missing",
            "label": "weather unknown",
            "rules_skipped": True,
            "reason": "No cached weather for this crop location. Run fetch-online, then analyze again.",
            "indicators": None,
            "archive_summary": None,
            "soil_moisture": None,
            "soil_temperature_c": None,
            "soil_moisture_label": "unknown",
            "water_advice": advice,
            "blight": None,
            "charts": None,
            "unknowns": ["weather data (not cached)"],
        }

    f_payload = (forecast or {}).get("payload")
    a_payload = (archive or {}).get("payload")
    weather_cfg = cfg.section("weather")
    rh_thr = float(weather_cfg.get("humid_rh_pct", 90))
    hum_win = int(weather_cfg.get("humid_window_hours", 72))
    rain_days = int(cfg.get("weather.rain_window_days", 7))
    frost_c = float(cfg.get("weather.frost_temp_c", 2.0))
    heat_c = float(cfg.get("weather.heat_temp_c", 35.0))
    forecast_rain_days = int(cfg.get("weather.forecast_rain_window_days", 3))
    dry_min_days = int(cfg.get("weather.dry_spell_min_days", 3))
    dry_rain = float(cfg.get("weather.dry_spell_rain_mm", 1.0))

    recent_ref = now
    f_times = _times(f_payload)
    ref = now
    if f_times:
        # old caches may end before "now"; clamp the reference hour into the cached range
        ref = min(max(now, f_times[0] + timedelta(hours=1)), f_times[-1])
    indicators: Dict[str, Any] = {}
    if f_payload and f_times:
        indicators["reference_time"] = ref.replace(microsecond=0).isoformat()
        indicators["humid_hours_72h"] = humid_hours(f_payload, rh_pct=rh_thr, window_hours=hum_win, now=ref)
        indicators["rain_7d_mm"] = rain_7d(f_payload, days=rain_days, now=ref)
        indicators["dry_spell_days"] = dry_spell_days(f_payload, min_rain_mm=dry_rain, now=ref)
        fh = frost_heat_flags(f_payload, frost_c=frost_c, heat_c=heat_c, days=7, now=ref)
        indicators["frost_flag"] = fh["frost"]
        indicators["heat_flag"] = fh["heat"]
        indicators["next7_min_c"] = fh["min_c"]
        indicators["next7_max_c"] = fh["max_c"]
        indicators["frost_days_next7"] = fh["frost_days"]
        indicators["heat_days_next7"] = fh["heat_days"]
        fr = forecast_window(f_payload, "precipitation", days=forecast_rain_days, now=ref)
        indicators["forecast_rain_3d_mm"] = fr["sum"]
        indicators["humid_threshold_pct"] = rh_thr
        indicators["humid_window_hours"] = hum_win
        indicators["dry_spell_rule"] = f"consecutive days with rain below {dry_rain} mm"
        soil = soil_snapshot(f_payload, now=ref)
    else:
        indicators = {k: None for k in ("humid_hours_72h", "rain_7d_mm", "dry_spell_days", "frost_flag", "heat_flag",
                                         "next7_min_c", "next7_max_c", "frost_days_next7", "heat_days_next7",
                                         "forecast_rain_3d_mm")}
        soil = {"soil_moisture": None, "soil_temperature_c": None}

    archive_summary = None
    if a_payload and hourly(a_payload):
        archive_summary = {
            "rain_mm": _sum(_col(a_payload, "precipitation")),
            "et0_mm": _sum(_col(a_payload, "et0_fao_evapotranspiration")),
            "mean_temperature_c": _mean(_col(a_payload, "temperature_2m")),
            "mean_humidity_pct": _mean(_col(a_payload, "relative_humidity_2m")),
            "mean_dew_point_c": _mean(_col(a_payload, "dew_point_2m")),
            "max_wind_kmh": round(max(_numeric(_col(a_payload, "wind_speed_10m"))), 2) if _numeric(_col(a_payload, "wind_speed_10m")) else None,
            "soil_temperature_mean_c": _mean(_col(a_payload, "soil_temperature_0_to_7cm", "soil_temperature_0cm")),
            "soil_moisture_mean": _mean(_col(a_payload, "soil_moisture_0_to_7cm", "soil_moisture_0_to_1cm")),
            "mean_et0_mm_per_day": None,
            "hours": len(_times(a_payload)),
        }
        a_times = _times(a_payload)
        if a_times:
            archive_summary["start_date"] = a_times[0].date().isoformat()
            archive_summary["end_date"] = a_times[-1].date().isoformat()
            days = max(1, (a_times[-1] - a_times[0]).total_seconds() / 86400.0)
            archive_summary["mean_et0_mm_per_day"] = round((archive_summary["et0_mm"] or 0.0) / days, 3)

    # water balance window
    since_date = parse_date(last_watering_date) if last_watering_date else None
    anchor_d = parse_date(anchor_date) if anchor_date else now.date()
    if since_date is None:
        since_date = (anchor_d or now.date()) - timedelta(days=rain_days)
    since_dt = datetime(since_date.year, since_date.month, since_date.day, tzinfo=timezone.utc)
    until_dt = ref if f_times else now
    bal = water_balance([a_payload, f_payload], since_dt, until_dt)
    balance_mm = bal["balance_mm"]

    soil_moisture = soil.get("soil_moisture")
    soil_label = soil_moisture_label(soil_moisture, cfg)
    advice = water_advice(
        cfg,
        balance_mm=balance_mm,
        soil_moisture=soil_moisture,
        forecast_rain_3d_mm=indicators.get("forecast_rain_3d_mm"),
        last_watering_date=last_watering_date,
        reference_date=(anchor_d.isoformat() if anchor_d else None),
    )
    advice["balance_window"] = {"since": since_dt.isoformat(), "until": until_dt.isoformat(), **bal}
    blight = blight_risk(cfg, f_payload) if f_payload else None

    latest_fetch = None
    for entry in (forecast, archive):
        if entry and entry.get("fetched_at"):
            if latest_fetch is None or str(entry["fetched_at"]) > str(latest_fetch):
                latest_fetch = entry["fetched_at"]
    age_hours = None
    fetched_dt = parse_iso(latest_fetch)
    if fetched_dt is not None:
        age_hours = round(max(0.0, (now - fetched_dt).total_seconds() / 3600.0), 3)
    status = "ok" if forecast and archive else ("partial" if (forecast or archive) else "missing")
    unknowns: List[str] = []
    if not forecast:
        unknowns.append("forecast weather (not cached)")
    if not archive:
        unknowns.append("archive weather for the survey window (not cached)")

    return {
        **base,
        "status": status,
        "label": "weather cached" if status == "ok" else "weather partly cached",
        "rules_skipped": False,
        "fetched_at": latest_fetch,
        "age_hours": age_hours,
        "stale": bool(age_hours is not None and age_hours > ttl),
        "forecast_fetched_at": ((forecast or {}).get("fetched_at")),
        "archive_fetched_at": ((archive or {}).get("fetched_at")),
        "indicators": indicators,
        "archive_summary": archive_summary,
        "balance": bal,
        "soil_moisture": soil_moisture,
        "soil_temperature_c": soil.get("soil_temperature_c"),
        "soil_moisture_label": soil_label,
        "water_advice": advice,
        "blight": blight,
        "charts": _chart_series(f_payload, now),
        "unknowns": unknowns,
    }


def build_weather_context(cfg, *, lat: float, lon: float, anchor_date: Any,
                          last_watering_date: Optional[str] = None,
                          now: Optional[datetime] = None) -> Dict[str, Any]:
    """Read cached weather for the crop grid cell and derive indicators (no network)."""
    now = now or now_utc()
    forecast = read_cached(cfg, lat, lon, "forecast")
    archive = read_cached(cfg, lat, lon, "archive")
    ctx = compute_weather_context(cfg, forecast=forecast, archive=archive, now=now,
                                  anchor_date=anchor_date, last_watering_date=last_watering_date)
    grid, glat, glon = grid_key(cfg, lat, lon)
    ctx["grid_key"] = grid
    ctx["grid_lat_lon"] = [glat, glon]
    return ctx
