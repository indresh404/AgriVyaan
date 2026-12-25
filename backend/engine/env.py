"""External environment loader for the AgriVyaan standalone engine.

Precedence:
1. Process environment variables (`os.environ`)
2. The file named by `AGRI_ENV_FILE` (if outside the repository)
3. `~/.agrivyaan/.env` (on Windows `%USERPROFILE%\\.agrivyaan\\.env`)

This module NEVER reads `.env` files from inside the repository, and NEVER
logs or prints secret values.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

KNOWN_VARS: Tuple[str, ...] = (
    "SARVAM_API_KEY",
    "HF_TOKEN",
    "TESSERACT_CMD",
    "OFFLINE_ONLY",
    "OPEN_METEO_BASE",
)

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _is_inside_repo(path: Path) -> bool:
    try:
        path.resolve().relative_to(_REPO_ROOT.resolve())
        return True
    except ValueError:
        return False


def parse_env_file(path: Path) -> Dict[str, str]:
    """Parse a simple KEY=VALUE env file without logging values."""
    values: Dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if not key or not (key[0].isalpha() or key[0] == "_"):
            continue
        if "  #" in val:
            val = val.split("  #", 1)[0]
        val = val.strip().strip('"').strip("'")
        if val:
            values[key] = val
    return values


def default_user_env_path() -> Path:
    """Return `~/.agrivyaan/.env` (Windows: `%USERPROFILE%\\.agrivyaan\\.env`)."""
    home = os.environ.get("USERPROFILE") or os.environ.get("HOME")
    base = Path(home) if home else Path.home()
    return base / ".agrivyaan" / ".env"


def candidate_env_files() -> List[Path]:
    """Return external env file paths in priority order (highest first)."""
    files: List[Path] = []
    explicit = os.environ.get("AGRI_ENV_FILE", "").strip()
    if explicit:
        p = Path(explicit).expanduser()
        if not _is_inside_repo(p):
            files.append(p)
    user_env = default_user_env_path()
    if not _is_inside_repo(user_env):
        files.append(user_env)
    return files


def active_env_file() -> Optional[Path]:
    """Return the first existing external env file, or None."""
    for p in candidate_env_files():
        if p.is_file():
            return p
    return None


def load_external_env() -> Dict[str, str]:
    """Load merged values from external env files (lower priority first)."""
    merged: Dict[str, str] = {}
    for p in reversed(candidate_env_files()):
        if p.is_file():
            merged.update(parse_env_file(p))
    return merged


def get_env(name: str, default: str = "") -> str:
    """Read setting: process env > AGRI_ENV_FILE > ~/.agrivyaan/.env > default."""
    val = os.environ.get(name)
    if val is not None and val != "":
        return val
    file_val = load_external_env().get(name, "")
    if file_val != "":
        return file_val
    return default


def get_env_flag(name: str, default: bool = False) -> bool:
    raw = get_env(name, "true" if default else "false").strip().lower()
    return raw in {"1", "true", "yes", "on"}
