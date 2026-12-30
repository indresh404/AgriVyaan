import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import {
  ArrowRight,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Droplets,
  Film,
  Layers,
  Maximize2,
  Minimize2,
  Pause,
  Play,
  Search,
  Sparkles,
  Volume2,
  X,
} from 'lucide-react';
import { BarRace, Donut, LineRace } from './Charts/D3Charts';
import { CountUp } from './CountUp';
import { EvidenceBadge } from './EvidenceBadge';
import manifestRaw from '../content/assets.manifest.json';
import sdgRaw from '../content/sdg.json';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';

interface SlideshowReelProps {
  onClose: () => void;
  reducedMotion: boolean;
}

type GalleryCategory = 'all' | 'survey' | 'ai_outputs' | 'ai_made' | 'architecture';

interface GalleryItem {
  key: string;
  category: Exclude<GalleryCategory, 'all'>;
  stage: string;
  title: string;
  src: string;
  alt: string;
  lightBg?: boolean;
}

const GALLERY_ITEMS: GalleryItem[] = [
  // --- Field Survey & Captures ---
  {
    key: 'map_1',
    category: 'survey',
    stage: 'Location Map',
    title: 'Survey Area Overview',
    src: '/presentation/assets/map_1.webp',
    alt: 'Wide satellite map view of the surveyed agricultural area in Pratapgarh, Uttar Pradesh',
  },
  {
    key: 'map_2',
    category: 'survey',
    stage: 'Location Map',
    title: 'Surveyed Plot Close-Up',
    src: '/presentation/assets/map_2.webp',
    alt: 'Close-up satellite map view of the surveyed 0.16-acre potato plot',
  },
  {
    key: 'stitched_preview',
    category: 'survey',
    stage: 'Tile Stitching (4×4)',
    title: 'Reconstructed Field (16 Drone Tiles)',
    src: '/presentation/survey/stitched_field_preview.png',
    alt: 'Reconstructed 1086×1448 full-field image assembled from 16 aerial tiles (tile-a1..tile-d4)',
  },
  {
    key: 'full_crop',
    category: 'survey',
    stage: 'Stage 1 Aerial',
    title: 'Full-Crop Aerial Orthophoto',
    src: manifestRaw.assets.full_crop.src,
    alt: manifestRaw.assets.full_crop.alt,
  },
  {
    key: 'full_field1',
    category: 'survey',
    stage: 'Field Capture',
    title: 'Full Field Capture 1',
    src: '/assets/survey/full_field1.jpeg',
    alt: 'Ground-level view across the surveyed potato crop rows',
  },
  {
    key: 'full_field2',
    category: 'survey',
    stage: 'Field Capture',
    title: 'Full Field Capture 2',
    src: '/assets/survey/full_field2.jpeg',
    alt: 'Wide view along the edge of the surveyed potato crop',
  },
  {
    key: 'full_field3',
    category: 'survey',
    stage: 'Field Capture',
    title: 'Full Field Capture 3',
    src: '/assets/survey/full_field3.jpeg',
    alt: 'Full crop view showing row spacing and canopy cover',
  },
  {
    key: 'survey_image_1',
    category: 'survey',
    stage: 'Field Survey',
    title: 'Field Survey Capture A',
    src: '/presentation/assets/survey_image_1.webp',
    alt: 'On-site potato field survey capture showing row health',
  },
  {
    key: 'survey_image_2',
    category: 'survey',
    stage: 'Field Survey',
    title: 'Field Survey Capture B',
    src: '/presentation/assets/survey_image_2.webp',
    alt: 'On-site potato field survey capture from mid-plot',
  },
  {
    key: 'survey_image_3',
    category: 'survey',
    stage: 'Field Survey',
    title: 'Field Survey Capture C',
    src: '/presentation/assets/survey_image_3.webp',
    alt: 'On-site potato field survey capture near boundary',
  },
  {
    key: 'closeup_1',
    category: 'survey',
    stage: 'Stage 2 Close-Up',
    title: 'Leaf Close-Up #1 (Healthy)',
    src: manifestRaw.assets.closeup_1.src,
    alt: manifestRaw.assets.closeup_1.alt,
  },
  {
    key: 'closeup_2',
    category: 'survey',
    stage: 'Stage 2 Close-Up',
    title: 'Leaf Close-Up #2 (Healthy)',
    src: manifestRaw.assets.closeup_2.src,
    alt: manifestRaw.assets.closeup_2.alt,
  },
  {
    key: 'closeup_3',
    category: 'survey',
    stage: 'Stage 2 Close-Up',
    title: 'Leaf Close-Up #3 (Late Blight)',
    src: '/presentation/survey/input_closeup_3.png',
    alt: 'High-resolution close-up 3 potato rows showing chlorosis and necrotic Late Blight lesions',
  },
  {
    key: 'raw_1',
    category: 'survey',
    stage: 'Ground Leaf',
    title: 'Ground Leaf Capture 1',
    src: '/assets/survey/1.jpeg',
    alt: 'Close-up potato leaf capture 1 from ground survey',
  },
  {
    key: 'raw_2',
    category: 'survey',
    stage: 'Ground Leaf',
    title: 'Ground Leaf Capture 2',
    src: '/assets/survey/2.jpeg',
    alt: 'Close-up potato leaf capture 2 from ground survey',
  },
  {
    key: 'raw_3',
    category: 'survey',
    stage: 'Ground Leaf',
    title: 'Ground Leaf Capture 3',
    src: '/assets/survey/3.jpeg',
    alt: 'Close-up potato leaf capture 3 from ground survey',
  },

  // --- AI Engine Outputs & Lesion Detections ---
  {
    key: 'spot_3_annotated',
    category: 'ai_outputs',
    stage: 'AI Lesion Detection',
    title: 'Close-Up #3 · Detected Diseased Parts',
    src: '/presentation/survey/stage2_closeup_3_annotated.png',
    alt: 'Close-up 3 with 89 detected Late Blight lesions & chlorotic leaf regions boxed (18.35% affected)',
  },
  {
    key: 'spot_3_mask',
    category: 'ai_outputs',
    stage: 'AI Lesion Mask',
    title: 'Close-Up #3 · Lesion Segmentation Mask',
    src: '/presentation/survey/stage2_closeup_3_spot_candidates.webp',
    alt: 'Binary segmentation mask isolating necrotic and chlorotic leaf lesions on Close-up 3',
  },
  {
    key: 'stage1_spot_highlight',
    category: 'ai_outputs',
    stage: 'AI Hotspot Pinpoint',
    title: 'Stage 1 · Single Confirmed Hotspot (Zone C3)',
    src: '/presentation/survey/stage1_spot_highlight.png',
    alt: 'Full aerial field image with single highlighted AOI circle on Zone C3 linked to Close-up 3',
  },
  {
    key: 'stage1_after',
    category: 'ai_outputs',
    stage: 'AI Stage 1',
    title: 'Ranked Weak Canopy Areas',
    src: manifestRaw.assets.stage1_after.src,
    alt: manifestRaw.assets.stage1_after.alt,
  },
  {
    key: 'stage1_exg_heat',
    category: 'ai_outputs',
    stage: 'AI Vegetation Index',
    title: 'Excess-Green Index (ExG) Heatmap',
    src: manifestRaw.assets.stage1_exg_heat.src,
    alt: manifestRaw.assets.stage1_exg_heat.alt,
  },
  {
    key: 'stage1_plant_mask',
    category: 'ai_outputs',
    stage: 'AI Segmentation',
    title: 'Binary Plant Canopy Mask',
    src: '/presentation/survey/stage1_plant_mask.webp',
    alt: 'Binary plant canopy mask separating foliage from bare soil',
  },
  {
    key: 'stage1_classes',
    category: 'ai_outputs',
    stage: 'AI Classification',
    title: 'Canopy Pixel Classes',
    src: manifestRaw.assets.stage1_classes.src,
    alt: manifestRaw.assets.stage1_classes.alt,
  },
  {
    key: 'stage1_zone_heatmap',
    category: 'ai_outputs',
    stage: 'AI Zone Scoring',
    title: '6×6 Zone Health Heatmap',
    src: '/presentation/assets/stage1_zone_heatmap.webp',
    alt: 'Zone-level canopy health heatmap across the 36-cell field grid',
  },
  {
    key: 'stage1_cell_grid',
    category: 'ai_outputs',
    stage: 'AI Spatial Grid',
    title: 'Spatial Cell Grid Overlay',
    src: '/presentation/assets/stage1_cell_grid.webp',
    alt: 'Geo-referenced cell grid overlay used for targeted drone rescanning',
  },
  {
    key: 'aoi_coverage',
    category: 'ai_outputs',
    stage: 'AI Flight Planning',
    title: 'AOI Coverage & Priority Waypoints',
    src: '/presentation/assets/aoi_coverage.webp',
    alt: 'Area-of-interest coverage map for battery-aware drone waypoint routing',
  },
  {
    key: 'confusion_matrix',
    category: 'ai_outputs',
    stage: 'AI Evaluation',
    title: 'Stage 2 Classifier Confusion Matrix',
    src: '/presentation/assets/confusion_matrix.webp',
    alt: 'Confusion matrix for leaf disease patch screening model',
    lightBg: true,
  },
  {
    key: 'roc_pr_curves',
    category: 'ai_outputs',
    stage: 'AI Evaluation',
    title: 'ROC & Precision-Recall Curves (AUC 0.9652)',
    src: '/presentation/assets/roc_pr_curves.webp',
    alt: 'ROC and Precision-Recall curves showing 0.9652 ROC-AUC',
    lightBg: true,
  },
  {
    key: 'metrics_comparison',
    category: 'ai_outputs',
    stage: 'AI Benchmark',
    title: 'Model Metrics Comparison',
    src: '/presentation/assets/metrics_comparison.webp',
    alt: 'Accuracy, precision, recall, and F1 comparison across evaluated models',
    lightBg: true,
  },

  // --- AI-Made Images & Visuals ---
  {
    key: 'ai_hero',
    category: 'ai_made',
    stage: 'AI-Made Visual',
    title: 'AgriVyaan Autonomous Aerial Vision',
    src: '/assets/about/hero_bg.png',
    alt: 'AI-generated visual of autonomous agricultural drone scanning potato rows',
  },
  {
    key: 'ai_drone',
    category: 'ai_made',
    stage: 'AI-Made Hardware',
    title: 'AgriSwarm F450 Quadcopter Concept',
    src: '/assets/about/Drone.png',
    alt: 'AI-rendered F450-class agricultural survey drone with downward camera',
  },
  {
    key: 'ai_phase_1',
    category: 'ai_made',
    stage: 'AI-Made Workflow · 1',
    title: 'Phase 1 · Booking & Field Setup',
    src: '/assets/about/phase_1.png',
    alt: 'AI illustration of farmer booking a crop scan and marking field boundary',
  },
  {
    key: 'ai_phase_2',
    category: 'ai_made',
    stage: 'AI-Made Workflow · 2',
    title: 'Phase 2 · Autonomous Full-Crop Scan',
    src: '/assets/about/phase_2.png',
    alt: 'AI illustration of drone sweeping full crop and flagging weak zones',
  },
  {
    key: 'ai_phase_3',
    category: 'ai_made',
    stage: 'AI-Made Workflow · 3',
    title: 'Phase 3 · Targeted Close-Up Rescan',
    src: '/assets/about/phase_3.png',
    alt: 'AI illustration of low-altitude targeted close-up leaf inspection',
  },
  {
    key: 'ai_phase_4',
    category: 'ai_made',
    stage: 'AI-Made Workflow · 4',
    title: 'Phase 4 · Operator Verification',
    src: '/assets/about/phase_4.png',
    alt: 'AI illustration of human operator verifying AI detections before farmer delivery',
  },
  {
    key: 'ai_phase_5',
    category: 'ai_made',
    stage: 'AI-Made Workflow · 5',
    title: 'Phase 5 · Farmer Action & Follow-Up',
    src: '/assets/about/phase_5.png',
    alt: 'AI illustration of voice-guided walk-through report and repeat-scan memory',
  },

  // --- AI & System Architectures ---
  {
    key: 'arch_overview',
    category: 'architecture',
    stage: 'AI Architecture · 1',
    title: 'AgriVyaan End-to-End Architecture',
    src: '/presentation/assets/arch_agrivyaan_overview.webp',
    alt: 'AgriVyaan end-to-end system architecture connecting drone, Edge AI, backend, and farmer app',
    lightBg: true,
  },
  {
    key: 'arch_system',
    category: 'architecture',
    stage: 'System Architecture · 2',
    title: 'Full-Stack System Architecture',
    src: '/presentation/assets/arch_system.webp',
    alt: 'Detailed system architecture showing data flow across drone, engine, API, and mobile app',
    lightBg: true,
  },
  {
    key: 'arch_edge_ai',
    category: 'architecture',
    stage: 'Edge AI Architecture · 3',
    title: 'Two-Stage Edge AI Pipeline Architecture',
    src: '/presentation/assets/arch_edge_ai.webp',
    alt: 'Edge AI architecture detailing Stage 1 ExG screening and Stage 2 ConvNeXt + spot-gated lesion detection',
    lightBg: true,
  },
  {
    key: 'arch_operator',
    category: 'architecture',
    stage: 'Workflow Architecture · 4',
    title: 'Operator Verification & Audit Workflow',
    src: '/presentation/assets/arch_operator_workflow.webp',
    alt: 'Operator workflow diagram showing human-in-the-loop audit before farmer guidance',
    lightBg: true,
  },
  {
    key: 'arch_use_case',
    category: 'architecture',
    stage: 'Use Case Architecture · 5',
    title: 'System Use Case Diagram',
    src: '/presentation/assets/arch_use_case.webp',
    alt: 'Use case diagram mapping Farmer, Operator, and Drone Swarm interactions',
    lightBg: true,
  },
];

const ARCH_ITEMS = GALLERY_ITEMS.filter((g) => g.category === 'architecture');

const CATEGORY_PILLS: { id: GalleryCategory; label: string }[] = [
  { id: 'all', label: `All (${GALLERY_ITEMS.length})` },
  { id: 'survey', label: `Survey (${GALLERY_ITEMS.filter((i) => i.category === 'survey').length})` },
  { id: 'ai_outputs', label: `AI Detections (${GALLERY_ITEMS.filter((i) => i.category === 'ai_outputs').length})` },
  { id: 'ai_made', label: `AI Made (${GALLERY_ITEMS.filter((i) => i.category === 'ai_made').length})` },
  { id: 'architecture', label: `Architectures (${ARCH_ITEMS.length})` },
];

const PHASES = [
  { num: 1, title: 'Booking & Field Setup', desc: 'Farmer books a scan; operator marks the crop boundary.', src: '/assets/about/phase_1.png' },
  { num: 2, title: 'Autonomous Full-Crop Scan', desc: 'Drone sweeps the whole crop and flags weak zones.', src: '/assets/about/phase_2.png' },
  { num: 3, title: 'Targeted Close-Up Rescan', desc: 'Flagged corners are revisited at low altitude for leaf detail.', src: '/assets/about/phase_3.png' },
  { num: 4, title: 'Operator Verification', desc: 'A person reviews every finding before it reaches the farmer.', src: '/assets/about/phase_4.png' },
  { num: 5, title: 'Farmer Action & Follow-Up', desc: 'Voice-guided walk-through report and repeat-scan memory.', src: '/assets/about/phase_5.png' },
];

const REEL_SCENES = [
  { id: 'gallery', label: '1. Visual Showcase', durationMs: 42000 },
  { id: 'architectures', label: '2. AI Architectures', durationMs: 20000 },
  { id: 'graphs', label: '3. Key Sourced Graphs', durationMs: 11000 },
  { id: 'guide', label: '4. Guided Field Walk', durationMs: 11000 },
  { id: 'phases_sdg', label: '5. Phases & SDG Goals', durationMs: 12000 },
];

const SLIDE_INTERVAL_MS = 4200;

export const SlideshowReel: React.FC<SlideshowReelProps> = ({ onClose, reducedMotion }) => {
  const [sceneIdx, setSceneIdx] = useState(0);
  const [category, setCategory] = useState<GalleryCategory>('all');
  const [galleryIdx, setGalleryIdx] = useState(0);
  const [archIdx, setArchIdx] = useState(0);
  const [playing, setPlaying] = useState(!reducedMotion);
  const [fillMode, setFillMode] = useState(false);
  const [cursorStep, setCursorStep] = useState(0);
  const thumbRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const smallShare = getVerifiedFact('census_2015_small_marginal_share');
  const potatoProd = getVerifiedFact('potato_production_india');
  const labGap = getVerifiedFact('lab_to_field_ai_gap');

  const filteredItems = useMemo(
    () => (category === 'all' ? GALLERY_ITEMS : GALLERY_ITEMS.filter((item) => item.category === category)),
    [category],
  );

  const safeGalleryIdx = galleryIdx % Math.max(1, filteredItems.length);
  const activeGallery = filteredItems[safeGalleryIdx] || GALLERY_ITEMS[0];
  const activeArch = ARCH_ITEMS[archIdx % ARCH_ITEMS.length];

  const stepGallery = useCallback(
    (delta: number) => {
      setGalleryIdx((i) => (i + delta + filteredItems.length) % filteredItems.length);
    },
    [filteredItems.length],
  );

  const stepArch = useCallback((delta: number) => {
    setArchIdx((i) => (i + delta + ARCH_ITEMS.length) % ARCH_ITEMS.length);
  }, []);

  // Reset index when switching filter category
  const handleSelectCategory = (cat: GalleryCategory) => {
    setCategory(cat);
    setGalleryIdx(0);
    setSceneIdx(0);
  };

  // Auto-scroll active thumbnail into view smoothly
  useEffect(() => {
    if (sceneIdx !== 0) return;
    const btn = thumbRefs.current[safeGalleryIdx];
    if (btn) {
      btn.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth', inline: 'center', block: 'nearest' });
    }
  }, [safeGalleryIdx, sceneIdx, reducedMotion]);

  // Smooth scene advancement
  useEffect(() => {
    if (!playing || reducedMotion) return;
    const timer = window.setTimeout(() => {
      setSceneIdx((i) => (i + 1) % REEL_SCENES.length);
    }, REEL_SCENES[sceneIdx].durationMs);
    return () => window.clearTimeout(timer);
  }, [playing, reducedMotion, sceneIdx]);

  // Smooth image advancement in Scene 1 (Visual Showcase)
  useEffect(() => {
    if (!playing || reducedMotion || sceneIdx !== 0) return;
    const timer = window.setInterval(() => {
      setGalleryIdx((i) => (i + 1) % filteredItems.length);
    }, SLIDE_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [playing, reducedMotion, sceneIdx, filteredItems.length]);

  // Smooth architecture diagram advancement in Scene 2
  useEffect(() => {
    if (!playing || reducedMotion || sceneIdx !== 1) return;
    const timer = window.setInterval(() => {
      setArchIdx((i) => (i + 1) % ARCH_ITEMS.length);
    }, SLIDE_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [playing, reducedMotion, sceneIdx]);

  // Guided cursor animation in Scene 4
  useEffect(() => {
    if (!playing || reducedMotion || sceneIdx !== 3) return;
    const t = window.setInterval(() => {
      setCursorStep((s) => (s + 1) % 3);
    }, 3000);
    return () => window.clearInterval(t);
  }, [playing, reducedMotion, sceneIdx]);

  // Keyboard shortcuts
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
      else if (e.key === ' ') {
        e.preventDefault();
        setPlaying((p) => !p);
      } else if (e.key === 'ArrowRight') {
        if (sceneIdx === 0) stepGallery(1);
        else if (sceneIdx === 1) stepArch(1);
        else setSceneIdx((s) => (s + 1) % REEL_SCENES.length);
      } else if (e.key === 'ArrowLeft') {
        if (sceneIdx === 0) stepGallery(-1);
        else if (sceneIdx === 1) stepArch(-1);
        else setSceneIdx((s) => (s - 1 + REEL_SCENES.length) % REEL_SCENES.length);
      } else if (['1', '2', '3', '4', '5'].includes(e.key)) {
        setSceneIdx(Number(e.key) - 1);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose, sceneIdx, stepGallery, stepArch]);

  const cursorPoints = [
    { x: '28%', y: '34%', label: 'Go north-east · ~6 m', action: 'Possible damage (dark spots)' },
    { x: '58%', y: '56%', label: 'Arrived · Click to water', action: 'Water Needed (task tick)' },
    { x: '72%', y: '28%', label: 'Healthy zone checked', action: 'Marked seen' },
  ];
  const activeCursor = cursorPoints[cursorStep];

  const backdropItem = sceneIdx === 1 ? activeArch : activeGallery;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="AgriVyaan Animated Highlight Reel"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 60,
        background: 'var(--bg)',
        overflow: 'hidden',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
      }}
    >
      {/* Top Animated Progress Bar */}
      {playing && !reducedMotion && (
        <motion.div
          key={`progress-${sceneIdx}-${sceneIdx === 0 ? safeGalleryIdx : sceneIdx === 1 ? archIdx : 'static'}`}
          initial={{ scaleX: 0 }}
          animate={{ scaleX: 1 }}
          transition={{
            duration: (sceneIdx === 0 || sceneIdx === 1 ? SLIDE_INTERVAL_MS : REEL_SCENES[sceneIdx].durationMs) / 1000,
            ease: 'linear',
          }}
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            right: 0,
            height: 3,
            transformOrigin: 'left center',
            background: 'linear-gradient(90deg, var(--accent), var(--accent-cool))',
            zIndex: 30,
          }}
        />
      )}

      {/* Ambient Blurred Background Layer */}
      <div
        aria-hidden="true"
        style={{
          position: 'absolute',
          inset: 0,
          zIndex: 0,
          opacity: sceneIdx <= 1 ? 1 : 0.16,
          transition: reducedMotion ? 'none' : 'opacity 800ms ease',
          pointerEvents: 'none',
        }}
      >
        <AnimatePresence mode="sync">
          <motion.div
            key={`bg-${backdropItem.key}`}
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: reducedMotion ? 0.15 : 1.0, ease: [0.22, 1, 0.36, 1] }}
            style={{ position: 'absolute', inset: 0 }}
          >
            <img
              src={backdropItem.src}
              alt=""
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                filter: 'blur(36px) brightness(0.28) saturate(1.2)',
                transform: 'scale(1.1)',
              }}
            />
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Top Reel Header */}
      <div
        style={{
          position: 'relative',
          zIndex: 20,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 10,
          flexWrap: 'wrap',
          padding: '12px 22px',
          background: 'linear-gradient(180deg, rgba(6, 14, 9, 0.72) 0%, rgba(6, 14, 9, 0) 100%)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <span className="pres-pill" style={{ fontSize: '0.82rem', padding: '6px 12px', background: 'var(--surface-strong)' }}>
            <Film size={15} aria-hidden="true" />
            <span>Highlight Reel</span>
          </span>
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {REEL_SCENES.map((sc, idx) => (
              <button
                key={sc.id}
                type="button"
                onClick={() => setSceneIdx(idx)}
                className="pres-pill"
                style={{
                  cursor: 'pointer',
                  fontSize: '0.8rem',
                  padding: '6px 12px',
                  transition: 'all 220ms cubic-bezier(0.22, 1, 0.36, 1)',
                  background: sceneIdx === idx ? 'var(--accent)' : 'var(--surface-strong)',
                  color: sceneIdx === idx ? 'var(--accent-contrast)' : 'var(--text)',
                  transform: sceneIdx === idx ? 'translateY(-1px)' : 'none',
                }}
              >
                {sc.label}
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          {sceneIdx === 0 && (
            <button
              type="button"
              onClick={() => setFillMode((f) => !f)}
              className="pres-pill"
              style={{ cursor: 'pointer', fontSize: '0.78rem', padding: '6px 12px', background: 'var(--surface-strong)' }}
              title="Toggle Fit / Fill view"
            >
              {fillMode ? <Minimize2 size={14} aria-hidden="true" /> : <Maximize2 size={14} aria-hidden="true" />}
              <span>{fillMode ? 'Fit' : 'Fill'}</span>
            </button>
          )}
          {!reducedMotion && (
            <button
              type="button"
              onClick={() => setPlaying((p) => !p)}
              className="pres-pill"
              style={{ cursor: 'pointer', fontSize: '0.8rem', padding: '6px 12px', background: 'var(--surface-strong)' }}
            >
              {playing ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
              <span>{playing ? 'Pause' : 'Play'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="pres-pill bad"
            style={{ cursor: 'pointer', fontSize: '0.8rem', padding: '6px 12px', background: 'var(--surface-strong)' }}
            aria-label="Close highlight reel"
          >
            <X size={15} aria-hidden="true" />
            <span>Back to Slides</span>
          </button>
        </div>
      </div>

      {/* Main Content Stage */}
      <div
        style={{
          position: 'relative',
          zIndex: 10,
          flex: 1,
          minHeight: 0,
          display: 'flex',
          flexDirection: 'column',
          padding: '0 22px 14px',
        }}
      >
        <AnimatePresence mode="wait">
          {/* SCENE 1: Visual Showcase (Survey + AI Detections + AI-Made + Architectures) */}
          {sceneIdx === 0 && (
            <motion.div
              key="scene-gallery"
              initial={{ opacity: 0, scale: 0.985 }}
              animate={{ opacity: 1, scale: 1 }}
              exit={{ opacity: 0, scale: 0.985 }}
              transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10 }}
            >
              {/* Category Filter Bar */}
              <div style={{ display: 'flex', justifyContent: 'center', gap: 6, flexWrap: 'wrap' }}>
                {CATEGORY_PILLS.map((pill) => {
                  const active = category === pill.id;
                  return (
                    <button
                      key={pill.id}
                      type="button"
                      onClick={() => handleSelectCategory(pill.id)}
                      className="pres-pill"
                      style={{
                        cursor: 'pointer',
                        fontSize: '0.75rem',
                        padding: '4px 12px',
                        transition: 'all 200ms ease',
                        background: active ? 'var(--accent-cool)' : 'rgba(10, 22, 14, 0.72)',
                        color: active ? '#06120b' : 'var(--text)',
                        border: `1px solid ${active ? 'var(--accent-cool)' : 'var(--border)'}`,
                        fontWeight: active ? 800 : 600,
                      }}
                    >
                      {pill.label}
                    </button>
                  );
                })}
              </div>

              {/* Hero Image Stage with Left/Right Arrows & Smooth Ken Burns */}
              <div style={{ position: 'relative', flex: 1, minHeight: 0, borderRadius: 18, overflow: 'hidden' }}>
                <AnimatePresence mode="wait">
                  <motion.div
                    key={activeGallery.key}
                    initial={reducedMotion ? { opacity: 0 } : { opacity: 0, scale: 1.03, x: 24 }}
                    animate={{ opacity: 1, scale: 1, x: 0 }}
                    exit={reducedMotion ? { opacity: 0 } : { opacity: 0, scale: 0.98, x: -24 }}
                    transition={{ duration: reducedMotion ? 0.2 : 0.75, ease: [0.22, 1, 0.36, 1] }}
                    style={{
                      position: 'absolute',
                      inset: 0,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      background: activeGallery.lightBg ? 'rgba(248, 250, 249, 0.95)' : 'rgba(6, 14, 9, 0.55)',
                      borderRadius: 18,
                      border: '1px solid var(--border)',
                      overflow: 'hidden',
                    }}
                  >
                    <motion.img
                      src={activeGallery.src}
                      alt={activeGallery.alt}
                      initial={reducedMotion || fillMode ? false : { scale: 1 }}
                      animate={reducedMotion || fillMode ? undefined : { scale: 1.028 }}
                      transition={{ duration: SLIDE_INTERVAL_MS / 1000, ease: 'linear' }}
                      style={{
                        width: '100%',
                        height: '100%',
                        objectFit: fillMode ? 'cover' : 'contain',
                        padding: fillMode ? 0 : activeGallery.lightBg ? 14 : 6,
                        boxSizing: 'border-box',
                        display: 'block',
                      }}
                    />
                  </motion.div>
                </AnimatePresence>

                {/* Prev / Next Stage Buttons */}
                <button
                  type="button"
                  onClick={() => stepGallery(-1)}
                  aria-label="Previous image"
                  className="pres-glass"
                  style={{
                    position: 'absolute',
                    left: 14,
                    top: '50%',
                    transform: 'translateY(-50%)',
                    zIndex: 5,
                    width: 42,
                    height: 42,
                    borderRadius: '50%',
                    display: 'grid',
                    placeItems: 'center',
                    cursor: 'pointer',
                    color: 'var(--text)',
                  }}
                >
                  <ChevronLeft size={22} />
                </button>
                <button
                  type="button"
                  onClick={() => stepGallery(1)}
                  aria-label="Next image"
                  className="pres-glass"
                  style={{
                    position: 'absolute',
                    right: 14,
                    top: '50%',
                    transform: 'translateY(-50%)',
                    zIndex: 5,
                    width: 42,
                    height: 42,
                    borderRadius: '50%',
                    display: 'grid',
                    placeItems: 'center',
                    cursor: 'pointer',
                    color: 'var(--text)',
                  }}
                >
                  <ChevronRight size={22} />
                </button>

                {/* Bottom Caption Overlay */}
                <div
                  style={{
                    position: 'absolute',
                    left: 14,
                    right: 14,
                    bottom: 14,
                    zIndex: 5,
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-end',
                    gap: 12,
                    flexWrap: 'wrap',
                    pointerEvents: 'none',
                  }}
                >
                  <motion.div
                    key={`cap-${activeGallery.key}`}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.4, ease: [0.22, 1, 0.36, 1] }}
                    className="pres-glass"
                    style={{ padding: '10px 16px', maxWidth: 520, pointerEvents: 'auto' }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 3 }}>
                      <span className="pres-pill" style={{ fontSize: '0.7rem', padding: '2px 9px' }}>
                        {activeGallery.stage}
                      </span>
                      <span className="tabular-nums" style={{ fontSize: '0.74rem', color: 'var(--subtle)', fontWeight: 700 }}>
                        {String(safeGalleryIdx + 1).padStart(2, '0')} / {filteredItems.length}
                      </span>
                    </div>
                    <div className="pres-display" style={{ fontSize: 'clamp(1.05rem, 1.6vw, 1.38rem)', fontWeight: 700 }}>
                      {activeGallery.title}
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginTop: 2 }}>{activeGallery.alt}</div>
                  </motion.div>

                  <div className="pres-glass" style={{ padding: '9px 14px', textAlign: 'right', pointerEvents: 'auto' }}>
                    <div style={{ fontWeight: 700, fontSize: '0.85rem', color: 'var(--accent)' }}>
                      Pratapgarh, UP · Potato (~0.16 acre)
                    </div>
                    <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                      Use ← / → keys or click thumbnails below
                    </div>
                  </div>
                </div>
              </div>

              {/* Smooth Interactive Thumbnail Strip */}
              <div
                style={{
                  display: 'flex',
                  gap: 8,
                  overflowX: 'auto',
                  padding: '4px 2px 2px',
                  scrollbarWidth: 'thin',
                }}
              >
                {filteredItems.map((item, idx) => {
                  const isActive = idx === safeGalleryIdx;
                  return (
                    <button
                      key={item.key}
                      ref={(el) => {
                        thumbRefs.current[idx] = el;
                      }}
                      type="button"
                      onClick={() => setGalleryIdx(idx)}
                      title={item.title}
                      style={{
                        flexShrink: 0,
                        width: 82,
                        height: 52,
                        padding: 0,
                        borderRadius: 10,
                        overflow: 'hidden',
                        cursor: 'pointer',
                        border: isActive ? '2px solid var(--accent)' : '1px solid var(--border)',
                        opacity: isActive ? 1 : 0.62,
                        transform: isActive ? 'translateY(-2px) scale(1.04)' : 'none',
                        transition: 'all 220ms cubic-bezier(0.22, 1, 0.36, 1)',
                        background: item.lightBg ? '#f4f7f5' : '#08120c',
                      }}
                    >
                      <img
                        src={item.src}
                        alt={item.title}
                        loading="lazy"
                        style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
                      />
                    </button>
                  );
                })}
              </div>
            </motion.div>
          )}

          {/* SCENE 2: Dedicated AI & System Architectures Showcase */}
          {sceneIdx === 1 && (
            <motion.div
              key="scene-architectures"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14 }}
              transition={{ duration: 0.55, ease: MOTION.easeExpo }}
              style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.55fr) minmax(260px, 0.65fr)', gap: 16 }}
            >
              {/* Main Diagram Canvas */}
              <div
                className="pres-glass"
                style={{
                  position: 'relative',
                  minHeight: 0,
                  padding: 14,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  background: 'rgba(248, 250, 249, 0.96)',
                  overflow: 'hidden',
                }}
              >
                <AnimatePresence mode="wait">
                  <motion.img
                    key={activeArch.key}
                    src={activeArch.src}
                    alt={activeArch.alt}
                    initial={reducedMotion ? { opacity: 0 } : { opacity: 0, scale: 0.97 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={reducedMotion ? { opacity: 0 } : { opacity: 0, scale: 1.02 }}
                    transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
                    style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
                  />
                </AnimatePresence>
              </div>

              {/* Right Selector Panel */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10, justifyContent: 'center', minHeight: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                  <Cpu size={20} style={{ color: 'var(--accent)' }} />
                  <h2 className="pres-display" style={{ margin: 0, fontSize: 'clamp(1.25rem, 2vw, 1.75rem)' }}>
                    AI &amp; System Architectures
                  </h2>
                </div>
                <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--muted)' }}>
                  End-to-end architecture connecting autonomous F450 drone capture, Two-Stage Edge AI, operator audit, and multilingual farmer guidance.
                </p>

                <div style={{ display: 'flex', flexDirection: 'column', gap: 8, overflowY: 'auto' }}>
                  {ARCH_ITEMS.map((arch, idx) => {
                    const active = idx === archIdx % ARCH_ITEMS.length;
                    return (
                      <motion.button
                        key={arch.key}
                        type="button"
                        onClick={() => setArchIdx(idx)}
                        whileHover={reducedMotion ? undefined : { x: 4 }}
                        className="pres-glass"
                        style={{
                          textAlign: 'left',
                          padding: '10px 14px',
                          cursor: 'pointer',
                          border: `1.5px solid ${active ? 'var(--accent)' : 'var(--border)'}`,
                          background: active ? 'rgba(84, 214, 134, 0.14)' : 'var(--surface-solid)',
                          display: 'flex',
                          alignItems: 'center',
                          gap: 10,
                          color: 'var(--text)',
                        }}
                      >
                        <Layers size={16} style={{ color: active ? 'var(--accent)' : 'var(--muted)', flexShrink: 0 }} />
                        <div>
                          <div style={{ fontSize: '0.86rem', fontWeight: 700 }}>{arch.title}</div>
                          <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>{arch.stage}</div>
                        </div>
                      </motion.button>
                    );
                  })}
                </div>
              </div>
            </motion.div>
          )}

          {/* SCENE 3: Key Sourced Graphs */}
          {sceneIdx === 2 && (
            <motion.div
              key="scene-graphs"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14 }}
              transition={{ duration: 0.65, ease: MOTION.easeExpo }}
              style={{ width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 18 }}
            >
              <h2 className="pres-display" style={{ margin: 0, fontSize: 'clamp(1.7rem, 3.2vw, 3rem)' }}>
                Why <span style={{ color: 'var(--accent)' }}>smallholder-first</span> matters
              </h2>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 18, alignItems: 'stretch' }}>
                <div className="pres-glass" style={{ padding: 22 }}>
                  <LineRace
                    title="Population vs arable land/person (Global)"
                    xLabel="Year"
                    yLabel="Index (1961=100)"
                    evidence="sourced"
                    active={true}
                    reducedMotion={reducedMotion}
                    altText="World population rising while arable land per person declines."
                    series={[
                      { id: 'pop', label: 'Population', color: 'var(--chart-2)', unit: 'idx', points: [{ x: 1961, y: 100 }, { x: 1980, y: 145 }, { x: 2000, y: 200 }, { x: 2021, y: 257 }] },
                      { id: 'land', label: 'Land/person', color: 'var(--chart-1)', unit: 'idx', points: [{ x: 1961, y: 100 }, { x: 1980, y: 75 }, { x: 2000, y: 61 }, { x: 2021, y: 50 }] },
                    ]}
                  />
                </div>

                <div className="pres-glass" style={{ padding: 22 }}>
                  <BarRace
                    title="Reading grade & blight bounds"
                    xLabel="Value"
                    evidence="target"
                    active={true}
                    reducedMotion={reducedMotion}
                    maxVal={80}
                    altText="Comparison of blight loss bounds and reading grade targets."
                    items={[
                      { label: 'Severe blight loss', value: 75, unit: '%', color: 'var(--chart-5)' },
                      { label: 'Existing app text', value: 10.5, unit: 'Fog', color: 'var(--chart-2)' },
                      { label: 'AgriVyaan target', value: 6, unit: 'Fog', color: 'var(--chart-1)' },
                    ]}
                  />
                </div>

                <div className="pres-glass" style={{ padding: 22, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 12 }}>
                  <Donut
                    title="Lab vs field AI transfer"
                    centerValue={`${labGap?.value || 31}%`}
                    centerLabel="Field transfer"
                    evidence="sourced"
                    active={true}
                    reducedMotion={reducedMotion}
                    altText="31% field transfer accuracy versus 69% drop."
                    slices={[
                      { label: 'Field transfer', value: 31, color: 'var(--chart-1)' },
                      { label: 'Domain drop', value: 69, color: 'var(--chart-5)' },
                    ]}
                  />
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.96rem', borderTop: '1px solid var(--border)', paddingTop: 10 }}>
                    <span>Small &amp; marginal (<span className="tabular-nums">{smallShare?.value}%</span>)</span>
                    <strong className="tabular-nums" style={{ color: 'var(--accent)' }}>
                      <CountUp value={Number(potatoProd?.value || 51.3)} decimals={1} suffix="M t potato" active={true} reducedMotion={reducedMotion} />
                    </strong>
                  </div>
                </div>
              </div>
            </motion.div>
          )}

          {/* SCENE 4: Guided Field Instructions */}
          {sceneIdx === 3 && (
            <motion.div
              key="scene-guide"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14 }}
              transition={{ duration: 0.65, ease: MOTION.easeExpo }}
              style={{ width: '100%', height: '100%', display: 'grid', gridTemplateColumns: 'minmax(0, 1.35fr) minmax(0, 1fr)', gap: 22, alignItems: 'center' }}
            >
              <div className="pres-glass" style={{ position: 'relative', height: 'clamp(360px, 64vh, 660px)', overflow: 'hidden', padding: 12 }}>
                <img
                  src="/presentation/data/ground.webp"
                  alt="Warped crop map with animated guided cursor"
                  style={{ width: '100%', height: '100%', objectFit: 'contain', borderRadius: 12, background: '#0b140e' }}
                />
                <motion.div
                  animate={{ left: activeCursor.x, top: activeCursor.y }}
                  transition={{ duration: reducedMotion ? 0 : 1.1, ease: MOTION.easeExpo }}
                  style={{
                    position: 'absolute',
                    transform: 'translate(-50%, -50%)',
                    padding: '10px 15px',
                    borderRadius: 14,
                    background: 'var(--surface-strong)',
                    border: '2px solid var(--accent)',
                    boxShadow: 'var(--shadow-lg)',
                    fontSize: '0.88rem',
                    pointerEvents: 'none',
                  }}
                >
                  <div style={{ fontWeight: 700, color: 'var(--accent)' }}>{activeCursor.label}</div>
                  <div style={{ color: 'var(--muted)', fontSize: '0.78rem' }}>{activeCursor.action}</div>
                </motion.div>
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                <h2 className="pres-display" style={{ margin: 0, fontSize: 'clamp(1.7rem, 3vw, 2.8rem)' }}>
                  How it guides the farmer
                </h2>
                <div className="pres-glass" style={{ padding: 18, display: 'flex', alignItems: 'center', gap: 12 }}>
                  <Search size={22} style={{ color: 'var(--bad)', flexShrink: 0 }} aria-hidden="true" />
                  <span style={{ fontSize: '1rem' }}><strong>1. Spot:</strong> Engine ranks weak areas &amp; close-up spots.</span>
                </div>
                <div className="pres-glass" style={{ padding: 18, display: 'flex', alignItems: 'center', gap: 12 }}>
                  <CheckCircle2 size={22} style={{ color: 'var(--ok)', flexShrink: 0 }} aria-hidden="true" />
                  <span style={{ fontSize: '1rem' }}><strong>2. Verify:</strong> Operator checks before any action is sent.</span>
                </div>
                <div className="pres-glass" style={{ padding: 18, display: 'flex', alignItems: 'center', gap: 12 }}>
                  <Droplets size={22} style={{ color: 'var(--accent-cool)', flexShrink: 0 }} aria-hidden="true" />
                  <span style={{ fontSize: '1rem' }}><strong>3. Walk &amp; act:</strong> Phone arrow + voice guides crop walk.</span>
                </div>
                <div className="pres-glass" style={{ padding: 16, display: 'flex', alignItems: 'center', justifyContent: 'space-between', fontSize: '0.92rem' }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8, color: 'var(--accent-warm)', fontWeight: 700 }}>
                    <Volume2 size={18} aria-hidden="true" /> Sarvam AI Voice (10 languages)
                  </span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, color: 'var(--muted)' }}>
                    Crop check · Spray · Both <ArrowRight size={15} aria-hidden="true" />
                  </span>
                </div>
              </div>
            </motion.div>
          )}

          {/* SCENE 5: 5-Phase Workflow & UN SDGs */}
          {sceneIdx === 4 && (
            <motion.div
              key="scene-phases-sdg"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14 }}
              transition={{ duration: 0.65, ease: MOTION.easeExpo }}
              style={{ width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 16 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 12 }}>
                <h2 className="pres-display" style={{ margin: 0, fontSize: 'clamp(1.6rem, 3vw, 2.8rem)' }}>
                  <Sparkles size={24} style={{ color: 'var(--accent)', marginRight: 8, verticalAlign: 'middle' }} />
                  5-Phase Workflow &amp; <span style={{ color: 'var(--accent)' }}>UN SDG Alignment</span>
                </h2>
                <EvidenceBadge kind="to_measure" label="Intended, to be measured" />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 1fr)', gap: 20, alignItems: 'stretch' }}>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12, justifyContent: 'center' }}>
                  {PHASES.map((ph, idx) => (
                    <motion.div
                      key={ph.num}
                      className="pres-glass"
                      initial={reducedMotion ? { opacity: 0 } : { opacity: 0, x: -20 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.55, delay: idx * 0.1, ease: MOTION.easeExpo }}
                      style={{ padding: '10px 14px', display: 'flex', alignItems: 'center', gap: 16 }}
                    >
                      <div
                        style={{
                          width: 'clamp(112px, 11vw, 140px)',
                          aspectRatio: '16 / 10',
                          borderRadius: 10,
                          overflow: 'hidden',
                          flexShrink: 0,
                        }}
                      >
                        <img
                          src={ph.src}
                          alt={`Phase ${ph.num}: ${ph.title}`}
                          style={{
                            width: '100%',
                            height: '100%',
                            objectFit: 'cover',
                            objectPosition: 'center',
                            display: 'block',
                          }}
                        />
                      </div>
                      <div>
                        <div style={{ fontSize: '1rem', fontWeight: 700 }}>
                          Phase {ph.num} · {ph.title}
                        </div>
                        <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>{ph.desc}</div>
                      </div>
                    </motion.div>
                  ))}
                </div>

                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))', gap: 10, alignContent: 'center' }}>
                  {(sdgRaw.goals as { number: number; title: string; color: string; image?: string }[]).map((g, idx) => (
                    <motion.div
                      key={g.number}
                      className="pres-glass"
                      initial={{ opacity: 0, scale: 0.94 }}
                      animate={{ opacity: 1, scale: 1 }}
                      transition={{ duration: 0.45, delay: 0.25 + idx * 0.08, ease: MOTION.easeExpo }}
                      style={{ padding: 12, borderTop: `4px solid ${g.color}`, display: 'flex', alignItems: 'center', gap: 12 }}
                    >
                      {g.image ? (
                        <img
                          src={g.image}
                          alt={`SDG ${g.number}: ${g.title}`}
                          style={{ width: 52, height: 52, borderRadius: 8, objectFit: 'contain', flexShrink: 0 }}
                        />
                      ) : (
                        <span
                          className="tabular-nums"
                          style={{
                            width: 52,
                            height: 52,
                            borderRadius: 8,
                            background: g.color,
                            color: '#fff',
                            display: 'grid',
                            placeItems: 'center',
                            fontWeight: 800,
                            fontSize: '1.25rem',
                            flexShrink: 0,
                          }}
                        >
                          {g.number}
                        </span>
                      )}
                      <div style={{ fontSize: '0.9rem', fontWeight: 700, lineHeight: 1.25 }}>{g.title}</div>
                    </motion.div>
                  ))}
                </div>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  );
};
