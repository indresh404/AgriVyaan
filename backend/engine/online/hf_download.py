"""Optional Hugging Face downloads (lazy, token from the environment only).

Used only by explicit training or backbone commands. The token is read from
``HF_TOKEN`` (or the untracked engine/.env) and is never logged or written to
any file. ``huggingface_hub`` is an optional dependency.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Optional

from engine.core.util import ensure_dir, now_iso
from engine.online.network import offline_only


def hf_available() -> bool:
    try:
        import huggingface_hub  # noqa: F401

        return True
    except Exception:  # noqa: BLE001
        return False


def download_file(cfg, repo_id: str, filename: str, dest_dir: Path | str, *, revision: Optional[str] = None,
                  repo_type: str = "model") -> Dict[str, Any]:
    """Download one file. Returns a record with origin fetched; raises on failure."""
    out: Dict[str, Any] = {
        "repo_id": repo_id, "filename": filename, "revision": revision, "repo_type": repo_type,
        "origin": "fetched", "requested_at": now_iso(), "status": "pending", "path": None,
    }
    if offline_only(cfg):
        out.update({"status": "offline", "detail": "OFFLINE_ONLY is set"})
        raise RuntimeError("OFFLINE_ONLY is set; download skipped")
    if not hf_available():
        out.update({"status": "unavailable", "detail": "huggingface_hub is not installed"})
        raise RuntimeError("huggingface_hub is not installed; install it only if downloads are wanted")
    from huggingface_hub import hf_hub_download  # lazy

    token = cfg.env("HF_TOKEN", "") or None
    dest = ensure_dir(Path(dest_dir))
    path = hf_hub_download(repo_id=repo_id, filename=filename, revision=revision, repo_type=repo_type,
                           local_dir=str(dest), token=token)
    out.update({"status": "ok", "path": str(path)})
    return out
