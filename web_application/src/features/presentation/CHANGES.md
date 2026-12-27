# AgriVyaan Presentation — Changes Summary

## Updated & Added
- Re-exported sanitised assets from `run_20261227_141658_270d` into `web_application/public/presentation/`.
- Updated `content/features.json` with verified statuses for `human_verification`, `audit_trail`, `explainability`, `field_memory`, `offline_sync` (`in_progress` — tested against test double), `battery_planner`, and `leaf_classifier_hint`.
- Added `slides/125-human-verification-audit.tsx` (interactive Accept / Reject with reason / Ask expert + growing SHA-256 audit hash chain).
- Added `slides/126-field-memory-and-flight-plan.tsx` (measured-vs-entered memory split + smart battery planner tagged ESTIMATE).
- Verified with `npm run check:slides` (13 slides, 0 banned words, all fact keys & alt texts verified) and `npm run build`.

## Still Needed From Operator / Field
- Measured payload flight time to replace `4.5 min` ESTIMATE.
- Second measured flight on the same crop for live before/after slider.
- Any updated farmer interview counts if collected.
