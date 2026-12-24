"""Configuration loader for the standalone engine.

Loads ``engine/config.yaml``, merges optional overrides (used by tests) and
exposes helper paths. Secrets are read only from environment variables or an
untracked ``engine/.env`` file and are never logged.
"""
from __future__ import annotations

import copy
import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml

DEFAULT_ENGINE_DIR = Path(__file__).resolve().parent


def _deep_merge(base: Dict[str, Any], extra: Dict[str, Any]) -> Dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def read_dotenv(path: Path) -> Dict[str, str]:
    """Parse a simple KEY=VALUE .env file without logging values."""
    values: Dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("# ") or line.startswith("##"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        if not key or not (key[0].isalpha() or key[0] == "_"):
            continue
        # strip inline comments that follow whitespace ("value   # comment")
        if "  #" in val:
            val = val.split("  #", 1)[0]
        val = val.strip().strip('"').strip("'")
        values[key] = val
    return values


class Config:
    """Dictionary wrapper with resolved engine paths."""

    def __init__(self, data: Dict[str, Any], engine_dir: Optional[Path] = None):
        self.data = data
        self.engine_dir = Path(engine_dir or DEFAULT_ENGINE_DIR).resolve()
        self.backend_dir = self.engine_dir.parent
        self._dotenv: Optional[Dict[str, str]] = None

    # -- mapping access -----------------------------------------------------
    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def __contains__(self, key: str) -> bool:
        return key in self.data

    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.data
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def section(self, name: str) -> Dict[str, Any]:
        return self.data.get(name, {}) or {}

    # -- paths --------------------------------------------------------------
    def dir(self, key: str) -> Path:
        rel = self.get(f"paths.{key}", key)
        p = Path(rel)
        return p if p.is_absolute() else (self.engine_dir / p).resolve()

    @property
    def inputs_dir(self) -> Path:
        return self.dir("inputs")

    @property
    def outputs_dir(self) -> Path:
        return self.dir("outputs")

    @property
    def store_dir(self) -> Path:
        return self.dir("store")

    @property
    def records_dir(self) -> Path:
        return self.dir("records")

    @property
    def models_dir(self) -> Path:
        return self.dir("models")

    @property
    def data_dir(self) -> Path:
        return self.dir("data")

    @property
    def viewer_dir(self) -> Path:
        return self.dir("viewer")

    @property
    def ml_metrics_dir(self) -> Path:
        return self.dir("ml_metrics")

    @property
    def app_data_dir(self) -> Path:
        return self.dir("app_data")

    @property
    def db_path(self) -> Path:
        return self.store_dir / "local.db"

    @property
    def cache_dir(self) -> Path:
        return self.store_dir / "cache"

    # -- environment --------------------------------------------------------
    def env_file_values(self) -> Dict[str, str]:
        if self._dotenv is None:
            values = self.backend_dir / ".env"  # e.g. existing backend secrets (untracked)
            merged: Dict[str, str] = {}
            if values.is_file():
                merged.update(read_dotenv(values))
            merged.update(read_dotenv(self.engine_dir / ".env"))
            self._dotenv = merged
        return self._dotenv

    def env(self, name: str, default: str = "") -> str:
        """Environment variable > engine/.env > backend/.env > default."""
        val = os.environ.get(name)
        if val is not None and val != "":
            return val
        file_val = self.env_file_values().get(name, "")
        if file_val != "":
            return file_val
        return default

    def env_flag(self, name: str, default: bool = False) -> bool:
        raw = self.env(name, "true" if default else "false").strip().lower()
        return raw in {"1", "true", "yes", "on"}

    # -- misc ---------------------------------------------------------------
    def clone(self, overrides: Optional[Dict[str, Any]] = None, engine_dir: Optional[Path] = None) -> "Config":
        data = _deep_merge(self.data, overrides or {})
        return Config(data, engine_dir or self.engine_dir)

    def public_snapshot(self) -> Dict[str, Any]:
        """Config used for a run. Contains no secrets (env values are never stored in data)."""
        return copy.deepcopy(self.data)


def load_config(engine_dir: Optional[Path] = None, overrides: Optional[Dict[str, Any]] = None) -> Config:
    base = Path(engine_dir or DEFAULT_ENGINE_DIR).resolve()
    cfg_path = base / "config.yaml"
    with open(cfg_path, "r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    if overrides:
        data = _deep_merge(data, overrides)
    return Config(data, base)
