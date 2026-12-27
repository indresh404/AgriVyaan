"""Tests for Engine Part B (compare, modes, export-web, fusion parity, offline report)."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from conftest import ENGINE, build_cfg, write_json, write_synthetic_inputs
from engine.core import compare as compare_mod
from engine.core import export_web as ew
from engine.core import pipeline, report as report_mod
from engine.core.util import app_import


def test_compare_unchanged_and_changed():
    off = {
        "status": "ok",
        "weather": {"status": "missing", "water_advice": {"action": "unknown"}},
        "fusion": {"top_three": [{"zone_id": "Z1"}], "zones": [{"zone_id": "Z1", "priority": 0.5, "band": "review", "why": ["a"]}]},
        "health": {"next_steps": [{"text": "Check Z1"}], "summaries": {"en": "Check Z1."}},
    }
    on_same = dict(off)
    res_same = compare_mod.compute_compare(off, on_same)
    assert res_same["available"] is True
    assert res_same["changed"] is False
    assert "did not change any decision" in res_same["summary"]

    on_diff = {
        "status": "ok",
        "weather": {"status": "ok", "blight": {"risk_label": "high"}, "water_advice": {"action": "Wait"}},
        "fusion": {"top_three": [{"zone_id": "Z2"}], "zones": [{"zone_id": "Z2", "priority": 0.8, "band": "escalate", "why": ["weather risk"]}, {"zone_id": "Z1", "priority": 0.5, "band": "review", "why": ["a"]}]},
        "health": {"next_steps": [{"text": "Wait to water"}], "summaries": {"en": "Wait to water."}},
    }
    res_diff = compare_mod.compute_compare(off, on_diff)
    assert res_diff["changed"] is True
    assert len(res_diff["rows"]) >= 3


def test_fusion_formula_parity():
    rmod = app_import("app.services.fusion.risk")
    weights = {"anomaly": 0.25, "change": 0.20, "weather": 0.15, "stage": 0.15, "neighbour": 0.15, "recency": 0.10}
    py_res = rmod.compute_zone_priority(
        zone_id="Z1", anomaly=0.6, change=0.4, weather_risk=0.8,
        stage_risk=0.5, neighbour_alert=0.2, days_since_checked=7.0,
        max_days=14.0, weights=weights, escalate_at=0.70, review_at=0.40,
    )
    js_p = round(max(0.0, min(1.0,
        weights["anomaly"] * 0.6 + weights["change"] * 0.4 + weights["weather"] * 0.8
        + weights["stage"] * 0.5 + weights["neighbour"] * 0.2 + weights["recency"] * (7.0 / 14.0)
    )), 4)
    assert py_res.priority == pytest.approx(js_p)


def test_export_web_sanitises_and_requires_consent(tmp_path):
    inputs = tmp_path / "inputs"
    write_synthetic_inputs(inputs)
    cfg = build_cfg(tmp_path, soil=False)
    res = pipeline.analyze(cfg, run_id="test_exp", inputs_dir=inputs, outputs_dir=tmp_path / "outputs", offline_probe=True, probe=False, mode="offline")
    run_dir = res["run_dir"]

    # Should require consent if farmer_name is present without consent_confirmed
    write_json(inputs / "crop.json", {"name": "Crop A", "crop": "potato", "farmer_name": "Farmer X"})
    with pytest.raises(ValueError, match="consent_confirmed"):
        ew.export_web(cfg, run_dir, tmp_path / "web_out")

    # With consent_confirmed: true -> succeeds
    write_json(inputs / "crop.json", {"name": "Crop A", "crop": "potato", "farmer_name": "Farmer X", "consent_confirmed": True})
    out = ew.export_web(cfg, run_dir, tmp_path / "web_out")
    assert Path(out["guide"]).is_file()
    assert Path(out["manifest"]).is_file()
    guide_data = json.loads(Path(out["guide"]).read_text(encoding="utf-8"))
    for t in guide_data.get("targets") or []:
        assert "lat" not in t and "lon" not in t
    assert (tmp_path / "web_out" / "data" / "ground.webp").is_file()
    assert (tmp_path / "web_out" / "data" / "checksums.json").is_file()


def test_report_offline_has_no_external_urls(tmp_path):
    inputs = tmp_path / "inputs"
    write_synthetic_inputs(inputs)
    cfg = build_cfg(tmp_path, soil=False)
    res = pipeline.analyze(cfg, run_id="test_off", inputs_dir=inputs, outputs_dir=tmp_path / "outputs", offline_probe=True, probe=False, mode="both")
    html = (res["run_dir"] / "report.html").read_text(encoding="utf-8")
    assert 'id="report-modes-data"' in html
    assert 'id="compare"' in html
    assert 'id="fusion"' in html
    # No external src= or href= URLs
    ext = re.findall(r'(?:src|href)=["\']https?://', html, flags=re.IGNORECASE)
    assert ext == []
