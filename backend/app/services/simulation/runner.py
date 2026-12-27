"""Background simulation job manager, persistence, exports, and on-demand field previews."""
from __future__ import annotations

import base64
import csv
import io
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from app.services.simulation.detector import run_aerial_detector
from app.services.simulation.energy_spray import (
    evaluate_inspection_strategies,
    evaluate_treatment_strategy,
)
from app.services.simulation.generator import generate_scenario
from app.services.simulation.metrics import aggregate_scenarios, compute_scenario_record
from app.services.simulation.models import SimulationConfig, apply_preset

SIM_PIPELINE_VERSION = "1.0.0"


class SimulationRunState:
    def __init__(self, run_id: str, cfg: SimulationConfig) -> None:
        self.run_id = run_id
        self.config = cfg
        self.status: str = "queued"  # queued | running | completed | cancelled | failed
        self.completed: int = 0
        self.failed: int = 0
        self.total: int = cfg.scenario_count
        self.started_at: float = time.perf_counter()
        self.created_at_iso: str = datetime.now(timezone.utc).isoformat()
        self.finished_at_iso: Optional[str] = None
        self.elapsed_s: float = 0.0
        self.cancel_event = threading.Event()
        self.error: Optional[str] = None
        self.scenarios: List[Dict[str, Any]] = []
        self.aggregate: Optional[Dict[str, Any]] = None


class SimulationJobManager:
    """Manages concurrent simulation runs without blocking the FastAPI event loop."""

    def __init__(self, storage_dir: Optional[Path] = None, max_workers: int = 2) -> None:
        backend_dir = Path(__file__).resolve().parents[3]
        self.storage_dir = storage_dir or (backend_dir / "simulation_runs")
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="sim-worker")
        self._runs: Dict[str, SimulationRunState] = {}
        self._lock = threading.Lock()

    def start_run(self, raw_cfg: SimulationConfig) -> SimulationRunState:
        cfg = apply_preset(raw_cfg)
        run_id = f"sim_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        state = SimulationRunState(run_id, cfg)
        with self._lock:
            self._runs[run_id] = state
        self._executor.submit(self._execute_run, state)
        return state

    def _run_dir(self, run_id: str) -> Path:
        return self.storage_dir / run_id

    def _save_run_to_disk(self, state: SimulationRunState) -> None:
        rdir = self._run_dir(state.run_id)
        rdir.mkdir(parents=True, exist_ok=True)
        payload = {
            "run_id": state.run_id,
            "pipeline_version": SIM_PIPELINE_VERSION,
            "status": state.status,
            "created_at": state.created_at_iso,
            "finished_at": state.finished_at_iso,
            "elapsed_s": round(state.elapsed_s, 3),
            "completed_scenarios": state.completed,
            "failed_scenarios": state.failed,
            "total_scenarios": state.total,
            "config": state.config.model_dump(mode="json"),
            "aggregate": state.aggregate,
            "scenarios": state.scenarios,
            "error": state.error,
        }
        (rdir / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def _load_run_from_disk(self, run_id: str) -> Optional[Dict[str, Any]]:
        path = self._run_dir(run_id) / "results.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def _execute_run(self, state: SimulationRunState) -> None:
        state.status = "running"
        state.started_at = time.perf_counter()
        try:
            for idx in range(state.total):
                if state.cancel_event.is_set():
                    state.status = "cancelled"
                    break
                try:
                    truth, bgr = generate_scenario(idx, state.config)
                    det = run_aerial_detector(
                        bgr,
                        rows=truth.rows,
                        cols=truth.cols,
                        cell_size_m=truth.cell_size_m,
                        aoi_threshold=state.config.aoi_threshold,
                        max_aois=state.config.max_aois_per_field,
                        merge_distance_m=state.config.aoi_merge_distance_m,
                    )
                    insp = evaluate_inspection_strategies(truth, det.aois, state.config.drone)
                    treat = evaluate_treatment_strategy(
                        truth,
                        [a for a in det.aois if a.aoi_id in insp.visited_aoi_ids],
                        state.config,
                    )
                    rec = compute_scenario_record(truth, det, insp, treat, state.config)
                    state.scenarios.append(rec)
                    state.completed += 1
                except Exception:
                    state.failed += 1
                state.elapsed_s = time.perf_counter() - state.started_at

            if state.status != "cancelled":
                state.status = "completed"
            state.aggregate = aggregate_scenarios(state.scenarios, state.config)
            state.finished_at_iso = datetime.now(timezone.utc).isoformat()
            state.elapsed_s = time.perf_counter() - state.started_at
            self._save_run_to_disk(state)
        except Exception as exc:
            state.status = "failed"
            state.error = f"{type(exc).__name__}: {exc}"
            state.finished_at_iso = datetime.now(timezone.utc).isoformat()
            state.elapsed_s = time.perf_counter() - state.started_at
            self._save_run_to_disk(state)

    def get_status(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            st = self._runs.get(run_id)
        if st is not None:
            elapsed = (
                time.perf_counter() - st.started_at
                if st.status in ("queued", "running")
                else st.elapsed_s
            )
            return {
                "run_id": st.run_id,
                "status": st.status,
                "completed": st.completed,
                "failed": st.failed,
                "total": st.total,
                "elapsed_s": round(elapsed, 2),
                "error": st.error,
            }
        disk = self._load_run_from_disk(run_id)
        if disk is None:
            return None
        return {
            "run_id": disk["run_id"],
            "status": disk["status"],
            "completed": disk["completed_scenarios"],
            "failed": disk["failed_scenarios"],
            "total": disk["total_scenarios"],
            "elapsed_s": disk["elapsed_s"],
            "error": disk.get("error"),
        }

    def get_results(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            st = self._runs.get(run_id)
        if st is not None and st.status in ("completed", "cancelled", "failed"):
            return {
                "run_id": st.run_id,
                "pipeline_version": SIM_PIPELINE_VERSION,
                "status": st.status,
                "created_at": st.created_at_iso,
                "finished_at": st.finished_at_iso,
                "elapsed_s": round(st.elapsed_s, 3),
                "completed_scenarios": st.completed,
                "failed_scenarios": st.failed,
                "total_scenarios": st.total,
                "config": st.config.model_dump(mode="json"),
                "aggregate": st.aggregate,
                "scenarios": st.scenarios,
                "label": "Synthetic simulation — estimated, not field-validated",
            }
        return self._load_run_from_disk(run_id)

    def cancel_run(self, run_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            st = self._runs.get(run_id)
        if st is None:
            return None
        st.cancel_event.set()
        return {"run_id": run_id, "status": "cancelling"}

    def list_runs(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for p in sorted(self.storage_dir.glob("*/results.json"), reverse=True)[:20]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                out.append({
                    "run_id": d["run_id"],
                    "status": d["status"],
                    "completed_scenarios": d["completed_scenarios"],
                    "total_scenarios": d["total_scenarios"],
                    "seed": (d.get("config") or {}).get("seed"),
                    "preset": (d.get("config") or {}).get("preset"),
                    "created_at": d.get("created_at"),
                })
            except Exception:
                continue
        return out

    def get_scenario_preview(self, run_id: str, scenario_id: int) -> Optional[Dict[str, Any]]:
        res = self.get_results(run_id)
        if res is None:
            return None
        cfg = SimulationConfig(**res["config"])
        if scenario_id < 0 or scenario_id >= cfg.scenario_count:
            return None

        truth, bgr = generate_scenario(scenario_id, cfg)
        det = run_aerial_detector(
            bgr,
            rows=truth.rows,
            cols=truth.cols,
            cell_size_m=truth.cell_size_m,
            aoi_threshold=cfg.aoi_threshold,
            max_aois=cfg.max_aois_per_field,
            merge_distance_m=cfg.aoi_merge_distance_m,
        )
        insp = evaluate_inspection_strategies(truth, det.aois, cfg.drone)
        treat = evaluate_treatment_strategy(
            truth,
            [a for a in det.aois if a.aoi_id in insp.visited_aoi_ids],
            cfg,
        )
        rec = compute_scenario_record(truth, det, insp, treat, cfg)

        # Encode observed aerial image as PNG data URI
        ok, buf = cv2.imencode(".png", bgr)
        img_b64 = base64.b64encode(buf.tobytes()).decode("ascii") if ok else ""

        # Build distinct overlay grid:
        # 0=healthy_bg, 1=tp_detected, 2=missed_fn, 3=false_positive, 4=unvisited_aoi
        gt = truth.affected_mask
        pred = det.predicted_mask
        overlay = np.zeros((truth.rows, truth.cols), dtype=np.int32)
        overlay[(~gt) & pred] = 3
        overlay[gt & (~pred)] = 2
        overlay[gt & pred] = 1
        overlay[pred & (~insp.visited_mask)] = 4

        return {
            "run_id": run_id,
            "summary": rec,
            "rows": truth.rows,
            "cols": truth.cols,
            "cell_size_m": truth.cell_size_m,
            "width_m": truth.width_m,
            "height_m": truth.height_m,
            "observed_image_data_uri": f"data:image/png;base64,{img_b64}" if img_b64 else None,
            "ground_truth_grid": truth.condition_grid.tolist(),
            "initial_aoi_mask": det.initial_mask.astype(int).tolist(),
            "detected_mask": det.predicted_mask.astype(int).tolist(),
            "overlay_grid": overlay.tolist(),
            "treatment_mask": treat.treatment_mask.astype(int).tolist(),
            "route_points_m": [[round(x, 2), round(y, 2)] for x, y in insp.route_points_m],
            "aois": [
                {
                    "aoi_id": a.aoi_id,
                    "center_x_m": a.center_x_m,
                    "center_y_m": a.center_y_m,
                    "area_m2": a.area_m2,
                    "priority_score": a.priority_score,
                    "visited": a.aoi_id in insp.visited_aoi_ids,
                }
                for a in det.aois
            ],
        }

    def export_csv(self, run_id: str) -> Optional[str]:
        res = self.get_results(run_id)
        if res is None:
            return None
        scenarios = res.get("scenarios") or []
        if not scenarios:
            return ""
        buf = io.StringIO()
        fieldnames = list(scenarios[0].keys())
        writer = csv.DictWriter(buf, fieldnames=fieldnames)
        writer.writeheader()
        for row in scenarios:
            writer.writerow(row)
        return buf.getvalue()


_MANAGER: Optional[SimulationJobManager] = None
_MGR_LOCK = threading.Lock()


def get_simulation_manager() -> SimulationJobManager:
    global _MANAGER
    with _MGR_LOCK:
        if _MANAGER is None:
            _MANAGER = SimulationJobManager()
        return _MANAGER
