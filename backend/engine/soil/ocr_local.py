"""Offline soil card OCR through a local Tesseract binary.

Tesseract is optional. When the binary is missing the function returns a
clear ``unavailable`` record and the operator can type the card in the review
page or pass manual text. Nothing is sent over the network.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

import cv2

from ..core.util import now_iso


def tesseract_command(cfg) -> Optional[str]:
    cmd = cfg.env("TESSERACT_CMD", "").strip().strip('"')
    if cmd and (Path(cmd).is_file() or shutil.which(cmd)):
        return cmd
    found = shutil.which("tesseract")
    return found or None


def tesseract_available(cfg) -> bool:
    return tesseract_command(cfg) is not None


def run_tesseract(cfg, image_bgr, *, timeout_s: Optional[float] = None) -> Dict[str, Any]:
    """Run local Tesseract on the prepared card image. Returns status + text (never raises for missing binary)."""
    out: Dict[str, Any] = {
        "provider": "tesseract",
        "mode": "local",
        "status": "unavailable",
        "origin": "offline",
        "text": "",
        "languages": list(cfg.get("soil.tesseract.languages", ["hin", "mar", "eng"])),
        "note": "",
        "checked_at": now_iso(),
    }
    cmd = tesseract_command(cfg)
    if not cmd:
        out["note"] = ("Tesseract binary is not installed (set TESSERACT_CMD or install it). "
                       "Use manual entry in the review page; no network call was made.")
        return out
    if image_bgr is None:
        out["status"] = "failed"
        out["note"] = "no prepared image"
        return out
    psm = int(cfg.get("soil.tesseract.psm", 6))
    langs = "+".join(out["languages"])
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as fh:
            tmp_path = fh.name
        cv2.imwrite(tmp_path, image_bgr)
        args = [cmd, tmp_path, "stdout", "-l", langs, "--psm", str(psm)]
        proc = subprocess.run(args, capture_output=True, timeout=timeout_s or 120.0, check=False)
        text = proc.stdout.decode("utf-8", errors="replace")
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace")[-300:]
            out.update({"status": "failed", "note": f"Tesseract exited with code {proc.returncode}: {err}".strip()})
        elif not text.strip():
            out.update({"status": "empty", "note": "Tesseract returned no text; try manual entry."})
        else:
            out.update({"status": "ok", "text": text, "note": "Local Tesseract OCR; check every value against the photo."})
    except FileNotFoundError:
        out.update({"status": "unavailable", "note": "Tesseract binary not found; use manual entry."})
    except subprocess.TimeoutExpired:
        out.update({"status": "timeout", "note": "Tesseract timed out; use manual entry."})
    except Exception as exc:  # noqa: BLE001
        out.update({"status": "failed", "note": f"{type(exc).__name__}: {exc}"})
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
    return out
