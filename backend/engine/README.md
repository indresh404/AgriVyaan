# AgriVyaan Standalone Engine (`backend/engine`)

Offline-first crop analysis engine. Runs from one command, streams live progress to a local report server, and writes a self-contained, printable, copyable `report.html`.

## Quick start (one command)

Create your virtual environment **outside** the repository:

- **Windows (PowerShell):**
  ```powershell
  python -m venv "$env:USERPROFILE\venvs\agrivyaan"
  & "$env:USERPROFILE\venvs\agrivyaan\Scripts\Activate.ps1"
  pip install -r backend\engine\requirements-engine.txt
  ```
- **Linux / macOS:**
  ```bash
  python3 -m venv ~/venvs/agrivyaan
  source ~/venvs/agrivyaan/bin/activate
  pip install -r backend/engine/requirements-engine.txt
  ```

Run from `backend/`:

```powershell
python -m engine
```

Flags: `--offline`, `--online`, `--no-open`, `--port 8765`, `--keep 3`, `--readings engine/inputs/ground_readings.json`.

## Pipeline process

1. **Inputs & SHA-256:** Reads `inputs/full_crop.*`, `closeup_1..3.*`, `crop.kml`, `crop.json`, and optional `corners.json` / `placements.json` / `ground_readings.json`.
2. **KML & Georef:** Parses geodesic area and aligns the photo. Without `corners.json`, uses approximate bounding-box placement (the run is marked `partial` with larger position error; use `tools/pick_corners.html` to generate `corners.json` for tighter alignment).
3. **Stage 1 & Stage 2:** Quality gate, orthorectification, ExG/VARI/HSV classes, `2 m` cells, `6×6` zones, weak-area merging, and close-up spot candidates (`possible pattern`).
4. **Surface Dryness & Calibration:** Relative bare-soil lightness (`dL`) + crack hints (`uncalibrated estimate` unless 4–10 readings exist in `ground_readings.json`).
5. **Fusion, Inspection Plan & Report:** Combines aerial anomaly, cached Open-Meteo weather, growth stage, entered soil card, and surface dryness; highlights healthy, less growth, possible pattern, dry/wet soil, standing water/shadow, and walk route on `report.html`.

## Other commands

- `python -m engine doctor` — check Python, packages, external env, keys (never values), Tesseract, network, inputs, models, and disk.
- `python -m engine clean --keep 3` — remove `__pycache__`, `.pytest_cache`, and old `outputs/run_*` folders beyond the newest 3.
- `python -m engine dryness --image <file>` — run surface dryness only on a single photo.
- `python -m engine soil-ocr --image <file>` / `soil-confirm` — Soil Health Card OCR draft and review.
- `python -m engine train <build-cards|split|fit|evaluate|registry>` — optional ONNX model workflow.
- `python -m engine export-web --run <run_id>` — export sanitised assets.

## Environment variables (external `.env` only)

Copy `engine/.env.example` to `~/.agrivyaan/.env` (Windows: `%USERPROFILE%\.agrivyaan\.env`) or set `AGRI_ENV_FILE`. **Never place `.env` inside the repository.**

| Variable | Purpose | Required |
| --- | --- | --- |
| `SARVAM_API_KEY` | Cloud Soil Health Card OCR | Optional |
| `HF_TOKEN` | Gated Hugging Face downloads | Optional |
| `TESSERACT_CMD` | Path to local Tesseract binary | Optional |
| `OFFLINE_ONLY` | Force offline mode (`false` default) | Optional |
| `OPEN_METEO_BASE` | Override Open-Meteo API base | Optional |

## IMPLEMENTED

- One-command `python -m engine` with preflight `doctor`, local server (`127.0.0.1`), SSE `/events` + polling fallback, incremental `run.json`, and standalone `report.html`.
- Stage 1 inspection spots (`inspect.max_spots`, false-alarm exclusions, nearest-neighbour walk order).
- Surface dryness (`core/surface_dryness.py`, `core/dryness_fusion.py`, `core/calibration.py`, `data/water_rules.json`) with hatch-pattern overlays, `dL` histogram, decision matrix, and printable ground reading sheet.
- Printable (`@media print`), copyable (`Copy summary` / `Copy report`), bilingual (`EN / हि` + `T` key) report with zero external URLs.

## TESTED

- `pytest engine/tests -q`: unit and acceptance tests for `surface_dryness`, `dryness_fusion`, `calibration`, `inspection`, `clean`, `env`, `georef`, `stage1/2`, `soil`, `weather`, `pipeline`, `ml`, `guide`, and forbidden-word/offline checks.

## TO VERIFY

- Agronomist / KVK review of all `STARTING VALUES` in `config.yaml` and `data/*.json`.
- Field position accuracy when `corners.json` is absent.
- Surface dryness calibration against 4 to 10 real ground readings per camera and height.
- Optional ONNX models (remain disabled until trained weights + metrics files exist; not validated on this survey).

## Honest limits

Positions are approximate. One image shows one moment. Zone colours show less vegetation, not a diagnosis. History and the soil card are entered records. Surface dryness is not root-zone moisture; shadows, soil type, and canopy affect it, and thresholds are uncalibrated starting values. Weather is gridded model data. Water, stage, and blight-weather rules need agronomist or KVK review before real use.
