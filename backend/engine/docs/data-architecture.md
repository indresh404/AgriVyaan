# AgriVyaan Engine — Three-Layer Data Architecture

AgriVyaan operates offline-first on a local laptop/edge machine and syncs idempotently to the cloud when a connection and endpoint are configured.

## 1. Architecture Diagram

```
+-------------------------------------------------------------------+
| LAYER 1: LOCAL ENGINE (Offline-first)                             |
|                                                                   |
|  store/local.db (SQLite)          outputs/<run_id>/               |
|  ├─ Mirrored tables:              ├─ run.json, stage1.json, ...   |
|  │  crops, scans, findings,       ├─ report.html, audit.json      |
|  │  crop_memory, soil_health_cards├─ crops/, images/ (sha256)     |
|  │  weather_cache, reports        └─ sync/<ts>/manifest.json      |
|  └─ Local-only tables:                                            |
|     verifications, audit_events,                                  |
|     outbox, sync_state, file_map                                  |
+---------------------------------+---------------------------------+
                                  |
                  Idempotent Sync | (outbox + manifest.json)
                  UUIDs + SHA-256 | Append-only events
                                  v
+-------------------------------------------------------------------+
| LAYER 2: CLOUD DATABASE (Supabase Postgres — Shared Truth)        |
|  users, fields, crops, scans, findings, crop_memory,              |
|  soil_health, reports, verifications, audit_events                |
+---------------------------------+---------------------------------+
                                  |
                  Object Paths    | <user_id>/<crop_id>/<scan_id>/<file>
                                  v
+-------------------------------------------------------------------+
| LAYER 3: CLOUD OBJECT STORAGE (Private Supabase Buckets)          |
|  scan-images | proofs | soil-cards | report-files | models        |
+-------------------------------------------------------------------+
```

## 2. Table Mapping (Local SQLite ↔ Cloud Postgres)

| Local SQLite (`store/local.db`) | Cloud Postgres (`public.*`) | Provenance / Sync Rule |
| --- | --- | --- |
| `crops` | `crops` / `fields` | Entered metadata; UUID/key preserved |
| `scans` | `scans` | Immutable after sync (`scan_id` UUID created at capture) |
| `findings` | `findings` | Immutable after sync (`finding_id` UUID created at capture) |
| `crop_memory` | `crop_memory` | 180-day expiry (`expires_at`); measured vs entered separated by `origin` |
| `soil_health_cards` | `soil_health` | `origin: entered`; baseline only |
| `weather_cache` | *(local cache)* | `origin: fetched`; never synced as truth |
| `reports` | `reports` | Summary + `report_json` |
| `verifications` | *(proposed backend table / columns)* | Append-only decisions (`operator_status`, `reject_reason`) |
| `audit_events` | *(proposed backend table)* | Append-only hash-chained events |
| `outbox` | *(local-only)* | Transactional outbox with `idempotency_key = sha256(entity:entity_id:version)` |
| `sync_state` | *(local-only)* | Sync cursor and last attempt status |
| `file_map` | *(local-only)* | Maps `local_path` + `sha256` to `bucket` + `object_path` |

## 3. Object Storage Layout & Buckets

- **Private Buckets:** `scan-images`, `proofs`, `soil-cards`, `report-files`, `models`.
- **Object Path Convention:** `<user_id>/<crop_id>/<scan_id>/<file>`
- **Local Content-Hash Mapping:** Every binary output (survey image, close-up, crop patch, report HTML) is hashed with SHA-256 and recorded in `file_map(file_id, run_id, scan_id, local_path, sha256, bucket, object_path, created_at)`.
- **Offline IDs:** `scan_id`, `finding_id`, `verification_id`, `memory_id`, and `event_id` are UUIDs generated at capture/creation time so offline records keep the exact same IDs when synced to Postgres.

## 4. Rules for What Lives Where

1. **Scans & Findings:** Created locally at capture/analysis time (`origin: captured`). Immutable once synced.
2. **Entered Records:** Soil cards, manual placements, and `prepare_records.py` history are tagged `origin: entered` and never treated as measured scans.
3. **Verifications & Audit Events:** Append-only. Local deletion never deletes cloud rows. Conflict resolution applies events in timestamp order, and `expert_confirmed` always outranks an operator decision.
4. **Secrets:** Never stored in SQLite, `outputs/`, or the repo. Loaded only from `~/.agrivyaan/.env` or `AGRI_ENV_FILE`.
