"""Per-step timing for the process timeline in the report."""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional


class StepTimer:
    """Collects one entry per step: status, duration, counts and mode.

    mode is one of: offline, online, cache, entered.
    """

    def __init__(self, slow_threshold_s: float = 30.0):
        self.slow_threshold_s = float(slow_threshold_s)
        self.steps: List[Dict[str, Any]] = []
        self._stack: List[Dict[str, Any]] = []

    @contextmanager
    def step(
        self,
        step: str,
        label: str,
        *,
        mode: str = "offline",
        counts: Optional[Dict[str, Any]] = None,
    ) -> Iterator[Dict[str, Any]]:
        entry: Dict[str, Any] = {
            "step": step,
            "label": label,
            "status": "ok",
            "duration_s": 0.0,
            "counts": dict(counts or {}),
            "mode": mode,
            "slow": False,
            "detail": "",
            "error": None,
        }
        self._stack.append(entry)
        started = time.perf_counter()
        try:
            yield entry
        except Exception as exc:  # recorded, then re-raised for the caller
            entry["status"] = "failed"
            entry["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            entry["duration_s"] = round(time.perf_counter() - started, 3)
            entry["slow"] = entry["duration_s"] > self.slow_threshold_s
            self._stack.pop()
            self.steps.append(entry)

    def add(
        self,
        step: str,
        label: str,
        *,
        status: str = "ok",
        mode: str = "offline",
        duration_s: float = 0.0,
        counts: Optional[Dict[str, Any]] = None,
        detail: str = "",
    ) -> Dict[str, Any]:
        entry = {
            "step": step,
            "label": label,
            "status": status,
            "duration_s": round(float(duration_s), 3),
            "counts": dict(counts or {}),
            "mode": mode,
            "slow": float(duration_s) > self.slow_threshold_s,
            "detail": detail,
            "error": None,
        }
        self.steps.append(entry)
        return entry

    def mark(self, entry: Dict[str, Any], *, status: Optional[str] = None, detail: Optional[str] = None,
             counts: Optional[Dict[str, Any]] = None, **extra: Any) -> None:
        """Update the entry that just finished (inside a with-block)."""
        target = entry if entry is not None else (self._stack[-1] if self._stack else None)
        if target is None:
            return
        if status is not None:
            target["status"] = status
        if detail is not None:
            target["detail"] = detail
        merged: Dict[str, Any] = {}
        if isinstance(counts, dict):
            merged.update(counts)
        merged.update(extra)
        for key, value in merged.items():
            if value is not None:
                target["counts"][key] = value

    @property
    def total_s(self) -> float:
        return round(sum(float(s["duration_s"]) for s in self.steps), 3)

    def slow_steps(self) -> List[Dict[str, Any]]:
        return [s for s in self.steps if s.get("slow")]

    def to_list(self) -> List[Dict[str, Any]]:
        return list(self.steps)
