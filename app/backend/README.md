# Agrivyaan Backend Microservices

This folder contains the backend services for **Agrivyaan - Multilingual AI Farm Intelligence System**.

## Structure

```
backend/
├── sarvam_api_server.py    # FastAPI server powering Sarvam TTS, Translation & AI Agronomist
├── run_backend.py          # Python startup runner for the backend server
├── requirements.txt        # Backend python dependencies
└── supabase_schema.sql     # Database schema and RLS policies for Supabase
```

## Setup & Running Backend

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment
Create `app/backend/.env` and set your server-side `SARVAM_API_KEY`:
```env
SARVAM_API_KEY=replace_with_your_sarvam_api_key
```
Do not put this key in the Flutter app configuration. The Flutter client calls this
backend for speech synthesis and translation.

Before building the Flutter app, copy `app/.env.example` to `app/.env` and set
`SUPABASE_URL` and `SUPABASE_ANON_KEY`. The app bundles `app/.env` as an asset;
use only the public anon key, never a service-role key.
Start the backend on port `8000`; Android emulators use `http://10.0.2.2:8000`
by default, while desktop builds use `http://127.0.0.1:8000`. Set
`SARVAM_BACKEND_URL` in `app/.env` to override this for a physical device or
deployed backend.

Run `app/supabase_schema_and_rls.sql` in the Supabase SQL Editor to add the
profile phone-number field and private soil-report storage bucket required by
registration and soil-card uploads.

### 3. Start API Server
```bash
python run_backend.py
```
Or with Uvicorn directly:
```bash
uvicorn sarvam_api_server:app --reload --port 8000
```

## API Endpoints

- `GET /`: Health check & API status
- `POST /api/tts`: Text-to-Speech audio generation using Sarvam `bulbul:v3`
- `POST /api/translate`: Multilingual translation using Sarvam `mayura:v1`
- `POST /api/chat`: AI Farmer Assistant query response generator
