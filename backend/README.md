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
