"""Safe cleanup utility for generated engine artefacts.

Only deletes:
- `__pycache__` directories under `engine_dir`
- `.pytest_cache` directories under `engine_dir`
- Old `run_*` directories in `outputs/` beyond the newest `--keep N`

Refuses to delete anything outside `engine_dir` or outside those allowed targets.
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any, Dict, List


def is_allowed_target(engine_dir: Path, outputs_dir: Path, target: Path) -> bool:
    """Return True only if `target` is inside `engine_dir` and is an allowed artefact."""
    eng = engine_dir.resolve()
    out = outputs_dir.resolve()
    tgt = target.resolve()
    try:
        tgt.relative_to(eng)
    except ValueError:
        return False
    if tgt.name in ("__pycache__", ".pytest_cache") and tgt.is_dir():
        return True
    if tgt.parent == out and tgt.name.startswith("run_") and tgt.is_dir():
        return True
    return False


def safe_delete_target(engine_dir: Path, outputs_dir: Path, target: Path, *, dry_run: bool = False) -> bool:
    """Delete `target` only if it passes `is_allowed_target`, else raise PermissionError."""
    if not is_allowed_target(engine_dir, outputs_dir, target):
        raise PermissionError(f"Refusing to delete path outside allowed cleanup list: {target}")
    if not dry_run and target.exists():
        shutil.rmtree(target)
    return True


def clean_engine(cfg, *, keep: int = 3, dry_run: bool = False) -> Dict[str, Any]:
    """Delete allowed cache directories and old run folders beyond `keep`."""
    if keep < 0:
        raise ValueError("keep must be >= 0")
    eng = cfg.engine_dir.resolve()
    out = cfg.outputs_dir.resolve()
    deleted: List[str] = []

    # 1. __pycache__ and .pytest_cache under engine_dir
    for name in ("__pycache__", ".pytest_cache"):
        for cand in sorted(eng.rglob(name)):
            if cand.is_dir() and is_allowed_target(eng, out, cand):
                safe_delete_target(eng, out, cand, dry_run=dry_run)
                deleted.append(str(cand.relative_to(eng)))

    # 2. Old run_* folders in outputs/ beyond newest `keep`
    if out.is_dir():
        run_dirs = sorted(
            [d for d in out.iterdir() if d.is_dir() and d.name.startswith("run_")],
            key=lambda p: p.name,
            reverse=True,
        )
        for old in run_dirs[keep:]:
            if is_allowed_target(eng, out, old):
                safe_delete_target(eng, out, old, dry_run=dry_run)
                deleted.append(str(old.relative_to(eng)))

    return {"deleted": deleted, "kept_runs": keep, "dry_run": dry_run}
