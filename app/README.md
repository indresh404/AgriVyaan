# AgriVyaan Farmer App

Flutter client for smallholder farmers. All data comes from the FastAPI backend
(`app/.env` -> `BACKEND_URL`); the app never holds Supabase keys.

## Demo login

Tap **Skip login - Monish demo farm** on the login screen, or log in with
phone `9876543210` and code `123456`. The demo farm has North Plot, Back Plot
and Wheat Plot with active Potato/Wheat crops.

## Offline Field Explorer

Open **Crop Health -> map icon** (or **Selected crop map -> Open map**) to launch `FieldExplorerScreen`.

- **KML import:** On first launch `assets/Crop.kml` is parsed and imported. Any
  Google My Maps KML with Polygon/Point placemarks can be imported later from
  the menu. Multiple fields, names and corners are preserved. The bundled parcel
  is about **649.6 m² (0.16 acre / 0.065 ha)** from the KML polygon (not surveyed).
- **Map:** MapLibre GL JS runs inside a WebView and is served by a loopback HTTP
  server in the app (`ExplorerTileServer`). MapLibre JS/CSS are bundled assets,
  so the UI works with no internet. Satellite imagery comes from Esri World
  Imagery with attribution, plus optional street tiles from OpenStreetMap.
- **Offline tiles:** *Download this field* stores zoom 15–18 tiles (satellite +
  labels) under app-private storage. *Delete downloaded maps* clears them.
  Turn off *Use internet for missing tiles* for strict offline mode.
- **Field notes (nodes):** Tap the map or use **Add note**. Categories: Disease
  sign, Pest sign, Low vegetation, Suspicious area, Water / logging, Healthy crop,
  Custom note. Suspicious and water notes draw translucent coloured areas on
  the map with a marker and label; sizes are adjustable (3–60 m radius). Notes
  support descriptions and one photo copied into app-private storage.
- **GPS navigation:** Tap a note or corner -> **Walk here**. Shows distance,
  bearing, direction word, arrow, GPS accuracy, poor-accuracy warning and an
  arrival alert within 10 m. This is **straight-line guidance only**; there is
  no road/path routing.
- **Offline storage/sync:** Fields and notes are stored in SQLite
  (`agrivyaan_field_explorer.db`). Changes are queued and pushed to
  `POST /v1/explorer/sync` when the backend is reachable, with retry on next
  open or **Sync now**. Supabase tables are created by
  `backend/migrations/003_field_explorer.sql`.

### IMPLEMENTED
- KML parser (polygons, points, names, corner association incl. near-edge markers),
  spherical area, bounds, centroid, multi-field import, re-import of bundled file.
- MapLibre satellite/street map with boundary, field names, corners, note markers,
  suspicious/water/healthy/custom area overlays and layer toggles.
- Offline tile download/cache via loopback server; bundled MapLibre assets.
- SQLite persistence, offline photo storage, pending sync queue.
- Node CRUD with 7 categories, descriptions, radius and photos.
- Straight-line GPS navigation screen with accuracy, heading, arrival alert.
- Backend `POST /v1/explorer/sync`, `GET /v1/explorer/state`, ownership checks,
  RLS enabled with anon/authenticated revoked.

### TESTED
- `flutter test test/kml_service_test.dart` (bundled Crop.kml geometry/area,
  multi-field import, invalid KML, spherical area, distance/bearing).
- `dart analyze lib` – no errors.
- Backend module imports cleanly and registers `/v1/explorer/sync` and
  `/v1/explorer/state`.

### TO VERIFY (on a real device)
- Android WebView loading `http://127.0.0.1:<port>` (manifest allows cleartext).
- Esri/OSM tile terms of use for production distribution.
- Offline download time and storage size on a mid-range phone and 4G.
- Background/killed-app sync retry (currently retried on next screen open).
- Field-testing GPS accuracy under trees and near walls.

### Honest limits
- Boundaries, corners and note areas come from KML or taps; they are not
  surveyed. MapLibre attribution is always shown.
- KML does not contain satellite imagery; imagery must be downloaded separately
  and needs internet the first time.
- Suspicious/water overlays are the farmer's own notes, not a diagnosis or a
  verified scan result.
- Navigation is a straight line; obstacles, roads and water channels are not
  routed around.
- Tiles are cached for the downloaded field only; a new field needs its own
  download.
