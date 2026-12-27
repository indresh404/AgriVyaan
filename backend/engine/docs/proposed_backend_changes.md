# Proposed Backend & Sync Contract Changes

> **Status:** Proposal only (`backend/app` and `backend/migrations` are NOT modified by the engine).

## 1. Proposed Sync Endpoint (`POST /v1/engine/sync`)

- **Route:** `POST /v1/engine/sync`
- **Headers:**
  - `Authorization: Bearer <supabase_jwt>`
  - `Idempotency-Key: <sha256(entity:entity_id:version)>`
  - `Content-Type: application/json`
- **Payload:**
```json
{
  "schema_version": 1,
  "outbox_id": "uuid",
  "entity": "scan | finding | verification | audit_event | report | crop_memory",
  "entity_id": "uuid-or-id",
  "op": "upsert | append",
  "payload_sha256": "sha256-hex",
  "payload": {}
}
```
- **Responses:**
  - `201 Created`: `{"inserted": 1, "duplicate": false}`
  - `200 OK`: `{"inserted": 0, "duplicate": true}` (when `Idempotency-Key` was already processed)
  - `409 Conflict` / `200 OK`: if a lower-role verification arrives after `expert_confirmed`, keep `expert_confirmed` (`ignored_lower_role: true`).
  - `503 Service Unavailable`: client retries with exponential backoff.

## 2. Proposed Presigned Object Upload (`POST /v1/engine/sync/upload-url`)

- Request: `{"bucket": "scan-images | proofs | soil-cards | report-files | models", "object_path": "<user_id>/<crop_id>/<scan_id>/<file>", "sha256": "..."}`
- Response: `{"upload_url": "...", "exists": false}` (skip upload if `exists: true`).

## 3. Proposed Schema Changes

See [proposed_schema_changes.sql](proposed_schema_changes.sql) for `findings`, `verifications`, `audit_events`, and storage buckets.
