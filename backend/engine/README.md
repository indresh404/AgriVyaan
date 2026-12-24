# AgriVyaan Standalone Engine (backend/engine)

Offline-first crop analysis engine. Runs from command line, writes run artifacts, and builds a self-contained HTML report.

## Quick run (PowerShell)

```powershell
cd "D:\college\PROJECTS\AGRIVYAAN PROJECT\AgriVyaan\backend"
$env:PYTHONIOENCODING='utf-8'

# 1) Analyze real inputs (offline, online, or both — default: both)
.\.venv\Scripts\python.exe -m engine.cli analyze --mode both

# 2) Build/rebuild report for a run
.\.venv\Scripts\python.exe -m engine.cli report --run engine\outputs\<run_id>

# 2b) Print full AI data collection + processing breakdown & open report.html
.\.venv\Scripts\python.exe -m engine.cli ai-report --open

# 3) Open report
start .\engine\outputs\<run_id>\report.html

# 4) Optional local viewer server (localhost only, supports "Get live data")
.\.venv\Scripts\python.exe -m engine.cli serve
# open http://127.0.0.1:8765/

# 5) Export sanitised assets to the web presentation
.\.venv\Scripts\python.exe -m engine.cli export-web --run <run_id> --to ..\web_application\public\presentation

# 6) Run engine tests
.\.venv\Scripts\python.exe -m pytest engine\tests -q
```

## Main commands

```powershell
cd backend
$env:PYTHONIOENCODING='utf-8'

# Analyze survey inputs
.\.venv\Scripts\python.exe -m engine.cli analyze

# Fetch weather online (separate step; cached locally)
.\.venv\Scripts\python.exe -m engine.cli fetch-online

# Soil card OCR draft (offline/manual supported)
.\.venv\Scripts\python.exe -m engine.cli soil-ocr --image inputs\full_crop.jpeg --offline

# Confirm soil draft (after review)
.\.venv\Scripts\python.exe -m engine.cli soil-confirm --id <draft_id> --checked --acknowledge <FLAG_IDS>

# Rebuild report
.\.venv\Scripts\python.exe -m engine.cli report --run engine\outputs\<run_id>

# Status
.\.venv\Scripts\python.exe -m engine.cli status

# Serve outputs/viewer locally
.\.venv\Scripts\python.exe -m engine.cli serve

# Impact simulator (FastAPI dashboard)
.\.venv\Scripts\python.exe -m engine.cli impact-sim
# open http://127.0.0.1:8787/
```

## Inputs (real survey data)

Place files in `backend/engine/inputs/`:
- `full_crop.jpeg`
- `closeup_1.png`, `closeup_2.png`, `closeup_3.png`
- `crop.kml`
- `crop.json`
- `placements.json` (optional/manual placement helper)
- `corners.json` (optional georef corners)
- `guide_targets.json` (optional operator-selected walk-through places)

## Outputs

Each run writes to `backend/engine/outputs/<run_id>/`:
- `report.html` (self-contained, offline)
- `run.json`, `index.json`, `manifest.json`
- `stage1.json`, `stage2.json`, `weather.json`, `soil.json`, `health.json`, `change.json`, `causes.json`
- images in `images/`, crops in `crops/`
- walk-through: `guide.json`, `ground.png`, `ground_meta.json`

## Folder structure

- `core/` analysis pipeline, report, georef, guide
- `viewer/` report templates/assets
- `online/` weather fetch/cache (separate command)
- `soil/` OCR + parsing + validation
- `records/` prepared entered records
- `store/` local DB/cache
- `impact/` impact simulator (seeded, FastAPI + dashboard)
- `tests/` automated tests

## IMPLEMENTED

- Offline analyze pipeline (Stage 1/2, change, health, causes, report).
- Weather fetch-online with local cache (analyze does not fetch).
- Soil OCR draft + confirm flow; confirmed card used as baseline.
- Walk-through map section (2D) with targets, arrival, action ticks, log export.
- Manifest hashes, provenance labels (`captured`/`fetched`/`entered`).

## TESTED

- `pytest engine/tests` passes (automated unit/integration tests for georef, stage1/2, soil, weather, pipeline, ML guards, guide).

## TO VERIFY

- Field position accuracy (approx georef when corners are missing).
- Agronomy thresholds/rules (all STARTING VALUES).
- Model outputs (disabled until real trained weights + metrics; not validated on this survey).
- Impact simulator numbers are simulated projections, not actual field results.

## Notes

- No pesticide dose/brand, no yield guarantee, no confirmed disease claim.
- Weather is gridded model data, not on-farm measurement.
- Soil card is entered baseline, not current soil lab result.
