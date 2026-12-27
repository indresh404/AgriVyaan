# AgriVyaan Engine — Changes Summary

## Implemented & Tested
- **Prerequisite fixes:**
  - Surface dryness soil mask now uses HSV `SOIL` class + shadow mask (`core/surface_dryness.py`, `core/stage2.py`).
  - Weak areas smaller than `max(min_area, position_error_m^2)` are dropped (`core/areas.py`); terminal/report prompt added for `tools/pick_corners.html`.
  - Entered history (`origin: entered`) excluded from measured change and `times_seen` (`store/local_db.py`, `core/change.py`, `core/report_parts1.py`).
  - Wording updated: `"dark spots (not identified)"`, `"clear difference"`, single canonical water decision via `dryness_fusion.compute_dryness_fusion`, `crop_area_m2` fixed, `survey_date` prompt added, what-if money simulation moved to Appendix A1 (`core/report_parts2.py`).
  - Zone-specific weather and soil-card prior interactions added and single triage score (`priority` + `contributions`) used across cards and charts (`core/fusion.py`, `viewer/report.js`).
- **Data architecture & audit chain:** `docs/data-architecture.md`, mirrored SQLite tables + `verifications`, `audit_events`, `outbox`, `sync_state`, `file_map` (`store/local_db.py`), SHA-256 hash chain (`core/audit.py`, `audit --verify`).
- **Human verification & label export:** `core/verification.py`, `/api/verifications` & `/api/verify` in `viewer/server.py`, interactive buttons + standalone `localStorage` queue in `report.js`, `export-labels` CLI command.
- **AI explainability:** `core/explain.py` (`explain.json`) with per-spot indicators vs crop median, contribution bars, rule fired, counterfactuals, runner-up zones, and `"Why was this flagged?"` cards in `report_sections.py`.
- **Measured vs entered field memory:** `core/memory.py` with brightness normalisation, flight-matching checks, `times_seen`, recovered zones, and `memory list` / `memory purge` / `scan add`.
- **Offline sync queue (tested against in-process test double):** `core/sync.py` (`sync --dry-run`, `sync --export`, `sync --import-check`), `docs/proposed_backend_changes.md`, `docs/proposed_schema_changes.sql`.
- **Smart battery planner (ESTIMATE, not flown):** `core/battery_plan.py` exporting `flight_plan.json`, `flight_plan.csv`, `flight_plan.waypoints`.
- **Leaf classifier hint:** `ixrbhii/potato-disease-convnext` (`leaf_classifier`) wired with rule-vs-hint disagreement flag (`"needs a person to check"`) and `"model hint, public leaf data, not validated on this survey"` label.

## Still Needed From Operator / Field
- Set `survey_date` in `inputs/crop.json`.
- Measure real usable flight time with payload (currently `4.5 min` ESTIMATE).
- Fly a second measured scan for real multi-flight trend comparison.
- Review `STARTING VALUES` with an agronomist / KVK.
