from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from conftest import FIXED_FETCH_NOW, FIXED_NOW, load_weather_fixture
from engine.core import pipeline
from engine.online import weather as weather_mod


def _entries(fixtures_dir, fetched_at="2026-12-24T08:30:00+00:00"):
    forecast = {
        "kind": "forecast", "grid_key": "25.95_82.18", "lat": 25.95, "lon": 82.18,
        "fetched_at": fetched_at, "source": "stored fixture", "source_name": "Open-Meteo.com",
        "origin": "fetched", "payload": load_weather_fixture(fixtures_dir, "weather_forecast_fixture.json"),
    }
    archive = dict(forecast)
    archive["kind"] = "archive"
    archive["payload"] = load_weather_fixture(fixtures_dir, "weather_archive_fixture.json")
    return forecast, archive


def test_weather_indicators_from_stored_responses(cfg_factory, fixtures_dir):
    cfg = cfg_factory(soil=False)
    forecast, archive = _entries(fixtures_dir)
    ctx = weather_mod.compute_weather_context(
        cfg, forecast=forecast, archive=archive, now=FIXED_NOW,
        anchor_date="2026-12-24", last_watering_date="2026-12-19",
    )
    ind = ctx["indicators"]
    assert ind["humid_hours_72h"] == 24      # RH >= 90 for 24 hours before the reference time
    assert ind["rain_7d_mm"] == pytest.approx(4.0, abs=0.01)
    assert ind["dry_spell_days"] == 4         # four consecutive days with rain below 1 mm
    assert ind["forecast_rain_3d_mm"] == pytest.approx(6.0, abs=0.01)
    assert ind["frost_flag"] is True and ind["frost_days_next7"] == 1
    assert ind["heat_flag"] is True and ind["heat_days_next7"] == 1
    assert ind["next7_min_c"] == pytest.approx(0.5)
    assert ind["next7_max_c"] == pytest.approx(37.0)
    assert ctx["status"] == "ok"
    assert ctx["label"] == "weather cached"
    assert ctx["fetched_at"] == "2026-12-24T08:30:00+00:00"
    assert ctx["age_hours"] == pytest.approx(0.5, abs=1e-6)
    assert ctx["stale"] is False and ctx["rules_skipped"] is False
    assert ctx["origin"] == "fetched"
    assert ctx["soil_moisture"] == pytest.approx(0.31, abs=0.01)
    assert ctx["soil_moisture_label"] == "ok"
    # Rain 4 mm minus ET0 12.9 mm over the window; forecast rain in 3 days triggers Wait.
    assert ctx["balance"]["rain_mm"] == pytest.approx(4.0, abs=0.01)
    assert ctx["balance"]["et0_mm"] == pytest.approx(12.9, abs=0.05)
    assert ctx["balance"]["balance_mm"] == pytest.approx(-8.9, abs=0.05)
    assert ctx["water_advice"]["action"] == "Wait"
    assert "6.0 mm" in ctx["water_advice"]["reason"]
    assert ctx["water_advice"]["rules_skipped"] is False
    # The blight weather rules are reused from the existing backend app and labelled unreviewed.
    blight = ctx["blight"]
    assert blight is not None and blight.get("status") != "error"
    assert blight["weather_risk"] == pytest.approx(0.8, abs=0.05)
    assert blight["reviewed"] is False and blight["reviewed_label"] == "unreviewed"
    # Charts are only attached when a forecast is cached.
    assert ctx["charts"] is not None
    assert len(ctx["charts"]["time"]) == len(ctx["charts"]["temperature_c"]) > 24
    assert ctx["archive_summary"]["hours"] == 178
    assert "STARTING VALUES" in ctx["thresholds_status"]


def test_weather_missing_skips_rules(cfg_factory):
    cfg = cfg_factory(soil=False)
    ctx = weather_mod.compute_weather_context(cfg, forecast=None, archive=None, now=FIXED_NOW,
                                              anchor_date="2026-12-24", last_watering_date="2026-12-19")
    assert ctx["status"] == "missing"
    assert ctx["label"] == "weather unknown"
    assert ctx["rules_skipped"] is True
    assert ctx["origin"] is None
    assert ctx["fetched_at"] is None
    assert ctx["indicators"] is None
    assert ctx["charts"] is None and ctx["blight"] is None
    assert ctx["water_advice"]["action"] == "unknown"
    assert ctx["water_advice"]["rules_skipped"] is True
    assert "weather data (not cached)" in ctx["unknowns"]


def test_water_advice_branches(cfg_factory):
    cfg = cfg_factory(soil=False)
    # All inputs missing -> unknown, rules skipped, no amounts.
    none = weather_mod.water_advice(cfg, balance_mm=None, soil_moisture=None, forecast_rain_3d_mm=None)
    assert none["action"] == "unknown" and none["rules_skipped"] is True
    # Forecast rain >= 5 mm comes first, even with a dry balance.
    wait = weather_mod.water_advice(cfg, balance_mm=-30.0, soil_moisture=0.1, forecast_rain_3d_mm=6.0)
    assert wait["action"] == "Wait" and "next 3 days" in wait["reason"]
    # Dry balance (< -8 mm) -> Water now.
    dry = weather_mod.water_advice(cfg, balance_mm=-12.2, soil_moisture=0.5, forecast_rain_3d_mm=0.0,
                                   last_watering_date="2026-12-19")
    assert dry["action"] == "Water now" and "-12.2 mm" in dry["reason"]
    # Dry soil moisture alone -> Water now.
    dry_soil = weather_mod.water_advice(cfg, balance_mm=0.0, soil_moisture=0.10, forecast_rain_3d_mm=0.0)
    assert dry_soil["action"] == "Water now" and "likely dry" in dry_soil["reason"]
    # Wet balance (> 10 mm) -> Enough.
    wet = weather_mod.water_advice(cfg, balance_mm=15.0, soil_moisture=0.2, forecast_rain_3d_mm=0.0)
    assert wet["action"] == "Enough" and "above 10.0 mm" in wet["reason"]
    # Wet soil moisture alone -> Enough.
    wet_soil = weather_mod.water_advice(cfg, balance_mm=0.0, soil_moisture=0.40, forecast_rain_3d_mm=0.0)
    assert wet_soil["action"] == "Enough" and "likely wet" in wet_soil["reason"]
    # In between -> Wait.
    mid = weather_mod.water_advice(cfg, balance_mm=0.0, soil_moisture=0.25, forecast_rain_3d_mm=1.0)
    assert mid["action"] == "Wait"
    for out in (none, wait, dry, dry_soil, wet, wet_soil, mid):
        assert out["thresholds"]["status"].startswith("STARTING VALUES")
        assert "litre" not in json.dumps(out).lower()
    assert weather_mod.soil_moisture_label(0.10, cfg) == "likely dry"
    assert weather_mod.soil_moisture_label(0.25, cfg) == "ok"
    assert weather_mod.soil_moisture_label(0.5, cfg) == "likely wet"
    assert weather_mod.soil_moisture_label(None, cfg) == "unknown"


class _WeatherHandler(BaseHTTPRequestHandler):
    payloads = {}
    requested = []

    def do_GET(self):  # noqa: N802 - http.server API
        type(self).requested.append(self.path.split("?", 1)[0])
        body = type(self).payloads.get(self.path.split("?", 1)[0])
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        raw = json.dumps(body).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):  # silence the test server
        return


def _start_server(fixtures_dir):
    _WeatherHandler.payloads = {
        "/v1/forecast": load_weather_fixture(fixtures_dir, "weather_forecast_fixture.json"),
        "/v1/archive": load_weather_fixture(fixtures_dir, "weather_archive_fixture.json"),
    }
    _WeatherHandler.requested = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _WeatherHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def test_fetch_online_then_cached_context(tmp_path, fixtures_dir, cfg_factory, synthetic_inputs, monkeypatch):
    monkeypatch.delenv("OFFLINE_ONLY", raising=False)
    server, thread = _start_server(fixtures_dir)
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        cfg = cfg_factory({
            "weather": {
                "forecast_base": base + "/v1/forecast",
                "archive_base": base,
            },
            "network": {"retries": 0, "retry_backoff_s": 0.01, "request_timeout_s": 5.0},
        })
        report = pipeline.fetch_online(cfg, now=FIXED_FETCH_NOW)
        assert report["status"] == "ok", report
        assert report["origin"] == "fetched"
        assert report["grid_key"] == "25.95_82.18"
        assert report["anchor_date"] == "2026-12-24"
        assert report["kinds"]["forecast"]["status"] == "ok"
        assert report["kinds"]["archive"]["status"] == "ok"
        assert report["kinds"]["forecast"]["hours"] == 360
        assert report["kinds"]["archive"]["hours"] == 178
        fetched_at = FIXED_FETCH_NOW.replace(microsecond=0).isoformat()
        assert report["kinds"]["forecast"]["fetched_at"] == fetched_at
        assert "/v1/forecast" in _WeatherHandler.requested
        assert "/v1/archive" in _WeatherHandler.requested
        # Cached files carry the fetch time and the payload.
        cache_file = cfg.cache_dir / "weather_forecast_25.95_82.18.json"
        entry = json.loads(cache_file.read_text(encoding="utf-8"))
        assert entry["fetched_at"] == fetched_at
        assert entry["origin"] == "fetched"
        assert len(entry["payload"]["hourly"]["time"]) == 360

        # Reading the cache needs no network: block sockets while building the context.
        import socket

        def blocked(*args, **kwargs):
            raise OSError("network disabled for this test")

        monkeypatch.setattr(socket, "create_connection", blocked)
        monkeypatch.setattr(socket.socket, "connect", blocked)
        ctx = weather_mod.build_weather_context(
            cfg, lat=25.95172, lon=82.18370, anchor_date="2026-12-24",
            last_watering_date="2026-12-19", now=FIXED_NOW,
        )
        assert ctx["status"] == "ok"
        assert ctx["fetched_at"] == fetched_at
        assert ctx["age_hours"] == pytest.approx(0.5, abs=1e-6)
        assert ctx["indicators"]["humid_hours_72h"] == 24
        assert ctx["water_advice"]["action"] == "Wait"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_fetch_online_offline_flag_does_no_request(tmp_path, cfg_factory, monkeypatch):
    monkeypatch.setenv("OFFLINE_ONLY", "true")
    cfg = cfg_factory(soil=False)
    report = pipeline.fetch_online(cfg, now=FIXED_FETCH_NOW)
    assert report["status"] == "offline"
    assert "OFFLINE_ONLY" in report["detail"]
    assert not cfg.cache_dir.exists() or not list(cfg.cache_dir.glob("*.json"))
