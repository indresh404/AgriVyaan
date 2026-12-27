"""Acceptance tests: one-command offline run, offline HTML, Fog/sentence limits, clean guard, env guard."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from engine import env as env_mod
from engine.clean import safe_delete_target
from engine.config import load_config
from engine.core import report_sections as rsec


def test_env_never_reads_from_inside_repo(monkeypatch, tmp_path: Path):
    cfg = load_config()
    repo_env = cfg.engine_dir / ".env"
    # Even if AGRI_ENV_FILE points inside the repo, candidate_env_files() must reject it
    monkeypatch.setenv("AGRI_ENV_FILE", str(repo_env))
    cands = env_mod.candidate_env_files()
    assert all(p.resolve() != repo_env.resolve() for p in cands)


def test_clean_refuses_outside_allowed_list(tmp_path: Path):
    cfg = load_config()
    with pytest.raises(PermissionError):
        safe_delete_target(cfg.engine_dir, cfg.outputs_dir, cfg.inputs_dir)
    with pytest.raises(PermissionError):
        safe_delete_target(cfg.engine_dir, cfg.outputs_dir, tmp_path)


def test_plain4_sentence_length_and_fog():
    import textstat

    dry = {"usable": True, "calibrated": False, "dominant_state": "ok", "soil_visible_pct": 25.0, "cells": [], "zones": []}
    df = {"card_label": "Wait", "reason": "Surface soil looks ok.", "confidence": "some", "weather_summary": {}}
    html = rsec.surface_dryness_html(dry, df, {"calibrated": False}, {})
    en_blocks = re.findall(r'<p class="lang-en">(.*?)</p>', html)
    assert en_blocks
    for blk in en_blocks:
        for sent in re.split(r"[.!?]+", blk):
            words = sent.strip().split()
            if words:
                assert len(words) <= 8, f"Sentence too long ({len(words)} words): {sent}"
    full_en = " ".join(en_blocks)
    assert textstat.gunning_fog(full_en) <= 8.0


def test_one_command_offline_no_open():
    cfg = load_config()
    proc = subprocess.run(
        [sys.executable, "-m", "engine", "--offline", "--no-open"],
        cwd=str(cfg.backend_dir),
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    m = re.search(r"report:\s*(.+report\.html)", proc.stdout)
    assert m, proc.stdout
    rep = Path(m.group(1).strip())
    assert rep.is_file()
    html = rep.read_text(encoding="utf-8")
    assert 'id="surface-dryness"' in html
    assert 'id="inspection-plan"' in html
    assert 'id="copy-summary-btn"' in html
    assert 'id="copy-report-btn"' in html
    assert "@media print" in html
    assert html.lower().count("<script") == html.lower().count("</script>")
    assert not re.search(r'(?:src|href)=["\']https?://', html, flags=re.IGNORECASE)
