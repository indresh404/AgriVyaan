"""Tests for AI explainability cards and counterfactuals."""
from __future__ import annotations

from engine.core import explain as explain_mod


def test_explain_cards_and_counterfactual(synthetic_cfg):
    cfg = synthetic_cfg
    stage1 = {
        "quality": {"passed": True, "blur_score": 120.0},
        "cells": {"poor_cutoff_pct": 12.0},
        "zones": {
            "list": [
                {"zone_id": "A1", "green_pct": 50.0, "dry_pct": 10.0, "brown_pct": 2.0, "soil_pct": 5.0, "exg_mean": 25.0, "vari_mean": 0.12},
                {"zone_id": "B4", "green_pct": 10.0, "dry_pct": 45.0, "brown_pct": 20.0, "soil_pct": 15.0, "exg_mean": 5.0, "vari_mean": -0.05},
                {"zone_id": "C3", "green_pct": 35.0, "dry_pct": 20.0, "brown_pct": 8.0, "soil_pct": 10.0, "exg_mean": 18.0, "vari_mean": 0.05},
            ]
        },
        "areas": [
            {"area_id": "P1", "zone_id": "B4", "mean_green_pct": 10.0, "mean_dry_pct": 45.0, "mean_brown_pct": 20.0,
             "mean_soil_pct": 15.0, "mean_exg": 5.0, "mean_vari": -0.05, "valid_fraction": 0.85, "priority_score": 0.8},
        ],
    }
    stage2 = {"closeups": [{"closeup_id": "closeup_1", "spot_count": 3, "affected_share_pct": 4.2,
                            "quality": {"passed": True, "blur_score": 90.0},
                            "classes_pct_of_plant": {"brown_pct": 4.2, "yellow_dry_pct": 3.0, "green_pct": 92.8}}]}
    inspection = {
        "max_spots": 5,
        "spots": [{"area_id": "P1", "zone_id": "B4", "priority": 0.65, "position_error_m": 0.15}],
    }
    fusion = {
        "weights": {"anomaly": 0.25, "change": 0.20, "weather": 0.15, "stage": 0.15, "neighbour": 0.15, "recency": 0.10},
        "zones": [
            {"zone_id": "B4", "priority": 0.65, "green_pct": 10.0, "contributions": {"anomaly": 0.25, "change": 0.0, "weather": 0.12, "stage": 0.10, "soil_prior": 0.0, "recency": 0.10, "neighbour": 0.0}},
            {"zone_id": "C3", "priority": 0.35, "green_pct": 35.0, "contributions": {"anomaly": 0.10}},
            {"zone_id": "A1", "priority": 0.15, "green_pct": 50.0, "contributions": {"anomaly": 0.0}},
        ],
    }
    res = explain_mod.build_explain(
        cfg, stage1=stage1, stage2=stage2, inspection=inspection, fusion=fusion,
        weather={"status": "missing"}, change={"status": "no_history"}, soil_card=None,
    )
    assert "P1" in res["spots"]
    p1 = res["spots"]["P1"]
    assert p1["triage_score"] == 0.65
    assert p1["counterfactual"]["green_threshold_pct"] == 12
    assert len(p1["why_not_neighbours"]) == 2
    assert "closeup_1" in res["closeups"]
    assert "how_to_read" in res
