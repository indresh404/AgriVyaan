import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { ArrowRight, CheckCircle2, Droplets, Film, Pause, Play, Search, Volume2, X } from 'lucide-react';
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

const SURVEY_ROLL = [
  { key: 'map_1', stage: 'Location Map', title: 'Survey Area Overview', src: '/presentation/assets/map_1.webp', alt: 'Wide satellite map view of the surveyed agricultural area in Pratapgarh' },
  { key: 'map_2', stage: 'Location Map', title: 'Surveyed Plot Close-Up', src: '/presentation/assets/map_2.webp', alt: 'Close-up satellite map view of the surveyed 0.16-acre potato plot' },
  { key: 'full_crop', stage: 'Stage 1 Aerial', title: 'Full-Crop Aerial', src: manifestRaw.assets.full_crop.src, alt: manifestRaw.assets.full_crop.alt },
  { key: 'full_field1', stage: 'Field Capture', title: 'Full Field Capture 1', src: '/assets/survey/full_field1.jpeg', alt: 'Ground-level view across the surveyed potato crop rows' },
  { key: 'full_field2', stage: 'Field Capture', title: 'Full Field Capture 2', src: '/assets/survey/full_field2.jpeg', alt: 'Wide view along the edge of the surveyed crop' },
  { key: 'full_field3', stage: 'Field Capture', title: 'Full Field Capture 3', src: '/assets/survey/full_field3.jpeg', alt: 'Full crop view showing row spacing and canopy cover' },
  { key: 'stage1_before', stage: 'Engine Stage 1', title: 'Stage 1 Original', src: manifestRaw.assets.stage1_before.src, alt: manifestRaw.assets.stage1_before.alt },
  { key: 'stage1_plant_mask', stage: 'Engine Stage 1', title: 'Plant Canopy Mask', src: '/presentation/survey/stage1_plant_mask.webp', alt: 'Binary plant canopy mask separating foliage from soil' },
  { key: 'stage1_exg_heat', stage: 'Engine Stage 1', title: 'Green Index (ExG)', src: manifestRaw.assets.stage1_exg_heat.src, alt: manifestRaw.assets.stage1_exg_heat.alt },
  { key: 'stage1_classes', stage: 'Engine Stage 1', title: 'Canopy Classes', src: manifestRaw.assets.stage1_classes.src, alt: manifestRaw.assets.stage1_classes.alt },
  { key: 'stage1_after', stage: 'Engine Stage 1', title: 'Ranked Weak Areas', src: manifestRaw.assets.stage1_after.src, alt: manifestRaw.assets.stage1_after.alt },
  { key: 'closeup_1', stage: 'Stage 2 Close-Up', title: 'Leaf Close-Up #1', src: manifestRaw.assets.closeup_1.src, alt: manifestRaw.assets.closeup_1.alt },
  { key: 'spot_1', stage: 'Stage 2 Spots', title: 'Spot Candidates #1', src: '/presentation/survey/stage2_closeup_1_spot_candidates.webp', alt: 'Close-up 1 with dark spot candidates highlighted' },
  { key: 'closeup_2', stage: 'Stage 2 Close-Up', title: 'Leaf Close-Up #2', src: manifestRaw.assets.closeup_2.src, alt: manifestRaw.assets.closeup_2.alt },
  { key: 'spot_2', stage: 'Stage 2 Spots', title: 'Spot Candidates #2', src: '/presentation/survey/stage2_closeup_2_spot_candidates.webp', alt: 'Close-up 2 with dark spot candidates highlighted' },
  { key: 'closeup_3', stage: 'Stage 2 Close-Up', title: 'Leaf Close-Up #3', src: manifestRaw.assets.closeup_3.src, alt: manifestRaw.assets.closeup_3.alt },
  { key: 'spot_3', stage: 'Stage 2 Spots', title: 'Spot Candidates #3', src: '/presentation/survey/stage2_closeup_3_spot_candidates.webp', alt: 'Close-up 3 with dark spot candidates highlighted' },
  { key: 'raw_1', stage: 'Ground Leaf', title: 'Ground Leaf Capture 1', src: '/assets/survey/1.jpeg', alt: 'Close-up potato leaf capture 1 from ground survey' },
  { key: 'raw_2', stage: 'Ground Leaf', title: 'Ground Leaf Capture 2', src: '/assets/survey/2.jpeg', alt: 'Close-up potato leaf capture 2 from ground survey' },
  { key: 'raw_3', stage: 'Ground Leaf', title: 'Ground Leaf Capture 3', src: '/assets/survey/3.jpeg', alt: 'Close-up potato leaf capture 3 from ground survey' },
  { key: 'raw_4', stage: 'Ground Leaf', title: 'Ground Leaf Capture 4', src: '/assets/survey/4.jpeg', alt: 'Close-up potato leaf capture 4 from ground survey' },
  { key: 'raw_5', stage: 'Ground Leaf', title: 'Ground Leaf Capture 5', src: '/assets/survey/5.jpeg', alt: 'Close-up potato leaf capture 5 from ground survey' },
];

const PHASES = [
  { num: 1, title: 'Booking & Field Setup', desc: 'Farmer books a scan; operator marks the crop boundary.', src: '/assets/about/phase_1.png' },
  { num: 2, title: 'Autonomous Full-Crop Scan', desc: 'Drone sweeps the whole crop and flags weak zones.', src: '/assets/about/phase_2.png' },
  { num: 3, title: 'Targeted Close-Up Rescan', desc: 'Flagged corners are revisited at low altitude for leaf detail.', src: '/assets/about/phase_3.png' },
  { num: 4, title: 'Operator Verification', desc: 'A person reviews every finding before it reaches the farmer.', src: '/assets/about/phase_4.png' },
  { num: 5, title: 'Farmer Action & Follow-Up', desc: 'Voice-guided walk-through report and repeat-scan memory.', src: '/assets/about/phase_5.png' },
];

const REEL_SCENES = [
  { id: 'survey', label: `1. Survey Gallery (${SURVEY_ROLL.length})`, durationMs: 22000 },
  { id: 'graphs', label: '2. Key Sourced Graphs', durationMs: 11000 },
  { id: 'guide', label: '3. Guided Field Instructions', durationMs: 11000 },
  { id: 'phases_sdg', label: '4. Phases & SDG Goals', durationMs: 12000 },
];

export const SlideshowReel: React.FC<SlideshowReelProps> = ({ onClose, reducedMotion }) => {
  const [sceneIdx, setSceneIdx] = useState(0);
  const [bgSurveyIdx, setBgSurveyIdx] = useState(0);
  const [playing, setPlaying] = useState(!reducedMotion);
  const [cursorStep, setCursorStep] = useState(0);

  const smallShare = getVerifiedFact('census_2015_small_marginal_share');
  const potatoProd = getVerifiedFact('potato_production_india');
  const labGap = getVerifiedFact('lab_to_field_ai_gap');

  // Slow, smooth scene advancement
  useEffect(() => {
    if (!playing || reducedMotion) return;
    const timer = window.setTimeout(() => {
      setSceneIdx((i) => (i + 1) % REEL_SCENES.length);
    }, REEL_SCENES[sceneIdx].durationMs);
    return () => window.clearTimeout(timer);
  }, [playing, reducedMotion, sceneIdx]);

  // Slow, smooth full-screen background survey image sliding
  useEffect(() => {
    if (!playing || reducedMotion) return;
    const timer = window.setInterval(() => {
      setBgSurveyIdx((i) => (i + 1) % SURVEY_ROLL.length);
    }, 4500);
    return () => window.clearInterval(timer);
  }, [playing, reducedMotion]);

  // Slow cursor animation in Scene 3
  useEffect(() => {
    if (!playing || reducedMotion || sceneIdx !== 2) return;
    const t = window.setInterval(() => {
      setCursorStep((s) => (s + 1) % 3);
    }, 3000);
    return () => window.clearInterval(t);
  }, [playing, reducedMotion, sceneIdx]);

  const activeSurvey = SURVEY_ROLL[bgSurveyIdx];

  const cursorPoints = [
    { x: '28%', y: '34%', label: 'Go north-east · ~6 m', action: 'Possible damage (dark spots)' },
    { x: '58%', y: '56%', label: 'Arrived · Click to water', action: 'Water Needed (task tick)' },
    { x: '72%', y: '28%', label: 'Healthy zone checked', action: 'Marked seen' },
  ];
  const activeCursor = cursorPoints[cursorStep];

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
      {/* Full-Screen Smooth Slow Sliding Background (Uncropped Full Image + Soft Ambient Backdrop) */}
      <div
        aria-hidden={sceneIdx !== 0}
        style={{
          position: 'absolute',
          inset: 0,
          zIndex: 0,
          opacity: sceneIdx === 0 ? 1 : 0.18,
          transition: reducedMotion ? 'none' : 'opacity 900ms ease',
        }}
      >
        <AnimatePresence mode="sync">
          <motion.div
            key={activeSurvey.key}
            initial={reducedMotion ? { opacity: 0 } : { opacity: 0, x: 48 }}
            animate={{ opacity: 1, x: 0 }}
            exit={reducedMotion ? { opacity: 0 } : { opacity: 0, x: -48 }}
            transition={{ duration: reducedMotion ? 0.2 : 1.4, ease: [0.22, 1, 0.36, 1] }}
            style={{ position: 'absolute', inset: 0 }}
          >
            {/* Soft blurred fill behind full uncropped image */}
            <img
              src={activeSurvey.src}
              alt=""
              aria-hidden="true"
              style={{
                position: 'absolute',
                inset: 0,
                width: '100%',
                height: '100%',
                objectFit: 'cover',
                filter: 'blur(28px) brightness(0.35)',
                transform: 'scale(1.08)',
              }}
            />
            {/* Full uncropped survey image */}
            <img
              src={activeSurvey.src}
              alt={activeSurvey.alt}
              style={{
                position: 'relative',
                width: '100%',
                height: '100%',
                objectFit: 'contain',
                padding: '64px 24px 86px',
                boxSizing: 'border-box',
              }}
            />
          </motion.div>
        </AnimatePresence>
      </div>

      {/* Top Reel Header */}
      <div
        style={{
          position: 'relative',
          zIndex: 10,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 12,
          flexWrap: 'wrap',
          padding: '14px 24px',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span className="pres-pill" style={{ fontSize: '0.84rem', padding: '6px 13px', background: 'var(--surface-strong)' }}>
            <Film size={15} aria-hidden="true" />
            <span>Highlight Reel</span>
          </span>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {REEL_SCENES.map((sc, idx) => (
              <button
                key={sc.id}
                type="button"
                onClick={() => setSceneIdx(idx)}
                className="pres-pill"
                style={{
                  cursor: 'pointer',
                  fontSize: '0.82rem',
                  padding: '6px 13px',
                  background: sceneIdx === idx ? 'var(--accent)' : 'var(--surface-strong)',
                  color: sceneIdx === idx ? 'var(--accent-contrast)' : 'var(--text)',
                }}
              >
                {sc.label}
              </button>
            ))}
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8 }}>
          {!reducedMotion && (
            <button
              type="button"
              onClick={() => setPlaying((p) => !p)}
              className="pres-pill"
              style={{ cursor: 'pointer', fontSize: '0.82rem', padding: '6px 13px', background: 'var(--surface-strong)' }}
            >
              {playing ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
              <span>{playing ? 'Pause' : 'Play'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="pres-pill bad"
            style={{ cursor: 'pointer', fontSize: '0.82rem', padding: '6px 13px', background: 'var(--surface-strong)' }}
            aria-label="Close highlight reel"
          >
            <X size={15} aria-hidden="true" />
            <span>Back to Slides</span>
          </button>
        </div>
      </div>

      {/* Main Overlay Content */}
      <div style={{ position: 'relative', zIndex: 5, flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', padding: '0 24px 18px' }}>
        <AnimatePresence mode="wait">
          {sceneIdx === 0 && (
            <motion.div
              key="scene-survey-corners"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.55 }}
              style={{
                width: '100%',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'flex-end',
                gap: 16,
                flexWrap: 'wrap',
              }}
            >
              {/* Bottom-Left Corner: Current Survey Image Details */}
              <div className="pres-glass" style={{ padding: '14px 18px', maxWidth: 480 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 4 }}>
                  <span className="pres-pill" style={{ fontSize: '0.74rem' }}>{activeSurvey.stage}</span>
                  <span className="tabular-nums" style={{ fontSize: '0.78rem', color: 'var(--subtle)', fontWeight: 700 }}>
                    {String(bgSurveyIdx + 1).padStart(2, '0')} / {SURVEY_ROLL.length}
                  </span>
                </div>
                <div className="pres-display" style={{ fontSize: 'clamp(1.15rem, 1.8vw, 1.55rem)', fontWeight: 700 }}>
                  {activeSurvey.title}
                </div>
                <div style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 3 }}>
                  {activeSurvey.alt}
                </div>
              </div>

              {/* Bottom-Right Corner: Survey Context & Controls */}
              <div className="pres-glass" style={{ padding: '14px 18px', maxWidth: 420, textAlign: 'right' }}>
                <div style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--accent)' }}>
                  Pratapgarh, Uttar Pradesh · Potato (~0.16 acre)
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 3 }}>
                  Real survey captures &amp; engine outputs · EXIF &amp; GPS stripped
                </div>
                <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 6, marginTop: 8 }}>
                  <button
                    type="button"
                    onClick={() => setBgSurveyIdx((i) => (i - 1 + SURVEY_ROLL.length) % SURVEY_ROLL.length)}
                    className="pres-pill"
                    style={{ cursor: 'pointer', fontSize: '0.74rem' }}
                  >
                    Prev image
                  </button>
                  <button
                    type="button"
                    onClick={() => setBgSurveyIdx((i) => (i + 1) % SURVEY_ROLL.length)}
                    className="pres-pill"
                    style={{ cursor: 'pointer', fontSize: '0.74rem' }}
                  >
                    Next image
                  </button>
                </div>
              </div>
            </motion.div>
          )}

          {sceneIdx === 1 && (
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

          {sceneIdx === 2 && (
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

          {sceneIdx === 3 && (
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
                  5-Phase Workflow &amp; <span style={{ color: 'var(--accent)' }}>UN SDG Alignment</span>
                </h2>
                <EvidenceBadge kind="to_measure" label="Intended, to be measured" />
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 1fr)', gap: 20, alignItems: 'stretch' }}>
                {/* Phases listed vertically with edge-to-edge 16:10 thumbnails */}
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

                {/* SDG Goals */}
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
