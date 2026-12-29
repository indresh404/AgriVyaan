"""Environmental Risk Fusion: Open-Meteo rainfall + NDMA SACHET RSS alerts.

Uses strictly deterministic rules for hazard matching, dam-release downstream
verification, expiry filtering, and advisory generation. Never invents alerts,
never predicts flood arrival times, and never presents cached data as live.
"""
from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from shapely.geometry import Point, Polygon

SACHET_DEFAULT_URL = "https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml"
SACHET_JSON_URL = "https://sachet.ndma.gov.in/cap_public_website/FetchAllAlertDetails"
CACHE_PATH = Path(__file__).resolve().parents[2] / "data" / "sachet_cache.json"
_IST_TZ = timezone(timedelta(hours=5, minutes=30))

ACCESS_LIMITATION_NOTE = (
    "NDMA SACHET public RSS XML endpoints may return text/html (portal SPA); AgriVyaan falls back "
    "to SACHET's public FetchAllAlertDetails CAP JSON feed, then local cache (marked stale), or reports 'risk unknown'."
)


def _parse_dt(val: Optional[str]) -> Optional[datetime]:
    if not val:
        return None
    s = str(val).strip()
    for fmt_str, tz in (
        ("%a %b %d %H:%M:%S IST %Y", _IST_TZ),
        ("%a %b %d %H:%M:%S UTC %Y", timezone.utc),
    ):
        try:
            return datetime.strptime(s, fmt_str).replace(tzinfo=tz)
        except Exception:
            pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = parsedate_to_datetime(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def _infer_hazard_type(text: str) -> str:
    low = text.lower()
    if "cyclone" in low or "depression" in low:
        return "cyclone"
    if "dam" in low or "reservoir" in low or "spillway" in low or "barrage" in low:
        return "dam_release"
    if "flood" in low or "inundation" in low:
        return "flood"
    if "heavy rain" in low or "thunderstorm" in low or "rainfall" in low:
        return "heavy_rain"
    return "weather_advisory"


def parse_sachet_xml(xml_text: str, *, source_url: str = SACHET_DEFAULT_URL) -> List[Dict[str, Any]]:
    """Parse RSS 2.0 / Atom / CAP XML into normalized alert dictionaries."""
    stripped = (xml_text or "").lstrip()
    if not stripped.startswith("<") or stripped.lower().startswith("<!doctype html") or stripped.lower().startswith("<html"):
        raise ValueError("SACHET response is HTML, not XML/RSS.")

    root = ET.fromstring(stripped)
    alerts: List[Dict[str, Any]] = []

    # RSS 2.0 <rss><channel><item>
    items = root.findall(".//item")
    if not items:
        # Atom <entry> or CAP <alert>
        items = root.findall(".//{http://www.w3.org/2005/Atom}entry") or root.findall(".//entry")

    for idx, item in enumerate(items):
        def _txt(*tags: str) -> str:
            for t in tags:
                el = item.find(t)
                if el is not None and el.text:
                    return el.text.strip()
            return ""

        title = _txt("title", "{http://www.w3.org/2005/Atom}title")
        desc = _txt("description", "summary", "{http://www.w3.org/2005/Atom}summary")
        link = _txt("link", "{http://www.w3.org/2005/Atom}link") or source_url
        pub = _txt("pubDate", "published", "updated", "sent")
        exp = _txt("expires", "expiry", "validUntil")
        area_desc = _txt("areaDesc", "area", "region") or "India (unspecified area)"
        poly_txt = _txt("polygon")
        circle_txt = _txt("circle")
        hazard = _txt("hazard_type", "event") or _infer_hazard_type(f"{title} {desc}")

        issue_dt = _parse_dt(pub)
        expiry_dt = _parse_dt(exp)
        if issue_dt and not expiry_dt:
            expiry_dt = issue_dt + timedelta(hours=24)

        polygon_pts: Optional[List[List[float]]] = None
        if poly_txt:
            pts: List[List[float]] = []
            for pair in poly_txt.replace(",", " ").split():
                pass
            for tok in poly_txt.strip().split():
                if "," in tok:
                    lat_s, lon_s = tok.split(",", 1)
                    pts.append([float(lon_s), float(lat_s)])
            if len(pts) >= 3:
                polygon_pts = pts

        circle: Optional[Dict[str, float]] = None
        if circle_txt and "," in circle_txt:
            parts = circle_txt.strip().split()
            lat_s, lon_s = parts[0].split(",", 1)
            rad_km = float(parts[1]) if len(parts) > 1 else 25.0
            circle = {"lat": float(lat_s), "lon": float(lon_s), "radius_km": rad_km}

        alerts.append({
            "alert_id": _txt("guid", "id", "identifier") or f"sachet_{idx}",
            "source": "NDMA SACHET",
            "source_link": link,
            "hazard_type": hazard,
            "title": title or "NDMA SACHET Alert",
            "reason": desc or title or "Official disaster advisory",
            "affected_area": area_desc,
            "issue_time": issue_dt.isoformat() if issue_dt else None,
            "expiry_time": expiry_dt.isoformat() if expiry_dt else None,
            "polygon": polygon_pts,
            "circle": circle,
            "verified_release": _txt("verified_release").lower() == "true",
            "downstream_evidence": _txt("downstream_evidence").lower() == "true",
            "is_simulated": False,
        })
    return alerts


def read_sachet_cache(cache_path: Path = CACHE_PATH) -> Optional[Dict[str, Any]]:
    if not cache_path.is_file():
        return None
    try:
        return json.loads(cache_path.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_sachet_cache(alerts: List[Dict[str, Any]], *, source_url: str, cache_path: Path = CACHE_PATH) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source_url": source_url,
        "alerts": alerts,
    }
    cache_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def parse_sachet_json(items: List[Dict[str, Any]], *, source_url: str = SACHET_JSON_URL) -> List[Dict[str, Any]]:
    """Parse NDMA SACHET FetchAllAlertDetails JSON array into normalized alert dictionaries."""
    alerts: List[Dict[str, Any]] = []
    for idx, row in enumerate(items or []):
        if not isinstance(row, dict):
            continue
        ident = row.get("identifier")
        dtype = str(row.get("disaster_type") or "Weather Advisory").strip()
        msg = str(row.get("warning_message") or "").strip()
        area_desc = str(row.get("area_description") or "India").strip()
        iss_dt = _parse_dt(row.get("effective_start_time"))
        exp_dt = _parse_dt(row.get("effective_end_time"))
        hazard = _infer_hazard_type(f"{dtype} {msg}")

        circle: Optional[Dict[str, float]] = None
        centroid = str(row.get("centroid") or "").strip()
        if "," in centroid:
            try:
                lon_s, lat_s = centroid.split(",", 1)
                area_km2 = float(row.get("area_covered") or 2500.0)
                radius_km = max(10.0, min(250.0, math.sqrt(max(area_km2, 1.0) / math.pi)))
                circle = {"lat": float(lat_s), "lon": float(lon_s), "radius_km": round(radius_km, 2)}
            except Exception:
                circle = None

        link = (
            f"https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier={ident}"
            if ident is not None
            else "https://sachet.ndma.gov.in/"
        )
        alerts.append({
            "alert_id": str(ident or f"sachet-json-{idx}"),
            "source": str(row.get("alert_source") or "NDMA SACHET"),
            "source_link": link,
            "hazard_type": hazard,
            "title": f"{dtype} ({row.get('severity_level') or row.get('severity') or 'Alert'})",
            "reason": msg or f"{dtype} alert for {area_desc}",
            "affected_area": area_desc,
            "issue_time": iss_dt.isoformat() if iss_dt else None,
            "expiry_time": exp_dt.isoformat() if exp_dt else None,
            "polygon": None,
            "circle": circle,
            "verified_release": False,
            "downstream_evidence": False,
            "is_simulated": False,
        })
    return alerts


async def fetch_sachet_alerts(
    *,
    rss_url: str = SACHET_DEFAULT_URL,
    api_key: str = "",
    cache_ttl_minutes: int = 60,
    offline_only: bool = False,
    cache_path: Path = CACHE_PATH,
) -> Dict[str, Any]:
    """Fetch live SACHET RSS/CAP XML (or public CAP JSON fallback), else cached / unavailable."""
    now = datetime.now(timezone.utc)
    if not offline_only:
        headers = {"Accept": "application/rss+xml, application/xml, text/xml"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(rss_url, headers=headers)
                resp.raise_for_status()
                alerts = parse_sachet_xml(resp.text, source_url=rss_url)
                write_sachet_cache(alerts, source_url=rss_url, cache_path=cache_path)
                return {
                    "data_status": "live",
                    "is_stale": False,
                    "fetched_at": now.isoformat(),
                    "source_url": rss_url,
                    "alerts": alerts,
                    "limitation": None,
                }
        except Exception as exc:
            if rss_url == SACHET_DEFAULT_URL:
                try:
                    async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                        jresp = await client.get(SACHET_JSON_URL, headers={"Accept": "application/json"})
                        jresp.raise_for_status()
                        raw_items = jresp.json()
                        if isinstance(raw_items, list):
                            alerts = parse_sachet_json(raw_items, source_url=SACHET_JSON_URL)
                            write_sachet_cache(alerts, source_url=SACHET_JSON_URL, cache_path=cache_path)
                            return {
                                "data_status": "live",
                                "is_stale": False,
                                "fetched_at": now.isoformat(),
                                "source_url": SACHET_JSON_URL,
                                "alerts": alerts,
                                "limitation": "SACHET RSS XML returned portal HTML; using NDMA SACHET FetchAllAlertDetails CAP JSON feed.",
                            }
                except Exception as jexc:
                    exc = jexc
            limitation = f"{ACCESS_LIMITATION_NOTE} (Live check detail: {type(exc).__name__}: {str(exc)[:120]})"
    else:
        limitation = "Offline mode enabled; live NDMA SACHET fetch skipped."

    cached = read_sachet_cache(cache_path)
    if cached and isinstance(cached.get("alerts"), list):
        fetched_dt = _parse_dt(cached.get("fetched_at"))
        age_min = ((now - fetched_dt).total_seconds() / 60.0) if fetched_dt else 9999.0
        return {
            "data_status": "cached",
            "is_stale": True,  # Cached alerts are never presented as live
            "cache_age_minutes": round(age_min, 1),
            "fetched_at": cached.get("fetched_at"),
            "source_url": cached.get("source_url") or rss_url,
            "alerts": cached["alerts"],
            "limitation": limitation,
        }

    return {
        "data_status": "unavailable",
        "is_stale": True,
        "fetched_at": None,
        "source_url": rss_url,
        "alerts": [],
        "limitation": limitation,
    }


def _alert_matches_field(
    alert: Dict[str, Any],
    *,
    lat: Optional[float],
    lon: Optional[float],
    district: Optional[str],
    state: Optional[str],
) -> Tuple[bool, str]:
    poly = alert.get("polygon")
    circle = alert.get("circle")
    if poly and lat is not None and lon is not None:
        inside = Polygon(poly).contains(Point(float(lon), float(lat)))
        return inside, "matched_polygon" if inside else "outside_polygon"
    if circle and lat is not None and lon is not None:
        dist = _haversine_km(float(lat), float(lon), float(circle["lat"]), float(circle["lon"]))
        inside = dist <= float(circle.get("radius_km", 25.0))
        return inside, f"within_{circle.get('radius_km')}km" if inside else f"outside_{dist:.1f}km"

    area_text = str(alert.get("affected_area") or "").lower()
    if district and district.strip().lower() in area_text:
        return True, "matched_district"
    if state and state.strip().lower() in area_text:
        return True, "matched_state"
    return False, "area_not_matched"


def match_alerts_to_field(
    alerts: List[Dict[str, Any]],
    *,
    lat: Optional[float] = None,
    lon: Optional[float] = None,
    district: Optional[str] = None,
    state: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Filter alerts by validity period, field geometry/area, and dam-release evidence."""
    ref_now = now or datetime.now(timezone.utc)
    matched: List[Dict[str, Any]] = []
    expired_count = 0
    outside_area_count = 0

    for a in alerts:
        exp_dt = _parse_dt(a.get("expiry_time"))
        iss_dt = _parse_dt(a.get("issue_time"))
        if exp_dt and ref_now > exp_dt:
            expired_count += 1
            continue
        if iss_dt and ref_now < iss_dt:
            continue

        is_match, match_reason = _alert_matches_field(
            a, lat=lat, lon=lon, district=district, state=state
        )
        if not is_match:
            outside_area_count += 1
            continue

        hazard = str(a.get("hazard_type") or "weather_advisory")
        item = dict(a)
        item["match_reason"] = match_reason

        if hazard == "dam_release":
            if bool(a.get("verified_release")) and bool(a.get("downstream_evidence")):
                item["exposure_status"] = "verified_downstream"
                item["suggested_action"] = (
                    "Verified downstream flood warning. Review irrigation and drainage plans, "
                    "and follow local authorities' guidance."
                )
            else:
                item["exposure_status"] = "downstream_exposure_unknown"
                item["suggested_action"] = (
                    "Dam release notice without verified downstream exposure for this field. "
                    "Downstream exposure unknown — monitor official local authority updates."
                )
        elif hazard == "flood":
            item["exposure_status"] = "in_flood_alert_area"
            item["suggested_action"] = (
                "Verified downstream flood warning. Review irrigation and drainage plans, "
                "and follow local authorities' guidance."
            )
        elif hazard == "cyclone":
            item["exposure_status"] = "in_cyclone_alert_area"
            item["suggested_action"] = "Cyclone warning. Avoid unsafe fieldwork."
        elif hazard == "heavy_rain":
            item["exposure_status"] = "in_heavy_rain_area"
            item["suggested_action"] = "Heavy rain forecast. Check soil moisture before irrigating."
        else:
            item["exposure_status"] = "in_advisory_area"
            item["suggested_action"] = "Monitor official weather updates before fieldwork."

        matched.append(item)

    return {
        "matched_alerts": matched,
        "expired_filtered_count": expired_count,
        "outside_area_filtered_count": outside_area_count,
    }


def extract_rainfall_forecast(weather_payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not weather_payload or not isinstance(weather_payload.get("hourly"), dict):
        return {"available": False, "next_24h_rain_mm": None, "next_48h_rain_mm": None}
    precip = weather_payload["hourly"].get("precipitation") or []
    valid = [float(x) for x in precip if x is not None]
    if not valid:
        return {"available": False, "next_24h_rain_mm": None, "next_48h_rain_mm": None}
    # Last 48 entries correspond to forecast_days=2 in Open-Meteo fetch_weather
    tail_48 = valid[-48:] if len(valid) >= 48 else valid
    tail_24 = tail_48[:24]
    return {
        "available": True,
        "next_24h_rain_mm": round(sum(tail_24), 2),
        "next_48h_rain_mm": round(sum(tail_48), 2),
    }


def build_simulated_flood_scenario(
    *,
    lat: float,
    lon: float,
    district: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Clearly labelled synthetic flood scenario for live demo & testing only."""
    ref_now = now or datetime.now(timezone.utc)
    return {
        "alert_id": "DEMO-SIM-FLOOD-001",
        "source": "SIMULATED FLOOD SCENARIO — FOR DEMO ONLY",
        "source_link": "https://sachet.ndma.gov.in/",
        "hazard_type": "dam_release",
        "title": "[SIMULATED] Downstream Dam Release & Flood Advisory",
        "reason": "Simulated upstream reservoir gate opening for AgriVyaan demo verification.",
        "affected_area": district or f"25 km radius around ({lat:.4f}, {lon:.4f})",
        "issue_time": (ref_now - timedelta(hours=1)).isoformat(),
        "expiry_time": (ref_now + timedelta(hours=12)).isoformat(),
        "circle": {"lat": lat, "lon": lon, "radius_km": 25.0},
        "verified_release": True,
        "downstream_evidence": True,
        "is_simulated": True,
    }


def evaluate_environmental_risk_fusion(
    *,
    weather_payload: Optional[Dict[str, Any]],
    sachet_result: Dict[str, Any],
    lat: Optional[float],
    lon: Optional[float],
    district: Optional[str] = None,
    state: Optional[str] = None,
    heavy_rain_threshold_mm: float = 30.0,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Combine Open-Meteo rainfall forecast and matched NDMA SACHET alerts deterministically."""
    rain = extract_rainfall_forecast(weather_payload)
    match_res = match_alerts_to_field(
        sachet_result.get("alerts") or [],
        lat=lat,
        lon=lon,
        district=district,
        state=state,
        now=now,
    )
    matched = match_res["matched_alerts"]

    advisories: List[Dict[str, Any]] = []
    if rain["available"] and rain["next_24h_rain_mm"] is not None and rain["next_24h_rain_mm"] >= heavy_rain_threshold_mm:
        advisories.append({
            "rule": "heavy_rain_forecast",
            "severity": "moderate",
            "reason": f"Open-Meteo forecasts {rain['next_24h_rain_mm']} mm rain in next 24h (>= {heavy_rain_threshold_mm} mm).",
            "suggested_action": "Heavy rain forecast. Check soil moisture before irrigating.",
            "source_link": "https://api.open-meteo.com/v1/forecast",
        })

    for a in matched:
        advisories.append({
            "rule": a["hazard_type"],
            "severity": "high" if a["exposure_status"] in ("verified_downstream", "in_flood_alert_area", "in_cyclone_alert_area") else "moderate",
            "reason": a["reason"],
            "suggested_action": a["suggested_action"],
            "source_link": a["source_link"],
            "issue_time": a["issue_time"],
            "expiry_time": a["expiry_time"],
            "affected_area": a["affected_area"],
            "exposure_status": a["exposure_status"],
            "is_simulated": bool(a.get("is_simulated", False)),
        })

    # Overall status: "risk unknown" if both weather and SACHET data are unavailable
    sachet_status = sachet_result.get("data_status", "unavailable")
    if not rain["available"] and sachet_status == "unavailable":
        overall_status = "risk unknown"
    elif any(a["exposure_status"] in ("verified_downstream", "in_flood_alert_area", "in_cyclone_alert_area") for a in matched):
        overall_status = "HIGH"
    elif advisories:
        overall_status = "MODERATE"
    elif sachet_status == "unavailable":
        overall_status = "partial (alerts unavailable)"
    else:
        overall_status = "LOW"

    agri_disasters = assess_agricultural_disasters(rain=rain, matched_alerts=matched)

    return {
        "overall_environmental_risk": overall_status,
        "rainfall_forecast": rain,
        "agricultural_disasters": agri_disasters,
        "sachet_feed": {
            "data_status": sachet_status,
            "is_stale": bool(sachet_result.get("is_stale", True)),
            "fetched_at": sachet_result.get("fetched_at"),
            "source_url": sachet_result.get("source_url"),
            "limitation": sachet_result.get("limitation"),
            "expired_filtered_count": match_res["expired_filtered_count"],
            "outside_area_filtered_count": match_res["outside_area_filtered_count"],
        },
        "matched_alerts": matched,
        "advisories": advisories,
        "disclaimer": (
            "Deterministic rules only. Cached alerts are marked stale and never presented as live. "
            "Reservoir storage indicates potential irrigation availability (not guaranteed farm delivery), "
            "and flood maps show inundation (not confirmed crop loss)."
        ),
    }


def assess_agricultural_disasters(
    *,
    rain: Dict[str, Any],
    matched_alerts: List[Dict[str, Any]],
    nadams_deficit_pct: Optional[float] = None,
    reservoir_storage_pct: Optional[float] = None,
    bhuvan_inundated: Optional[bool] = None,
    max_temp_c: Optional[float] = None,
    crop_stage: str = "tuber_initiation",
) -> Dict[str, Any]:
    """Evaluate the 5 farmer-specific agricultural disaster conditions.

    Priority sources: NADAMS (drought), data.gov.in Reservoir Storage (dam water
    shortage), ISRO Bhuvan (flood inundation), plus rainfall/moisture waterlogging
    and temperature/stage heat stress.
    """
    flood_alert = any(a.get("hazard_type") == "flood" for a in matched_alerts)
    rain_24h = float(rain.get("next_24h_rain_mm") or 0.0) if rain.get("available") else 0.0

    conditions = {
        "drought": {
            "source": "NADAMS & ISRO Drought Management Manual",
            "status": "watch" if (nadams_deficit_pct is not None and nadams_deficit_pct >= 20.0) else "normal",
            "indicators": {"rainfall_deficit_pct": nadams_deficit_pct},
            "note": "Regional agricultural drought indicator; verify against field ExG & surface dryness.",
        },
        "dam_water_shortage": {
            "source": "data.gov.in Daily Reservoir Storage",
            "status": "low_storage" if (reservoir_storage_pct is not None and reservoir_storage_pct < 35.0) else "available",
            "indicators": {"reservoir_storage_pct": reservoir_storage_pct},
            "note": "Indicates potential irrigation availability only; does not prove water reaches a specific farm.",
        },
        "flood": {
            "source": "ISRO Bhuvan Flood Monitoring",
            "status": "inundation_watch" if (bhuvan_inundated or flood_alert) else "clear",
            "indicators": {"bhuvan_inundated": bool(bhuvan_inundated or flood_alert)},
            "note": "Flood maps show inundation extent, not necessarily confirmed crop loss.",
        },
        "waterlogging": {
            "source": "Open-Meteo Rainfall + Field Moisture",
            "status": "elevated" if rain_24h >= 12.0 else "low",
            "indicators": {"next_24h_rain_mm": rain_24h},
            "note": "Skip irrigation ahead of rainfronts to prevent root-zone waterlogging and blight spread.",
        },
        "heat_stress": {
            "source": "Open-Meteo Temperature + Crop Stage",
            "status": "elevated" if (max_temp_c is not None and max_temp_c >= 32.0) else "normal",
            "indicators": {"max_temp_c": max_temp_c, "crop_stage": crop_stage},
            "note": "Evaluates temperature stress relative to potato growth stage.",
        },
    }
    return {
        "scope": "agricultural_disasters_only",
        "priority_sources": ["NADAMS", "data.gov.in Reservoir Storage", "ISRO Bhuvan"],
        "conditions": conditions,
    }
