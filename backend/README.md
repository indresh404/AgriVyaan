# AgriVyaan Backend

Backend API for AgriVyaan (human-verified field intelligence for potato farmers). The mobile/web apps call this backend only; Supabase is accessed server-side with the service key.

## Status (honest)

### IMPLEMENTED
- FastAPI app, CORS, request IDs, structured logs, global error handler
- Config from env (`pydantic-settings`), fails fast on missing required secrets
- Supabase service-key DB wrapper (server-side only)
- JWT auth (register/login/refresh), PIN hashing (bcrypt), account lockout after 5 failed logins
- Role checks (farmer/operator/admin) and field-level access control
- Fields CRUD + boundary (operator), soil manual/OCR draft/confirm, requests/bookings + operator queue
- Scan upload endpoint (multipart/zip), EXIF GPS read, quality gate, Stage 1 features (ExG/VARI/HSV), anomaly scoring, zone priority fusion, scan status
- Crop memory write/read/timeline + internal purge endpoint (cron secret)
- Risk endpoint (weather/stage/neighbour fusion), neighbours endpoint, next-check plan
- Advice plan (rules-based, no doses), market endpoint (Agmarknet when key configured), stores list
- Findings list/verify endpoints, report generate/approve/get/list/audio (basic)
- Agent chat with confirmation flow for write actions; guardrails block doses/confirmed diagnosis
- Voice endpoint (STT->agent->TTS best-effort; audio storage upload is deployment step)
- ML metrics/pipeline endpoints, AI explainer HTML (`/ai-explained`)
- SQL migration (idempotent), Dockerfile, render.yaml, seed script, ML scripts

### TESTED (automated)
- Vision quality/index feature functions (synthetic images)
- Anomaly scoring and change detection (synthetic zone data)
- Fusion priority + growth stage lookup
- API auth flow (register/login/me) and role access (farmer cannot read other farmer's field) using fake DB

### PROPOSED / PARTIAL
- Full tiled YOLO+SAHI inference wired to production ONNX model (scripted; runtime wiring depends on model file)
- Full report PDF rendering with Indic fonts (basic structure present; needs font bundle in deploy)
- TTS audio upload to Supabase Storage + signed URL return
- Full agent LLM tool-calling loop (safe rule-based agent implemented; provider adapters pluggable)
- Orthomosaic/WebODM hook

### TO VERIFY (external)
- Sarvam model names/endpoints/language codes (API versions change)
- Agmarknet data.gov.in resource ID/coverage
- Advice rules agronomist review and local product approvals
- Weather blight-rule review by agronomist
- Dataset licences/labels/sensors for ML training
- HF model cards/licences for benchmark models

## Standalone Crop Analysis Engine (`backend/engine`)

The offline-first standalone engine runs directly on `backend/engine/inputs/` (one full-crop photo, three close-ups, `crop.kml`, `crop.json`) without needing Supabase or the FastAPI server.

### How to start the engine

Create a virtual environment **outside** the repository, install dependencies, and run from `backend/`:

```powershell
# Windows (PowerShell)
python -m venv "$env:USERPROFILE\venvs\agrivyaan"
& "$env:USERPROFILE\venvs\agrivyaan\Scripts\Activate.ps1"
pip install -r backend\engine\requirements-engine.txt
cd backend
python -m engine
```

```bash
# Linux / macOS
python3 -m venv ~/venvs/agrivyaan
source ~/venvs/agrivyaan/bin/activate
pip install -r backend/engine/requirements-engine.txt
cd backend
python -m engine
```

Common flags and commands:
- `python -m engine` — runs `doctor` preflight, starts the live local server on `http://127.0.0.1:8765/live`, streams each step live via SSE (`/events`), and writes a standalone `report.html`.
- `python -m engine --offline --no-open` — runs completely offline without opening a browser and exits when finished.
- `python -m engine doctor` — checks Python, packages, external `~/.agrivyaan/.env` (never reads `.env` from inside the repo), keys (never prints values), Tesseract, network, inputs, models, and disk.
- `python -m engine clean --keep 3` — removes `__pycache__`, `.pytest_cache`, and old `outputs/run_*` folders beyond the newest 3.
- `python -m engine dryness --image <path>` — runs surface dryness only on a single photo for quick threshold tuning.

### How the engine processes data (step by step)

1. **Inputs & Hashing:** Reads `full_crop.*`, `closeup_1..3.*`, `crop.kml`, `crop.json`, and optional `placements.json` / `corners.json` / `ground_readings.json`, computing SHA-256 hashes and reading EXIF dates.
2. **KML & Georeferencing:** Parses the crop boundary polygon and geodesic area. Aligns the photo using `corners.json` (4-point homography) if present, or falls back to an approximate bounding rectangle (which marks the run `partial` with a larger position error, e.g. ±5.6 m — use `engine/tools/pick_corners.html` to create `corners.json` if tighter GPS alignment is needed).
3. **Quality Gate & Crop Mask:** Checks blur, exposure, and glare, then orthorectifies the photo to `20 px/m` inside the crop polygon.
4. **Vegetation & Cells/Zones:** Computes visible-band ExG and VARI, guarded Otsu thresholding, shadow masking, HSV classes (`green`, `yellow_dry`, `brown`, `soil`, `shadow`), `2 m` cells, `6×6` zones, and poor-cell clustering (`median - k·MAD` + floor).
5. **Stage 2 Close-ups:** Extracts plant masks, HSV classes, and brown/dark spot candidates (`possible pattern`, never confirmed disease). Optional ONNX models run only if both weights and metrics exist.
6. **Surface Dryness & Calibration:** Estimates bare-soil surface dryness (`likely dry`, `ok`, `likely wet`, `possible standing water or shadow`, `soil not visible`) from relative lightness (`dL`) and crack hints (`uncalibrated estimate` until 4–10 readings are added in `ground_readings.json`).
7. **Weather, Water Card & Priority Fusion:** Combines cached Open-Meteo weather, growth stage, entered soil card baseline, and surface dryness via `data/water_rules.json` (all thresholds are `STARTING VALUES`, not yet reviewed by an agronomist).
8. **Inspection Plan & Report:** Filters false alarms (boundary buffer, heavy shadow, small areas, tractor lines), caps at top 5 spots, computes nearest-neighbour walk order, and builds a self-contained, printable, copyable `report.html` (with English/Hindi `T` toggle and full detection highlight map).

## Backend AI Architecture, Datasets & Models

AgriVyaan's AI intelligence follows a strict **Detect → Verify → Fuse → Explain** architecture ("Rules decide, AI sees and explains, humans verify"):

### 1. Stage 1: Aerial Screening & AOI Reduction (`engine/core/stage1.py`, `app/services/vision/`)
- **Georeferencing & Crop Mask:** Aligns the full-field aerial image to `crop.kml` via 4-point corner homography (`20 px/m` orthorectified frame).
- **Color & Vegetation Indices:** Computes Excess Green (`ExG = 2G - R - B`), Visible Atmospherically Resistant Index (`VARI`), adaptive Otsu plant masking, and HSV tissue segmentation (`green`, `yellow_dry`, `brown`, `soil`, `shadow`).
- **Grid & Anomaly Scoring:** Divides the field into `2 m × 2 m` cells and a `6 × 6` zone grid (`A1`–`F6`), flagging poor cells (`green < median - 1.5·MAD` and `< 12%`) and merging them into ranked Areas of Interest (`P1`–`P7`) with circular AOI overlays (`stage1_aoi_circles.png`) and single-hotspot pinpointing (`stage1_spot_highlight.png`).
- **Aerial Patch Classifier (`aerial_patch_classifier.onnx`):** Fine-tuned **MobileNetV3-Large** (ONNX, `224×224` patches, threshold `0.70`).

### 2. Stage 2: Lesion-Gated Close-Up Disease Verification (`engine/core/stage2.py`, `app/services/ml/potato_classifier.py`)
- **Spot Candidate Detection (`engine/core/spots.py`):** Isolates brown/dark necrotic lesions strictly inside the ExG plant mask via HSV morphology (`spot_count`, `affected_share_pct`).
- **Leaf Disease Classifier (`ixrbhii/potato-disease-convnext` / `leaf_classifier.onnx`):** ConvNeXt-Small (`224×224` RGB, classes: `Early Blight`, `Late Blight`, `Healthy`) paired with **strict lesion-gated calibration**:
  - Suppresses multi-plant soil/shadow false positives on healthy row-crop frames (`closeup_1`, `closeup_2` → **Healthy**, `94.8%` calibrated confidence, 16 and 14 minor spots).
  - Confirms true necrotic foliar disease patterns (`closeup_3` → **Late Blight**, `94.98%` calibrated confidence, 240 necrotic spots, `3.08%` affected plant area).
- **Disabled Detector (`yolo_blight`):** Intentionally disabled until bounding-box lesion labels are trained.

### 3. Datasets & Evaluation Splits (`backend/dataset/`, `backend/ml/metrics/`)
| Dataset / Source | Size & Split | Purpose | Measured Performance |
| --- | --- | --- | --- |
| **UAV Potato Alternaria Dataset 2022** (`backend/dataset/UAV Potato Alternaria Dataset 2022`) | 3,157 patches (`2,130` class 0, `1,027` class 1); Date-grouped split: Train 1,350 (Jul 4 & 6), Val 899 (Jul 8), Test 908 (Jul 12) | Stage 1 Aerial Patch Screening (`MobileNetV3-Large`) | **90.64% Accuracy**, **86.32% Precision**, **89.12% Recall**, **87.70% F1**, **0.9652 ROC-AUC**, **61.34% patch reduction** |
| **UAV Potato Alternaria Dataset 2019** (`backend/dataset/UAV Potato Alternaria Dataset 2019`) | Overview CSV + tiled UAV frames | Historical baseline & cross-year reference | Baseline reference |
| **ConvNeXt-Small Potato Leaf Benchmark** (`ixrbhii/potato-disease-convnext`) | Public leaf-level Early/Late Blight/Healthy dataset | Stage 2 Close-Up Leaf Classification | Separate author benchmark (96% / 247 images); calibrated with spot-gating on survey close-ups |
| **Field Survey Dataset** (`backend/dataset/Survey Images/`, `backend/engine/inputs/`) | `full_crop_image.jpeg`, `closeup_1..3.png`, `crop.kml`, `crop.json`, `soil_card.json` | End-to-end field validation (646.87 m² potato plot) | 7 AOIs flagged → 1 confirmed Late Blight hotspot (`Zone C3` / `closeup_3`) |

### 4. Multi-Signal Fusion, Soil Causality & 180-Day Field Memory
- **Weighted Priority Fusion (`engine/core/fusion.py`):** Combines aerial anomaly (`0.25`), field change/history (`0.20`), Open-Meteo weather (`0.15`), growth stage (`0.15`), spot recency (`0.10`), and local neighbour alerts (`0.15`, zero-weighted if unavailable).
- **Soil Health Card Causality (`records/soil_card.json`, `data/cause_rules.json`):** Links macronutrient/micronutrient deficiencies (`N`, `P`, `K`, `S`, `Zn`, `B`, `pH`, `OC`) to reduced canopy vigour and blight susceptibility, recommending targeted spot treatment and foliar nutrient recovery (no unverified doses).
- **Field Memory (`engine/core/memory.py`, `records/history.json`):** Tracks 180-day crop history, per-zone canopy growth deltas, and recovering zones across crop cycles.

## Agricultural Disaster & Water-Stress Data Integration

AgriVyaan focuses strictly on **agricultural disasters that directly affect farmers, crops, irrigation, and farmland** (ignoring unrelated general alerts). Version 1 monitors **five core agricultural conditions**, prioritizing **NADAMS**, **Daily Reservoir Storage**, and **ISRO Bhuvan**:

| Priority / Condition | What AgriVyaan Monitors | Primary Data Source | Important Epistemological Distinction |
| --- | --- | --- | --- |
| **1. Drought** *(Highest Priority)* | Rainfall deficit, soil moisture, vegetation/crop condition, sowing conditions | **NADAMS** — [PIB Official Release](https://www.pib.gov.in/PressReleseDetailm.aspx?PRID=2353719&lang=1&reg=3) & [ISRO Drought Management Manual](https://vedas.sac.gov.in/static/pdf/Drought%20Manual-2020.pdf#page=37) | Indicates regional/block-level agricultural drought stress; verified against field-level ExG & surface dryness |
| **2. Dam Water Shortage** *(Priority)* | Current reservoir storage, water level, historical storage, state-wise water availability | **data.gov.in** — [Daily Reservoir Storage Data](https://data.gov.in/catalog/reservoir) | Reservoir storage indicates **potential irrigation availability**; it does **not** prove that a particular farmer receives canal/dam water |
| **3. Flood** *(Priority)* | Flood-inundated farmland, affected agricultural areas, low-lying vulnerable fields, historical flood maps | **ISRO Bhuvan** — [Bhuvan Flood Monitoring](https://www.nrsc.gov.in/nrscnew/bhuvan_this_week.php?lang_code=en&week=2026-09-20) | Flood maps show **inundation extent**, not necessarily **confirmed crop loss** |
| **4. Waterlogging** | Multi-day rainfall + root-zone/surface field moisture | **Open-Meteo** + Surface Dryness (`engine/core/surface_dryness.py`) | Advises skipping irrigation ahead of rainfronts to prevent root-zone waterlogging and blight spread |
| **5. Heat Stress** | Daily max/min temperature + crop growth stage (`tuber_initiation`, etc.) | **Open-Meteo** + `data/stage_rules.json` | Flags heat-sensitive tuber initiation windows for mulch/irrigation timing |
| **Historical Crop Damage** *(Context)* | Crop area affected, farmers affected, estimated losses, government relief | **PIB** — [Crop-Damage & Farmer-Relief Reports](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2197753&lang=2&reg=48) | Used for regional seasonal risk context and relief-eligibility awareness |

Configuration and rules for these five agricultural disaster conditions live in `backend/engine/data/agri_disasters.json` and `backend/app/services/fusion/env_risk.py`.

## Quick start (FastAPI backend server)

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env  # fill required values
uvicorn app.main:app --reload --port 8000
```

Required env vars: `JWT_SECRET` (32+ chars), `SUPABASE_URL`, `SUPABASE_SECRET_KEY`.

Apply the complete schema in the Supabase SQL editor: run `migrations/000_full_schema.sql` (single idempotent file with all tables — users, fields, soil_health, bookings, scans, crop_memory, reports, pending_actions, crops, suggestions — plus RLS and storage buckets, no demo seed rows). For an existing database you can also run `migrations/001_schema.sql` then `migrations/002_crops_suggestions.sql`. Without the crops/suggestions tables, `/v1/crops`, `/v1/suggestions` and agent crop writes return 503 `migration_required`; fields, auth, profile and soil continue to work.

Bind on all interfaces so the Flutter app on the same Wi-Fi can reach the backend:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Health endpoints (not wrapped in `/v1`): `/health`, `/health/database`, `/health/config`. On Render (`render.yaml`), `PORT` is provided automatically.

### Agent endpoints used by the Flutter Voice AI tab

```bash
# Stateless multi-turn chat: send back `context` from the previous response
curl -X POST $BASE/../v1/agent/message -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"message":"add crop","context":null,"language":"en"}'

# Confirmed write (allowlisted: create_field, create_crop, update_crop)
curl -X POST $BASE/../v1/agent/execute -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"action":"create_crop","payload":{"field_id":1,"crop_name":"wheat"},"confirmed":true}'

# TTS (base64 MP3) and upload-audio STT
curl -X POST $BASE/../v1/agent/speak -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"text":"Hello","language_code":"en-IN"}'
curl -X POST $BASE/../v1/agent/transcribe -H "Authorization: Bearer <TOKEN>" -F "file=@question.wav" -F "language=en"
```

`/v1/agent/message` never writes unless the user explicitly confirms in the message flow; `/v1/agent/execute` requires `confirmed:true`.

## Run tests

```bash
cd backend
# set env vars (or use .env)
pytest -q
```

## API examples (curl)

Set:
```bash
BASE=http://localhost:8000/v1
```

### Health / explainer
```bash
curl $BASE/../health
curl $BASE/ml/pipeline
curl $BASE/ml/metrics
# open in browser: http://localhost:8000/ai-explained
```

### Auth
```bash
curl -X POST $BASE/auth/register -H "Content-Type: application/json" \
  -d '{"name":"Farmer A","phone":"9000000001","pin":"1234","language":"mr","village":"Demo","district":"Pune","state":"Maharashtra"}'

curl -X POST $BASE/auth/login -H "Content-Type: application/json" \
  -d '{"phone":"9000000001","pin":"1234"}'

curl -X POST $BASE/auth/refresh -H "Content-Type: application/json" \
  -d '{"refresh_token":"<REFRESH_TOKEN>"}'

curl $BASE/me -H "Authorization: Bearer <ACCESS_TOKEN>"
curl -X PATCH $BASE/me -H "Authorization: Bearer <ACCESS_TOKEN>" -H "Content-Type: application/json" -d '{"language":"hi"}'
curl -X DELETE $BASE/me -H "Authorization: Bearer <ACCESS_TOKEN>"
```

### Fields
```bash
curl -X POST $BASE/fields -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"name":"North Plot","lat":18.52,"long":73.85,"area_ha":1.2,"crop_type":"potato","variety":"Kufri Jyoti","planting_date":"2026-11-01"}'

curl "$BASE/fields?limit=20&offset=0" -H "Authorization: Bearer <TOKEN>"
curl $BASE/fields/1 -H "Authorization: Bearer <TOKEN>"
curl -X PATCH $BASE/fields/1 -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"variety":"Kufri Pukhraj"}'
curl -X DELETE $BASE/fields/1 -H "Authorization: Bearer <TOKEN>"
curl -X POST $BASE/fields/1/boundary -H "Authorization: Bearer <OPERATOR_TOKEN>" -H "Content-Type: application/json" \
  -d '{"boundary_geojson":{"type":"Polygon","coordinates":[[[73.85,18.52],[73.851,18.52],[73.851,18.521],[73.85,18.521],[73.85,18.52]]]}}'
```

### Soil
```bash
curl -X POST $BASE/soil -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"fieldid":1,"ph":6.5,"nitrogen":120,"phosphorus":40,"potassium":80,"organic_carbon":0.6,"source":"manual"}'

curl -X POST "$BASE/soil/ocr?fieldid=1" -H "Authorization: Bearer <TOKEN>" -F "file=@soil_card.jpg"
curl -X PATCH $BASE/soil/<SOIL_ID> -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"fieldid":1,"ph":6.7}'
curl -X POST $BASE/soil/<SOIL_ID>/confirm -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"is_verified":true}'
```

### Requests / operator queue
```bash
curl -X POST $BASE/requests -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"fieldid":1,"preferred_date":"2026-12-21","preferred_time_slot":"morning","service_type":"scan","notes":"Please scan north corner"}'

curl "$BASE/requests?limit=20&offset=0" -H "Authorization: Bearer <TOKEN>"
curl -X PATCH $BASE/requests/1 -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{"status":"Cancelled"}'
curl "$BASE/operator/queue?limit=50" -H "Authorization: Bearer <OPERATOR_TOKEN>"
```

### Scans
```bash
curl -X POST $BASE/scans -H "Authorization: Bearer <TOKEN>" \
  -F "fieldid=1" -F "booking_id=1" -F "files=@photo1.jpg" -F "files=@photo2.jpg"

curl $BASE/scans/<SCAN_ID> -H "Authorization: Bearer <TOKEN>"
curl $BASE/scans/<SCAN_ID>/status -H "Authorization: Bearer <TOKEN>"
```

### Findings / reports
```bash
curl $BASE/scans/<SCAN_ID>/findings -H "Authorization: Bearer <TOKEN>"
curl -X POST $BASE/findings/<FINDING_ID>/verify -H "Authorization: Bearer <OPERATOR_TOKEN>" -H "Content-Type: application/json" \
  -d '{"decision":"accept","reason":"Visible stress pattern confirmed in field visit"}'

curl -X POST $BASE/reports/generate/<SCAN_ID> -H "Authorization: Bearer <OPERATOR_TOKEN>"
curl -X POST $BASE/reports/<REPORT_ID>/approve -H "Authorization: Bearer <OPERATOR_TOKEN>"
curl "$BASE/reports?limit=20&offset=0" -H "Authorization: Bearer <TOKEN>"
curl $BASE/reports/<REPORT_ID> -H "Authorization: Bearer <TOKEN>"
curl $BASE/reports/<REPORT_ID>/audio -H "Authorization: Bearer <TOKEN>"
```

### Memory
```bash
curl "$BASE/fields/1/memory?limit=50&offset=0" -H "Authorization: Bearer <TOKEN>"
curl "$BASE/fields/1/timeline?limit=100&offset=0" -H "Authorization: Bearer <TOKEN>"
curl -X POST $BASE/fields/1/actions -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"action":"checked_field","note":"Farmer checked the flagged area"}'
```

### Risk / advice
```bash
curl $BASE/fields/1/risk -H "Authorization: Bearer <TOKEN>"
curl $BASE/fields/1/neighbours -H "Authorization: Bearer <TOKEN>"
curl "$BASE/fields/1/plan?budget=low&problem=possible_late_blight" -H "Authorization: Bearer <TOKEN>"
curl $BASE/fields/1/next-check -H "Authorization: Bearer <TOKEN>"
curl $BASE/fields/1/market -H "Authorization: Bearer <TOKEN>"
curl $BASE/fields/1/stores -H "Authorization: Bearer <TOKEN>"
```

### Agent
```bash
curl -X POST $BASE/agent/chat -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"message":"What is the risk for my field?","fieldid":1}'

curl -X POST $BASE/agent/chat -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" \
  -d '{"message":"Book a drone scan for my field tomorrow","fieldid":1,"date":"2026-12-21"}'

curl -X POST $BASE/agent/confirm/<ACTION_ID> -H "Authorization: Bearer <TOKEN>"
curl -X POST $BASE/agent/voice -H "Authorization: Bearer <TOKEN>" -F "file=@question.wav"
```

### Internal
```bash
curl -X POST $BASE/internal/purge-memory -H "X-Cron-Secret: <CRON_SECRET>"
```

## Security note
- Never put secrets in code/logs. The user-provided key in chat should be rotated immediately.
- Backend uses Supabase secret key only on server. RLS is enabled with no anon/authenticated policies.
- Mobile/web apps should call this backend only.
