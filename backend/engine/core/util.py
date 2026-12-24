"""Shared helpers for the standalone engine."""
from __future__ import annotations

import hashlib
import importlib
import json
import math
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ENGINE_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ENGINE_DIR.parent


# ---------------------------------------------------------------------------
# time
# ---------------------------------------------------------------------------
def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def now_iso() -> str:
    return now_utc().replace(microsecond=0).isoformat()


def parse_iso(value: Any) -> Optional[datetime]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime(value.year, value.month, value.day)
    else:
        text = str(value).strip()
        if not text:
            return None
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            try:
                dt = datetime.strptime(text[:10], "%Y-%m-%d")
            except ValueError:
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def to_iso(value: Any) -> Optional[str]:
    dt = parse_iso(value)
    return dt.replace(microsecond=0).isoformat() if dt else None


def parse_date(value: Any) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d", "%d.%m.%Y", "%Y%m%d"):
        try:
            return datetime.strptime(text[:10], fmt).date()
        except ValueError:
            continue
    dt = parse_iso(text)
    return dt.date() if dt else None


def date_iso(d: Optional[date]) -> Optional[str]:
    return d.isoformat() if d else None


def days_between(a: Any, b: Any) -> Optional[float]:
    da, db = parse_iso(a), parse_iso(b)
    if not da or not db:
        return None
    return (db - da).total_seconds() / 86400.0


# ---------------------------------------------------------------------------
# JSON / files
# ---------------------------------------------------------------------------
def ensure_dir(path: Path | str) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def _json_default(obj: Any) -> Any:
    if hasattr(obj, "item"):
        try:
            return obj.item()
        except Exception:  # pragma: no cover - defensive
            pass
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, Path):
        return str(obj)
    if hasattr(obj, "tolist"):
        return obj.tolist()
    raise TypeError(f"not JSON serialisable: {type(obj).__name__}")


def write_json(path: Path | str, data: Any, *, indent: int = 2) -> Path:
    p = Path(path)
    ensure_dir(p.parent)
    text = json.dumps(data, indent=indent, ensure_ascii=False, default=_json_default)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)
    return p


def read_json(path: Path | str, default: Any = None) -> Any:
    p = Path(path)
    if not p.is_file():
        return default
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def write_text(path: Path | str, text: str) -> Path:
    p = Path(path)
    ensure_dir(p.parent)
    p.write_text(text, encoding="utf-8")
    return p


def read_text(path: Path | str, default: str = "") -> str:
    p = Path(path)
    if not p.is_file():
        return default
    return p.read_text(encoding="utf-8", errors="replace")


def rel_posix(path: Path | str, start: Path | str) -> str:
    try:
        rel = os.path.relpath(Path(path), Path(start))
    except ValueError:
        # Different drive letters on Windows: keep an absolute POSIX-style path.
        return Path(path).resolve().as_posix()
    return Path(rel).as_posix()


# ---------------------------------------------------------------------------
# hashing
# ---------------------------------------------------------------------------
def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path | str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(chunk)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def sha256_json(data: Any) -> str:
    text = json.dumps(data, sort_keys=True, ensure_ascii=False, default=_json_default)
    return sha256_bytes(text.encode("utf-8"))


# ---------------------------------------------------------------------------
# numbers / misc
# ---------------------------------------------------------------------------
def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def clamp01(value: float) -> float:
    return clamp(value, 0.0, 1.0)


def rnd(value: Any, digits: int = 4) -> Optional[float]:
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, digits)


def deep_get(data: Any, dotted: str, default: Any = None) -> Any:
    node = data
    for part in dotted.split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list):
            try:
                node = node[int(part)]
            except (ValueError, IndexError):
                return default
        else:
            return default
    return node


def deep_set(root: Dict[str, Any], dotted: str, value: Any) -> None:
    parts = dotted.split(".")
    node = root
    for part in parts[:-1]:
        node = node.setdefault(part, {})
    node[parts[-1]] = value


def unique_sorted(values: Iterable[Any]) -> List[Any]:
    return sorted(set(values))


# ---------------------------------------------------------------------------
# reuse of the existing backend services
# ---------------------------------------------------------------------------
def app_import(module_path: str):
    """Import a module from the existing backend app (reuse, do not copy)."""
    backend = str(BACKEND_DIR)
    if backend not in sys.path:
        sys.path.insert(0, backend)
    return importlib.import_module(module_path)


def load_data_json(cfg, name: str) -> Any:
    """Load a JSON file from engine/data (fallback: app/data)."""
    p = cfg.data_dir / name
    if p.is_file():
        return read_json(p)
    q = cfg.app_data_dir / name
    if q.is_file():
        return read_json(q)
    return None


class AtomicDir:
    """Context helper that is not used for outputs; kept for tests needing temp dirs."""

    def __init__(self, prefix: str = "engine_"):
        self.prefix = prefix
        self.path: Optional[Path] = None

    def __enter__(self) -> Path:
        self.path = Path(tempfile.mkdtemp(prefix=self.prefix))
        return self.path

    def __exit__(self, *exc) -> None:
        import shutil

        if self.path and self.path.exists():
            shutil.rmtree(self.path, ignore_errors=True)
