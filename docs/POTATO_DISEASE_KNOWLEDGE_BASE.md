# AgriVyaan Potato Disease Knowledge Base

## 1. Architecture
`AI Model -> Disease Prediction -> Knowledge Base Lookup -> Evidence Verification -> Disease Information Display`

The Knowledge Base never diagnoses diseases or prescribes unverified pesticides. It retrieves structured, source-attributed agricultural information for:
1. **Early Blight** (*Alternaria solani*)
2. **Late Blight** (*Phytophthora infestans*)

Initial reference data is sourced from Tamil Nadu Agricultural University (TNAU):
- https://agritech.tnau.ac.in/crop_protection/potato/potato_1.html

---

## 2. Supabase Schema & Migration
Run once in the Supabase SQL Editor (idempotent):
- [006_potato_disease_kb.sql](file:///d:/college/PROJECTS/AGRIVYAAN%20PROJECT/AgriVyaan/backend/migrations/006_potato_disease_kb.sql)
- Consolidated schema: [000_full_schema.sql](file:///d:/college/PROJECTS/AGRIVYAAN%20PROJECT/AgriVyaan/backend/migrations/000_full_schema.sql)

### Tables
- `public.crop_disease_knowledge` — Unique `(crop_name, disease_name)`, stores symptoms, pathogen survival/spread, favourable conditions, prevention, non-chemical management, and review status.
- `public.crop_disease_sources` — Stores organisation, title, URL, source type, reliability status, and notes.
- `public.crop_disease_chemical_guidance` — Separate `verification_status` (`needs_verification` vs `verified`). Historical TNAU mentions (Zineb, Captan, Mancozeb) are seeded as `is_legacy_reference = true` and `verification_status = 'needs_verification'` so they are never surfaced as active recommendations.

---

## 3. Model Label Mapping
Implemented in `backend/app/services/disease_kb.py` (`map_model_label`):
- `early_blight`, `Early Blight`, `alternaria_solani`, `potato___early_blight` -> `potato-early-blight`
- `late_blight`, `Late Blight`, `phytophthora_infestans`, `potato___late_blight` -> `potato-late-blight`
- `healthy`, `potato___healthy` -> `healthy` (no disease treatment retrieved)
- Unknown labels -> `unsupported` (never mapped to Early or Late Blight)

---

## 4. API Endpoints (`/v1/disease-kb` & `/api/disease-kb`)
- `GET /diseases` — List supported potato diseases.
- `GET /diseases/by-label/{model_label}` — Retrieve KB record from model label.
- `GET /diseases/{slug_or_id}` — Detailed record with sources and verified chemical guidance only.
- `GET /diseases/{slug_or_id}/sources` — Source provenance records.
- `GET /diseases/{slug_or_id}/chemical-guidance` — Returns verified Indian CIBRC/PPQS/CPRI records only, or `unavailable`.
- `PATCH /diseases/{disease_id}` *(Admin only)* — Update descriptions/management/review status.
- `POST /diseases/{disease_id}/sources` *(Admin only)* — Add authoritative sources.
- `PATCH /chemical-guidance/{guidance_id}/verify` *(Admin only)* — Requires `registration_reference`, `source_url`, `formulation`, `approved_application_method`, and `label_directions`.

---

## 5. Chemical Safety Policy
Chemical recommendations are suppressed (`"Chemical recommendations are currently unavailable. Please consult an authorised agricultural expert."`) unless an admin verifies current Indian registration against CIBRC (`https://cibrc.gov.in/`), PPQS (`https://ppqs.gov.in/`), or ICAR-CPRI (`https://cpri.icar.gov.in/`).

---

## 6. Adding Another Disease in the Future
1. Insert a new row in `public.crop_disease_knowledge` and `public.crop_disease_sources`.
2. Add its model label aliases to `MODEL_LABEL_MAP` in `backend/app/services/disease_kb.py`.
3. Add symptom-specific verification questions to `backend/app/services/inquiry_engine.py` if Field Inquiry integration is required.
