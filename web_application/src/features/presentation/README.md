# AgriVyaan Presentation & Slide Show

## IMPLEMENTED
- **About page**: Hero updated with **Presentation** (`/about/presentation`) and **Slide show** (`/about/slideshow`) buttons, `Press F for fullscreen` hint, and accurate copy (human-verified crop check, farmer never owns a drone, possible patterns, three services: Crop check, Spraying, Check and spray). Lazy-loaded via `React.lazy`.
- **PresentationShell (`PresentationShell.tsx`)**: Keyboard navigation (Arrow keys, Space/Shift+Space, PageUp/PageDown, Home/End, 1–9, F fullscreen, N speaker notes, O overview grid, L laser pointer trail, T EN/HI toggle, ? help, Esc exit), touch swipe, URL hash sync, auto-hiding controls, `prefers-reduced-motion`, print stylesheet.
- **SlideshowPlayer (`SlideshowPlayer.tsx`)**: Auto-play ad mode (`?fast` cut supported), Play/Pause, Prev/Next, Replay, Loop, Fullscreen, Share link, optional ambient audio toggle (`/presentation/audio/ambient.mp3`), pauses when tab hidden.
- **12 Slides (`slides/010-intro.tsx` .. `110-closing.tsx`)**: Staggered GSAP entrances, animated number counters, animated SVG bar/donut/line charts, interactive architecture diagram, draggable Stage 1 before/after slider, real exported survey images, `LiveMap` (2D/3D + hover phone cursor + scripted walk in ad mode), comparison matrix, roadmap, and source footers.
- **Self-hosted fonts & data**: `@fontsource/space-grotesk`, `@fontsource/inter`, `@fontsource/noto-sans-devanagari`; `facts.json`, `interviews.json`, `existing_systems.json`, `comparison.json`.
- **Slide checker (`npm run check:slides`)**: Validates `meta`, `copy`, `SourceFooter`, blocks `to_verify` facts, and scans for banned words.

## TESTED
- `npm run check:slides` (12 slides, 0 banned words, all fact keys verified).
- `npm run build` (`tsc -b && vite build`).
- `backend/engine`: `export-web` exported 16 WebP images and 67 checksummed files to `public/presentation/`; `pytest` passed 37 tests covering guide, Part B compare/modes, fusion formula parity, export-web sanitisation, and offline report checks.

## TO VERIFY
- Visual review and Playwright end-to-end walkthrough of all 12 slides, slideshow auto-play, and `report.html` Offline/Online/Compare switch in a browser.
- Agronomist / KVK review of starting thresholds (`config.yaml`), growth-stage rules, water-balance rules, and blight-weather rules.

## Honest Limits
- Statistics are only as good as their listed sources and years; several figures (e.g., FAO 20–40% pest loss, lab-to-field accuracy drop) are global, not India-specific.
- Existing-system information is from public pages checked on 2026-04-10.
- The survey is one crop and three close-ups, so no accuracy is claimed.
- Plants in 3D are illustrations scaled from measured green cover; ground is flat.
- Business and battery-coverage numbers are estimates until FPO trials.
- Swarm coordination is simulation only.
