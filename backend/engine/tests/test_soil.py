from __future__ import annotations

import json
from pathlib import Path

import pytest

from conftest import ENGINE
from engine.soil import parser as parser_mod
from engine.soil import record as record_mod
from engine.soil import validate as validate_mod
from engine.store import local_db

GOLDEN = ENGINE / "tests" / "golden" / "soil_golden.json"


def _golden_cases():
    return json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]


def test_normalisation_helpers():
    assert parser_mod.to_ascii_digits("२४५") == "245"
    assert parser_mod.to_ascii_digits("३१०") == "310"
    assert parser_mod.fix_ocr_artifacts("O.48 ppm") == "0.48 ppm"
    assert parser_mod.fix_ocr_artifacts("l.2 dS/m") == "1.2 dS/m"
    assert parser_mod.fix_ocr_artifacts("6.I ppm") == "6.1 ppm"
    norm = parser_mod.normalize_text("pH 7,8 Neutral\nEC 0,42 dS/m")
    assert "7.8" in norm and "0.42" in norm


@pytest.mark.parametrize("case", _golden_cases(), ids=lambda c: c["id"])
def test_golden_cases_parse_and_validate(cfg_factory, case):
    cfg = cfg_factory(soil=False)
    parsed = parser_mod.parse_text(cfg, case["text"])
    assert parsed["recognised_count"] == 12 - len(case["missing"])
    assert parsed["missing"] == case["missing"]
    for param, expected in case["expected"].items():
        row = parsed["values"][param]
        if expected is None:
            assert row["value"] is None
        else:
            assert row["value"] == pytest.approx(expected), (param, row)
            if param not in case.get("rating_missing", []):
                assert row["rating"] is not None, (param, row)
    for key, expected in case["metadata"].items():
        assert parsed["metadata"][key] == expected
    assert parsed["personal_lines_removed"] == case["personal_lines_removed"]
    for token in case["redacted_must_not_contain"]:
        assert token not in parsed["text_redacted"]

    validation = validate_mod.validate_parsed(cfg, parsed)
    assert validation["flags_count"] == len(case["flags"]), [f["id"] for f in validation["flags"]]
    for flag_id in case["flags"]:
        assert flag_id in validation["flag_ids"]
    if not case["flags"]:
        assert validation["review_required"] is False
        assert validation["all_present"] is True
        assert all(r["confidence"] == "high" for r in validation["rows"])
    else:
        assert validation["review_required"] is True
        assert "STARTING VALUES" in validation["ranges_status"]


def test_parser_reads_hindi_synonyms_and_ratings(cfg_factory):
    cfg = cfg_factory(soil=False)
    syn = parser_mod.load_synonyms(cfg)
    zinc_hi = syn["parameters"]["Zn"]["hi"][0]
    low_hi = syn["rating_synonyms"]["low"][4]
    text = f"{zinc_hi} 0.48 ppm {low_hi}"
    parsed = parser_mod.parse_text(cfg, text)
    row = parsed["values"]["Zn"]
    assert row["value"] == pytest.approx(0.48)
    assert row["unit"] == "ppm"
    assert row["rating"] == "Low"
    assert len(parsed["missing"]) == 11 and "Zn" not in parsed["missing"] and "N" in parsed["missing"]


def test_validation_flags_confidence_medium_for_missing_unit(cfg_factory):
    cfg = cfg_factory(soil=False)
    parsed = parser_mod.parse_text(
        cfg,
        "N 245 Low\nP 18 kg/ha Medium\nK 310 kg/ha High\nS 9.2 ppm Low\nZn 0.48 ppm Low\nFe 6.1 ppm Medium\n"
        "Cu 1.2 ppm Medium\nMn 7.4 ppm Medium\nB 0.41 ppm Low\npH 7.8 Neutral\nEC 0.42 Normal\nOC 0.58 % Medium",
    )
    validation = validate_mod.validate_parsed(cfg, parsed)
    # N has a value and rating but no unit; EC has rating but no unit (unit optional).
    by_param = {r["param"]: r for r in validation["rows"]}
    assert by_param["N"]["confidence"] == "medium"
    assert "N:unit_missing" in validation["flag_ids"]
    assert by_param["EC"]["confidence"] == "high"
    assert validation["all_present"] is True


def test_manual_json_path_matches_validation(cfg_factory):
    cfg = cfg_factory(soil=False)
    manual = {
        "metadata": {"card_number": "SHC-2026-009", "test_date": "2026-10-30"},
        "values": {
            "N": {"value": 245, "unit": "kg/ha", "rating": "Low"},
            "P": {"value": 18, "unit": "kg/ha", "rating": "Medium"},
            "K": {"value": 310, "unit": "kg/ha", "rating": "High"},
            "S": {"value": 9.2, "unit": "ppm", "rating": "Low"},
            "Zn": {"value": 0.48, "unit": "ppm", "rating": "Low"},
            "Fe": {"value": 6.1, "unit": "ppm", "rating": "Medium"},
            "Cu": {"value": 1.2, "unit": "ppm", "rating": "Medium"},
            "Mn": {"value": 7.4, "unit": "ppm", "rating": "Medium"},
            "B": {"value": 0.41, "unit": "ppm", "rating": "Low"},
            "pH": {"value": 7.8, "unit": None, "rating": "Neutral"},
            "EC": {"value": 0.42, "unit": "dS/m", "rating": "Normal"},
            "OC": {"value": 0.58, "unit": "%", "rating": "Medium"},
        },
    }
    parsed = parser_mod.parsed_from_manual_json(cfg, manual)
    assert parsed["recognised_count"] == 12
    validation = validate_mod.validate_parsed(cfg, parsed)
    assert validation["flags_count"] == 0, validation["flags"]
    assert validation["all_present"] is True


def test_draft_is_not_used_until_confirmed(tmp_path, cfg_factory, synthetic_inputs):
    cfg = cfg_factory(soil=False)
    card_path = cfg.records_dir / "soil_card.json"
    assert not card_path.exists()
    case = _golden_cases()[0]
    draft = record_mod.create_draft(cfg, synthetic_inputs["full"], manual_text=case["text"], draft_id="draft_unit_1")
    assert draft["status"] == "draft_ready"
    assert draft["confirmed"] is False
    assert draft["ocr"]["provider"] == "manual_text"
    assert draft["ocr"]["origin"] == "entered"
    assert draft["validation"]["flags_count"] == 0
    assert (cfg.store_dir / "soil_drafts" / "draft_unit_1" / "draft.json").is_file()
    # A draft never writes the confirmed record or the soil card row.
    assert not card_path.exists()
    conn = local_db.connect(cfg.db_path)
    try:
        assert local_db.get_soil_card(conn) is None
    finally:
        conn.close()

    # Confirmation requires the explicit "I checked this" tick.
    with pytest.raises(PermissionError):
        record_mod.confirm_draft(cfg, "draft_unit_1", checked=False)
    assert not card_path.exists()

    res = record_mod.confirm_draft(cfg, "draft_unit_1", checked=True)
    assert res["status"] == "confirmed"
    assert res["values_count"] == 12
    assert card_path.is_file()
    card = json.loads(card_path.read_text(encoding="utf-8"))
    assert card["status"] == "confirmed"
    assert card["origin"] == "entered"
    assert card["values"]["N"]["value"] == 245
    assert card["values"]["Zn"]["value"] == pytest.approx(0.48)
    assert card["confirmed_from_draft"] == "draft_unit_1"
    assert card["review"]["operator_checked"] is True
    conn = local_db.connect(cfg.db_path)
    try:
        row = local_db.get_soil_card(conn)
        assert row is not None and row["status"] == "confirmed" and row["origin"] == "entered"
    finally:
        conn.close()
    # A confirmed draft cannot be confirmed twice.
    with pytest.raises(ValueError):
        record_mod.confirm_draft(cfg, "draft_unit_1", checked=True)


def test_flagged_draft_requires_each_flag_acknowledged(cfg_factory):
    cfg = cfg_factory(soil=False)
    case = _golden_cases()[2]
    draft = record_mod.create_draft(cfg, ENGINE / "inputs" / "full_crop.jpeg", manual_text=case["text"], draft_id="draft_flagged")
    assert draft["status"] == "draft_review_required"
    flag_ids = draft["validation"]["flag_ids"]
    assert set(case["flags"]).issubset(set(flag_ids))
    with pytest.raises(ValueError):
        record_mod.confirm_draft(cfg, "draft_flagged", checked=True, acknowledged=flag_ids[:-1])
    with pytest.raises(ValueError):
        record_mod.confirm_draft(cfg, "draft_flagged", checked=True, acknowledged=flag_ids)  # S value still missing
    assert not (cfg.records_dir / "soil_card.json").exists()


def test_offline_ocr_path_records_manual_fallback(cfg_factory, monkeypatch):
    cfg = cfg_factory(soil=False)
    monkeypatch.setenv("OFFLINE_ONLY", "true")
    case = _golden_cases()[0]
    draft = record_mod.create_draft(cfg, ENGINE / "inputs" / "full_crop.jpeg", manual_json={
        "metadata": {"card_number": "SHC-2026-010"},
        "values": {
            "N": {"value": 245, "unit": "kg/ha", "rating": "Low"},
            "P": {"value": 18, "unit": "kg/ha", "rating": "Medium"},
            "K": {"value": 310, "unit": "kg/ha", "rating": "High"},
            "S": {"value": 9.2, "unit": "ppm", "rating": "Low"},
            "Zn": {"value": 0.48, "unit": "ppm", "rating": "Low"},
            "Fe": {"value": 6.1, "unit": "ppm", "rating": "Medium"},
            "Cu": {"value": 1.2, "unit": "ppm", "rating": "Medium"},
            "Mn": {"value": 7.4, "unit": "ppm", "rating": "Medium"},
            "B": {"value": 0.41, "unit": "ppm", "rating": "Low"},
            "pH": {"value": 7.8, "unit": None, "rating": "Neutral"},
            "EC": {"value": 0.42, "unit": "dS/m", "rating": "Normal"},
            "OC": {"value": 0.58, "unit": "%", "rating": "Medium"},
        },
    }, draft_id="draft_manual_json")
    assert draft["ocr"]["provider"] == "manual_json"
    assert draft["ocr"]["origin"] == "entered"
    assert draft["validation"]["flags_count"] == 0
    assert draft["origin"] == "entered"
    assert case["id"] == "clean_card"

    # Offline OCR with no typed text does not reach the network and leaves values missing.
    off = record_mod.create_draft(cfg, ENGINE / "inputs" / "full_crop.jpeg", offline=True, draft_id="draft_ocr_offline")
    assert off["ocr"]["cloud_attempted"] is False
    assert off["ocr"]["provider"] == "tesseract"
    assert off["ocr"]["mode"] == "offline"
    assert off["parsed"]["recognised_count"] == 0
    assert off["validation"]["flags_count"] > 0
    assert off["status"] == "draft_review_required"
