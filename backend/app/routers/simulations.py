"""FastAPI router for the AgriVyaan Simulation & Evaluation Lab."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse, PlainTextResponse

from app.services.simulation.models import SimulationConfig
from app.services.simulation.runner import get_simulation_manager

router = APIRouter(prefix="/simulations", tags=["simulations"])


@router.get("")
def list_simulation_runs():
    mgr = get_simulation_manager()
    return {"runs": mgr.list_runs()}


@router.post("/run", status_code=202)
def start_simulation_run(config: SimulationConfig):
    mgr = get_simulation_manager()
    state = mgr.start_run(config)
    return {
        "run_id": state.run_id,
        "status": state.status,
        "total": state.total,
        "seed": state.config.seed,
        "preset": state.config.preset.value,
    }


@router.get("/{run_id}")
def get_simulation_status(run_id: str):
    mgr = get_simulation_manager()
    st = mgr.get_status(run_id)
    if st is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Simulation run not found"}})
    return st


@router.get("/{run_id}/results")
def get_simulation_results(run_id: str):
    mgr = get_simulation_manager()
    res = mgr.get_results(run_id)
    if res is None:
        st = mgr.get_status(run_id)
        if st is not None:
            return JSONResponse(status_code=202, content=st)
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Simulation run not found"}})
    return res


@router.get("/{run_id}/scenarios/{scenario_id}")
def get_simulation_scenario_preview(run_id: str, scenario_id: int):
    mgr = get_simulation_manager()
    preview = mgr.get_scenario_preview(run_id, scenario_id)
    if preview is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Scenario not found"}})
    return preview


@router.post("/{run_id}/cancel")
def cancel_simulation_run(run_id: str):
    mgr = get_simulation_manager()
    out = mgr.cancel_run(run_id)
    if out is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Simulation run not found"}})
    return out


@router.get("/{run_id}/export")
def export_simulation_run(run_id: str, format: str = Query(default="csv", pattern="^(csv|json)$")):
    mgr = get_simulation_manager()
    if format == "json":
        res = mgr.get_results(run_id)
        if res is None:
            raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Simulation run not found"}})
        return JSONResponse(
            content=res,
            headers={"Content-Disposition": f'attachment; filename="{run_id}_results.json"'},
        )
    csv_text = mgr.export_csv(run_id)
    if csv_text is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Simulation run not found"}})
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{run_id}_scenarios.csv"'},
    )
