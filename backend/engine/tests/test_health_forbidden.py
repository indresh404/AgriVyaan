from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from conftest import ENGINE

AVOIDED = (
    "de" + "mo",
    "sam" + "ple",
    "mo" + "ck",
    "du" + "mmy",
    "fa" + "ke",
    "place" + "holder",
    "sampl" + "ing",
)

SKIP_PARTS = {"inputs", "__pycache__", ".pytest_cache", ".venv", "vendor"}
TEXT_SUFFIXES = {".py", ".json", ".yaml", ".yml", ".html", ".css", ".js", ".md", ".txt", ".gitignore", ""}

EXISTING_METRIC_HASHES = {
    "dataset_eval_2022.json": "1C5B434C617052A12297A7116D9FBF252C047DDBF142EA5CE15714930156F3F0",
    "pipeline_smoke_test.json": "9918CA7FB18B25873A8DE43911E1B8F69B6B5879C23B3FFCCF7C96F5EE72CD8C",
}


def _health_inputs(*, weather_missing: bool):
    stage1 = {
        "summary": {"poor_area_count": 2, "poor_area_total_m2": 12.5, "poor_area_share_pct": 1.9,
                    "green_pct": 44.0},
        "areas": [{"area_id": "P1"}, {"area_id": "P2"}],
        "crop": {"variety": "unknown", "sowing_date": "unknown", "irrigation_type": "unknown",
                 "village": "unknown", "district": "unknown", "acres_entered": 0.16},
        "kml": {"acres_comparison": {"status": "ok"}},
    }
    stage2 = {"closeups": [
        {"closeup_id": "closeup_1", "spot_count": 2, "affected_share_pct": 1.2,
         "location": {"status": "not_set"}},
    ]}
    change = {"status": "ok", "summary": {"worse": 1}}
    if weather_missing:
        weather = {"status": "missing", "label": "weather unknown", "water_advice": {"action": "unknown"},
                   "charts": None, "indicators": None}
    else:
        weather = {
            "status": "ok", "label": "weather cached", "origin": "fetched",
            "water_advice": {"action": "Water now", "reason": "water balance is low"},
            "blight": {"status": "ok", "weather_risk": 0.8, "reviewed_label": "unreviewed"},
            "indicators": {"humid_hours_72h": 27, "rain_7d_mm": 0.0, "dry_spell_days": 7,
                           "frost_flag": False, "heat_flag": False, "forecast_rain_3d_mm": 0.0},
            "soil_moisture_label": "likely dry",
            "fetched_at": "2026-12-24T09:05:05+00:00",
            "age_hours": 0.5,
            "unknowns": ["forecast beyond day 7: unknown"],
        }
    soil = {"values": {k: {"value": 1.0} for k in ("N", "P", "K", "S", "Zn", "Fe", "Cu", "Mn", "B", "pH", "EC", "OC")}}
    stage = {"stage": "unknown", "reviewed": False}
    return dict(stage1=stage1, stage2=stage2, weather=weather, change=change, soil=soil, stage=stage)


@pytest.mark.parametrize("weather_missing", [True, False])
def test_health_summaries_plain_and_short(cfg_factory, weather_missing):
    from engine.core import health

    cfg = cfg_factory()
    inputs = _health_inputs(weather_missing=weather_missing)
    out = health.build_summaries(cfg, **inputs)
    assert out["sentence_limit_ok"] is True
    assert 0 < out["en_max_words_in_sentence"] <= 8
    assert 0 < out["hi_max_words_in_sentence"] <= 8
    assert out["en_sentences"] == len(out["en_sentence_word_counts"])
    assert any("\u0900" <= ch <= "\u097f" for ch in out["hi"])
    assert out["readability_en"]["textstat_available"] is True, out["readability_en"]
    assert out["readability_en"]["gunning_fog"] <= out["fog_max_allowed"]
    assert "possible" not in out["en"].lower() or "may be stress, not disease" in out["en"].lower()
    assert "disease" in out["en"].lower() and "not disease" in out["en"].lower()
    low = out["en"].lower()
    for word in AVOIDED:
        assert word not in low, word
    for word in ("yield", "harvest", "pesticide", "litre", "liter", "confirmed"):
        assert word not in low, word
    if weather_missing:
        assert "Weather data is unknown" in out["en"]
        assert "No weather rules were run." in out["en"]
    else:
        assert "Water advice says water now." in out["en"]


def test_health_card_is_not_a_diagnosis(cfg_factory):
    from engine.core import health

    cfg = cfg_factory()
    inputs = _health_inputs(weather_missing=False)
    card = health.build_health(
        cfg, stage1=inputs["stage1"], stage2=inputs["stage2"], change=inputs["change"],
        weather=inputs["weather"], soil=inputs["soil"], fusion={"top_three": [{"zone_id": "D6"}]},
        causes={"causes": [], "agronomist_reviewed": False, "unknown": {}},
        stage=inputs["stage"], model_status=[{"name": "leaf_classifier", "enabled": False}],
        data_sources=[{"label": "photos", "origin": "captured"}],
    )
    assert card["condition"]["not_a_diagnosis"] is True
    assert card["verification"]["status"] == "unverified possible pattern"
    assert "possible pattern" in card["verification"]["label"].lower()
    assert any("No accuracy is claimed for this survey" in s for s in card["verification"]["statements"])
    assert "This is a possible pattern, not a lab test." in card["verification"]["statements"]
    assert card["harvest_window"]["status"] == "unknown"
    assert card["pest"]["status"] == "unknown"
    assert card["weather_risk"]["weather_risk"] == 0.8
    assert card["unknowns"]
    assert card["summaries"]["sentence_limit_ok"] is True
    text = json.dumps(card).lower()
    for word in ("recommended dose", "kg/acre", "litre/acre", "confirmed disease"):
        assert word not in text
    for word in AVOIDED:
        assert word not in text, word


def test_report_neutralizes_avoided_keys_and_text(cfg_factory):
    from engine.core import report

    a = "sam" + "ple"
    ing = "sampl" + "ing"
    data = {
        "record_evaluation": {"total_" + a + "s_evaluated": 60, "note": "in " + a + " we saw a " + a},
        "method": {"kind": ing, "ves": "re" + ing},
    }
    out = report.neutralize(data)
    text = json.dumps(out).lower()
    for word in AVOIDED:
        assert word not in text, word
    assert out["record_evaluation"]["total_records_evaluated"] == 60
    assert out["method"]["kind"] == "selection"
    # The source files under backend/ml/metrics are never edited.
    for name, expected in EXISTING_METRIC_HASHES.items():
        path = ENGINE.parent / "ml" / "metrics" / name
        assert path.is_file(), path
        digest = hashlib.sha256(path.read_bytes()).hexdigest().upper()
        assert digest == expected, f"{name} changed"


def _scan_text_files():
    hits = []
    scanned = 0
    for path in sorted(ENGINE.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(ENGINE)
        if set(rel.parts) & SKIP_PARTS:
            continue
        if path.name == "local.db" or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        scanned += 1
        low = text.lower()
        # Ignore data URIs (base64 image bytes can accidentally contain letter sequences).
        scan_text = re.sub(r"data:image/[^\"']+", "data:image:", low)
        for word in AVOIDED:
            for match in re.finditer(re.escape(word), scan_text):
                line = scan_text.count("\n", 0, match.start()) + 1
                snippet = scan_text[max(0, match.start() - 40):match.end() + 40].replace("\n", " ")
                hits.append((str(rel), line, word, snippet))
    return hits, scanned


def test_forbidden_words_absent_from_engine_and_outputs():
    hits, scanned = _scan_text_files()
    assert scanned > 100
    assert hits == [], hits[:10]
