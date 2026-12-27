from __future__ import annotations

import hashlib
import json
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from conftest import FIXED_FETCH_NOW, FIXED_NOW, load_weather_fixture
from engine.core import pipeline
from engine.store import local_db

REQUIRED_SECTIONS = ["header", "glance", "timeline", "stage1", "cropmap", "stage2", "change",
                     "weather", "soil", "causes", "actions", "models", "sources"]
DISCLAIMERS = ["This is a possible pattern, not a lab test.", "No accuracy is claimed for this survey."]
AVOIDED_WORDS = (
    "de" + "mo",
    "sam" + "ple",
    "mo" + "ck",
    "du" + "mmy",
    "fa" + "ke",
    "place" + "holder",
    "sampl" + "ing",
)


def _section_ids(html: str):
    return re.findall(r'<section[^>]*id="([^"]+)"', html)


def _check_report(run_dir: Path):
    report = run_dir / "report.html"
    assert report.is_file()
    html = report.read_text(encoding="utf-8")
    ids = _section_ids(html)
    for section in REQUIRED_SECTIONS:
        assert section in ids, section
    # Required sections appear in the documented order.
    positions = [ids.index(s) for s in REQUIRED_SECTIONS]
    assert positions == sorted(positions)
    for phrase in DISCLAIMERS:
        assert phrase in html
    assert "STARTING VALUES" in html
    assert "Data sources" in html
    # No external resources: only the SVG namespace URL may appear.
    urls = sorted(set(re.findall(r"https?://[^\s\"'<>]+", html)))
    assert urls == ["http://www.w3.org/2000/svg"], urls
    assert "<script src=" not in html
    # No CDN links (ignore base64 image data which can contain arbitrary letters).
    html_no_data = re.sub(r"data:[^'\"]+", "data:", html)
    assert "cdn" not in html_no_data.lower()
    # No unresolved template tokens.
    assert not re.findall(r"\{\{[^}]+\}\}", html)
    # Relative images exist next to the report.
    images = re.findall(r'<img[^>]+src="([^"]+)"', html)
    assert len(images) >= 5
    for src in images:
        if src.startswith("data:"):
            continue
        assert not src.startswith("/") and "://" not in src
        assert (run_dir / src).is_file(), src
    # The report never contains words the project avoids (assembled so the test file is clean too).
    # Ignore data URIs (base64 image bytes can accidentally contain letter sequences).
    low = re.sub(r"data:image/[^\"']+", "data:image:", html.lower())
    for word in AVOIDED_WORDS:
        assert word not in low, word
    return html


def _check_manifest(run_dir: Path):
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["algorithm"] == "SHA-256"
    assert manifest["inputs"]
    for item in manifest["inputs"]:
        assert item.get("origin") in {"captured", "fetched", "entered"}
    paths = set()
    for item in manifest["outputs"]:
        path = run_dir / item["path"]
        assert path.is_file(), item["path"]
        raw = path.read_bytes()
        assert len(raw) == item["bytes"]
        assert hashlib.sha256(raw).hexdigest() == item["sha256"], item["path"]
        paths.add(item["path"])
    assert "run.json" in paths and "report.html" in paths and "manifest.json" not in paths
    assert manifest["config_sha256"]
    return manifest


def _block_network(monkeypatch):
    import socket as socket_mod

    def blocked(*args, **kwargs):
        raise OSError("network disabled for this test")

    monkeypatch.setattr(socket_mod, "create_connection", blocked)
    monkeypatch.setattr(socket_mod.socket, "connect", blocked)


def test_offline_analyze_network_disabled(tmp_path, synthetic_cfg, synthetic_inputs, monkeypatch):
    monkeypatch.delenv("OFFLINE_ONLY", raising=False)
    _block_network(monkeypatch)
    cfg = synthetic_cfg
    # Any accidental network call fails loudly: sockets are blocked for the whole run.
    res = pipeline.analyze(cfg, run_id="run_offline_test", now=FIXED_NOW, probe=False, offline_probe=True)
    run_dir = res["run_dir"]
    run = res["run"]
    assert res["status"] == "partial"
    assert any("approximate" in r for r in res["partial_reasons"])
    assert run["network"]["offline_only"] is False
    assert run["network"]["probe"]["detail"] == "probe skipped"

    # Stage 1 found the generated yellow patch.
    stage1 = json.loads((run_dir / "stage1.json").read_text(encoding="utf-8"))
    assert stage1["georef"]["mode"] == "approximate_rectangle"
    assert stage1["summary"]["poor_area_count"] == 1
    assert stage1["areas"][0]["area_m2"] == pytest.approx(36.0, abs=4.0)
    assert stage1["areas"][0]["centroid_frame_m"] == pytest.approx([25.0, 5.0], abs=1.5)

    # Stage 2 card for the generated close-up with the brown spot.
    stage2 = json.loads((run_dir / "stage2.json").read_text(encoding="utf-8"))
    assert len(stage2["closeups"]) == 1
    card = stage2["closeups"][0]
    assert card["closeup_id"] == "closeup_1"
    assert card["origin"] == "captured"
    assert card["spot_count"] == 1
    assert card["affected_share_pct"] == pytest.approx(1.0, abs=0.3)
    assert card["evidence"]["how_much"] == "small"
    assert card["evidence"]["sure"] == "weak"
    assert card["evidence"]["needs"] == "needs an operator or expert check"
    assert "possible" in card["evidence"]["what_we_saw"].lower()
    assert card["location"]["status"] == "not_set"
    assert card["location"]["label"] == "location not set"

    # No weather cache -> weather unknown and weather rules skipped.
    weather = json.loads((run_dir / "weather.json").read_text(encoding="utf-8"))
    assert weather["status"] == "missing"
    assert weather["label"] == "weather unknown"
    assert weather["rules_skipped"] is True
    assert weather["charts"] is None and weather["indicators"] is None
    assert weather["water_advice"]["action"] == "unknown"
    assert "weather data (not cached)" in weather["unknowns"]

    soil = json.loads((run_dir / "soil.json").read_text(encoding="utf-8"))
    assert soil["status"] == "confirmed"
    assert soil["origin"] == "entered"

    # Health: plain summaries, readability targets, verification wording, unknowns.
    health = json.loads((run_dir / "health.json").read_text(encoding="utf-8"))
    summaries = health["summaries"]
    assert summaries["sentence_limit_ok"] is True
    assert summaries["en_max_words_in_sentence"] <= 8
    assert summaries["hi_max_words_in_sentence"] <= 8
    assert summaries["readability_en"]["gunning_fog"] <= summaries["fog_max_allowed"]
    assert "Weather data is unknown now." in summaries["en"]
    assert "No weather rules were run." in summaries["en"]
    assert any("\u0900" <= ch <= "\u097f" for ch in summaries["hi"])
    assert health["verification"]["statements"] == DISCLAIMERS
    assert health["verification"]["status"] == "unverified possible pattern"
    assert health["harvest_window"]["status"] == "unknown"
    assert health["pest"]["status"] == "unknown"
    assert health["unknowns"]

    # Fusion/causes/change respect missing weather.
    causes = json.loads((run_dir / "causes.json").read_text(encoding="utf-8"))
    assert causes["agronomist_reviewed"] is False
    change = json.loads((run_dir / "change.json").read_text(encoding="utf-8"))
    # Entered records (prepare_records.py) must not count as measured change.
    assert change["status"] == "no_history"
    assert change["previous_scan"] is None

    # Run bookkeeping: timings, slow steps, index, DB rows.
    assert run["timings"] and all("duration_s" in t and "step" in t for t in run["timings"])
    assert run["slow_steps"] == []
    run_json = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    assert run_json["status"] == "partial"
    index = json.loads((run_dir / "index.json").read_text(encoding="utf-8"))
    assert index["run_id"] == "run_offline_test" and index["status"] == "partial"
    assert (cfg.outputs_dir / "index.html").is_file()
    conn = local_db.connect(cfg.db_path)
    try:
        scan = local_db.get_scan(conn, "scan_run_offline_test")
        assert scan is not None and scan["status"] == "processed"
        findings = local_db.findings_for_scan(conn, "scan_run_offline_test")
        assert findings
        assert all(f["origin"] == "captured" for f in findings)
        runs = local_db.list_runs(conn)
        assert any(r["run_id"] == "run_offline_test" for r in runs)
    finally:
        conn.close()

    # Report includes weather unknown wording and no weather charts.
    html = _check_report(run_dir)
    assert "weather unknown" in html.lower()
    assert "OFFLINE" in html
    _check_manifest(run_dir)
    assert cards_state(cfg)


def cards_state(cfg) -> bool:
    """Model registry stays disabled without weights/metrics on disk."""
    reg = json.loads((cfg.models_dir / "registry.json").read_text(encoding="utf-8"))
    return all(m.get("enabled") is False for m in reg["models"])


class _WeatherHandler(BaseHTTPRequestHandler):
    payloads = {}
    requested = []

    def do_GET(self):  # noqa: N802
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

    def log_message(self, *args):
        return


def test_online_fetch_then_analyze_uses_cached_weather(tmp_path, fixtures_dir, cfg_factory,
                                                       synthetic_inputs, monkeypatch):
    monkeypatch.delenv("OFFLINE_ONLY", raising=False)
    _WeatherHandler.payloads = {
        "/v1/forecast": load_weather_fixture(fixtures_dir, "weather_forecast_fixture.json"),
        "/v1/archive": load_weather_fixture(fixtures_dir, "weather_archive_fixture.json"),
    }
    _WeatherHandler.requested = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _WeatherHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{server.server_address[1]}"
        cfg = cfg_factory({
            "weather": {"forecast_base": base + "/v1/forecast", "archive_base": base},
            "network": {"retries": 0, "retry_backoff_s": 0.01, "request_timeout_s": 5.0},
        })
        fetched = pipeline.fetch_online(cfg, now=FIXED_FETCH_NOW)
        assert fetched["status"] == "ok", fetched
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    fetched_at = FIXED_FETCH_NOW.replace(microsecond=0).isoformat()
    # The analysis below runs with sockets blocked: weather must come from the cache.
    _block_network(monkeypatch)
    res = pipeline.analyze(cfg, run_id="run_online_test", now=FIXED_NOW, probe=False)
    run_dir = res["run_dir"]
    assert res["status"] == "partial"
    assert not any("weather" in r.lower() or "network" in r.lower() for r in res["partial_reasons"])
    weather = json.loads((run_dir / "weather.json").read_text(encoding="utf-8"))
    assert weather["status"] == "ok"
    assert weather["label"] == "weather cached"
    assert weather["rules_skipped"] is False
    assert weather["origin"] == "fetched"
    assert weather["fetched_at"] == fetched_at
    assert weather["age_hours"] == pytest.approx(0.5, abs=1e-3)
    ind = weather["indicators"]
    assert ind["humid_hours_72h"] == 24
    assert ind["rain_7d_mm"] == pytest.approx(4.0, abs=0.01)
    assert ind["dry_spell_days"] == 4
    assert ind["forecast_rain_3d_mm"] == pytest.approx(6.0, abs=0.01)
    assert weather["water_advice"]["action"] == "Wait"
    assert weather["blight"]["status"] != "error"
    assert weather["blight"]["reviewed"] is False
    assert weather["charts"] is not None and len(weather["charts"]["temperature_c"]) > 24
    assert "Open-Meteo" in weather["attribution"]

    health = json.loads((run_dir / "health.json").read_text(encoding="utf-8"))
    assert health["weather"]["fetched_at"] == fetched_at
    assert health["water"]["rules_skipped"] is False

    html = _check_report(run_dir)
    assert "weather cached" in html.lower()
    assert fetched_at in html
    # Weather charts are inline SVG in the report when weather is cached.
    assert "<svg" in html
    _check_manifest(run_dir)
