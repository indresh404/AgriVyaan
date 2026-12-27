# AgriVyaan Web Presentation

Offline-first, accessible, light/dark presentation deck for AgriVyaan (`/about/presentation` and `/about/slideshow`).

## IMPLEMENTED
- **Shell & Theme (`PresentationShell.tsx`, `theme/tokens.css`, `theme/theme.ts`):** Light and dark themes with `prefers-color-scheme` default, `localStorage` persistence, circular View Transitions reveal from the toggle button (`D`), fluid `clamp()` 16:9 stage scaling, `T` English/Hindi toggle, `N` speaker notes, `O` overview grid, `L` laser pointer, `F` fullscreen, `?` help, `P` auto-play (pause/replay/loop), URL hash `#slide.step`, `aria-live` announcements, and print stylesheet.
- **Self-hosted Fonts & Libraries (`theme/fonts.css`):** Self-hosted `@fontsource/sora`, `@fontsource/space-grotesk`, `@fontsource/inter`, and `@fontsource/noto-sans-devanagari`; `motion` for transitions, `animejs` for count-ups and SVG path drawing, `d3-scale` / `d3-shape` for charts, and lazy-loaded `three` for the optional 3D map view.
- **21 Slides (`slides/010-title.tsx` .. `slides/200-closing.tsx`):** Auto-discovered by `registry.ts` sorted by filename, mounting only the active and next slide.
- **Real Engine Export (`export-web`):** `public/presentation/data/survey_manifest.json`, `guide.json`, `ground.webp`, and stripped WebP survey images from `run_20261225_074333_8d96`.
- **Interactive Live Map (`LiveMap.tsx`, `Map3DCanvas.tsx`):** Plain ground map with no default highlights, floating phone UI with arrow & approximate distance, category filters, undo/reset, keyboard + touch support, scripted auto-play path, and lazy WebGL 3D view.
- **Verification Scripts:** `npm run check:slides` (meta, SourceFooter, fact confidence, alt text, banned words) and `node --test scripts/test-presentation.mjs`.

## TESTED
- `npm run check:slides`: passed on 21 slides (0 banned words, all fact keys & alt texts verified).
- `node --test scripts/test-presentation.mjs`: unit tests for registry order, `to_verify` blocking, step logic, map geometry, and banned-word scan.
- `npm run build`: TypeScript + Vite production build.

## TO VERIFY
- Capture real Flutter app screenshots into `public/presentation/app/` and wire them into `content/assets.manifest.json` for Slide 140.
- Verify any `to_verify` facts (such as `rural_internet_gap`) before enabling them on slides.
- Run Playwright E2E + Lighthouse accessibility audit against the built preview server.

## Honest Limits
- Many statistics are historical or global, not India-specific, so geography and year are shown on every chart and footer.
- Existing-system information is from public pages checked on `2026-04-10`.
- The survey is one 0.16-acre potato crop and three close-ups in Pratapgarh, UP; no accuracy is claimed.
- Spot positions are approximate (~5.56 m) until crop corners are matched.
- History and soil card records in the engine are entered records.
- Business numbers are estimates until trials.
- Swarm coordination is simulation only.
- Rules for stage, water, and blight weather await agronomist or KVK review.
