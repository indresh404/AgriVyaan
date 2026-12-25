import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { ArrowRight, CheckCircle2, Droplets, Film, Pause, Play, Search, Volume2, X } from 'lucide-react';
import { BarRace, Donut, LineRace } from './Charts/D3Charts';
import { CountUp } from './CountUp';
import { EvidenceBadge } from './EvidenceBadge';
import manifestRaw from '../content/assets.manifest.json';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';

interface SlideshowReelProps {
  onClose: () => void;
  reducedMotion: boolean;
}

const SURVEY_ROLL = [
  { key: 'map_1', title: 'Survey Area Map', src: '/assets/survey/map_1.png', alt: 'Wide satellite map view of the surveyed agricultural area' },
  { key: 'map_2', title: 'Surveyed Plot Close-Up', src: '/assets/survey/map_2.png', alt: 'Close-up satellite map view of the surveyed potato plot' },
  { key: 'full_crop', title: 'Full-Crop Aerial', src: manifestRaw.assets.full_crop.src, alt: manifestRaw.assets.full_crop.alt },
  { key: 'full_field1', title: 'Full Field Capture 1', src: '/assets/survey/full_field1.jpeg', alt: 'Full crop survey capture 1' },
  { key: 'full_field2', title: 'Full Field Capture 2', src: '/assets/survey/full_field2.jpeg', alt: 'Full crop survey capture 2' },
  { key: 'full_field3', title: 'Full Field Capture 3', src: '/assets/survey/full_field3.jpeg', alt: 'Full crop survey capture 3' },
  { key: 'stage1_before', title: 'Stage 1 Original', src: manifestRaw.assets.stage1_before.src, alt: manifestRaw.assets.stage1_before.alt },
  { key: 'stage1_plant_mask', title: 'Plant Canopy Mask', src: '/presentation/survey/stage1_plant_mask.webp', alt: 'Binary plant canopy mask separating foliage from soil' },
  { key: 'stage1_exg_heat', title: 'Green Index (ExG)', src: manifestRaw.assets.stage1_exg_heat.src, alt: manifestRaw.assets.stage1_exg_heat.alt },
  { key: 'stage1_classes', title: 'Canopy Classes', src: manifestRaw.assets.stage1_classes.src, alt: manifestRaw.assets.stage1_classes.alt },
  { key: 'stage1_after', title: 'Ranked Weak Areas', src: manifestRaw.assets.stage1_after.src, alt: manifestRaw.assets.stage1_after.alt },
  { key: 'closeup_1', title: 'Leaf Close-Up #1', src: manifestRaw.assets.closeup_1.src, alt: manifestRaw.assets.closeup_1.alt },
  { key: 'spot_1', title: 'Spot Candidates #1', src: '/presentation/survey/stage2_closeup_1_spot_candidates.webp', alt: 'Close-up 1 with dark spot candidates highlighted' },
  { key: 'closeup_2', title: 'Leaf Close-Up #2', src: manifestRaw.assets.closeup_2.src, alt: manifestRaw.assets.closeup_2.alt },
  { key: 'spot_2', title: 'Spot Candidates #2', src: '/presentation/survey/stage2_closeup_2_spot_candidates.webp', alt: 'Close-up 2 with dark spot candidates highlighted' },
  { key: 'closeup_3', title: 'Leaf Close-Up #3', src: manifestRaw.assets.closeup_3.src, alt: manifestRaw.assets.closeup_3.alt },
  { key: 'spot_3', title: 'Spot Candidates #3', src: '/presentation/survey/stage2_closeup_3_spot_candidates.webp', alt: 'Close-up 3 with dark spot candidates highlighted' },
  { key: 'raw_1', title: 'Ground Leaf Capture 1', src: '/assets/survey/1.jpeg', alt: 'Ground leaf capture 1' },
  { key: 'raw_2', title: 'Ground Leaf Capture 2', src: '/assets/survey/2.jpeg', alt: 'Ground leaf capture 2' },
  { key: 'raw_3', title: 'Ground Leaf Capture 3', src: '/assets/survey/3.jpeg', alt: 'Ground leaf capture 3' },
  { key: 'raw_4', title: 'Ground Leaf Capture 4', src: '/assets/survey/4.jpeg', alt: 'Ground leaf capture 4' },
  { key: 'raw_5', title: 'Ground Leaf Capture 5', src: '/assets/survey/5.jpeg', alt: 'Ground leaf capture 5' },
];

const ROW_A = SURVEY_ROLL.slice(0, 11);
const ROW_B = SURVEY_ROLL.slice(11);

const REEL_SCENES = [
  { id: 'survey', label: `1. All Survey Captures (${SURVEY_ROLL.length})`, durationMs: 11000 },
  { id: 'graphs', label: '2. Key Sourced Graphs', durationMs: 9500 },
  { id: 'guide', label: '3. Guided Field Instructions', durationMs: 9500 },
];

export const SlideshowReel: React.FC<SlideshowReelProps> = ({ onClose, reducedMotion }) => {
  const [sceneIdx, setSceneIdx] = useState(0);
  const [playing, setPlaying] = useState(!reducedMotion);
  const [cursorStep, setCursorStep] = useState(0);

  const smallShare = getVerifiedFact('census_2015_small_marginal_share');
  const potatoProd = getVerifiedFact('potato_production_india');
  const labGap = getVerifiedFact('lab_to_field_ai_gap');

  useEffect(() => {
    if (!playing || reducedMotion) return;
    const timer = window.setTimeout(() => {
      setSceneIdx((i) => (i + 1) % REEL_SCENES.length);
    }, REEL_SCENES[sceneIdx].durationMs);
    return () => window.clearTimeout(timer);
  }, [playing, reducedMotion, sceneIdx]);

  useEffect(() => {
    if (!playing || reducedMotion || sceneIdx !== 2) return;
    const t = window.setInterval(() => {
      setCursorStep((s) => (s + 1) % 3);
    }, 2400);
    return () => window.clearInterval(t);
  }, [playing, reducedMotion, sceneIdx]);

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
        background: 'color-mix(in srgb, var(--bg) 96%, transparent)',
        backdropFilter: 'blur(18px)',
        display: 'flex',
        flexDirection: 'column',
        justifyContent: 'space-between',
        padding: 'clamp(14px, 2vw, 28px) clamp(16px, 2.6vw, 36px)',
      }}
    >
      {/* Top Reel Header */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span className="pres-pill" style={{ fontSize: '0.84rem', padding: '6px 13px' }}>
            <Film size={15} aria-hidden="true" />
            <span>Highlight Reel (Looping)</span>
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
                  background: sceneIdx === idx ? 'var(--accent)' : 'var(--surface)',
                  color: sceneIdx === idx ? 'var(--accent-contrast)' : 'var(--muted)',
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
              style={{ cursor: 'pointer', fontSize: '0.82rem', padding: '6px 13px' }}
            >
              {playing ? <Pause size={15} aria-hidden="true" /> : <Play size={15} aria-hidden="true" />}
              <span>{playing ? 'Pause' : 'Play'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            className="pres-pill bad"
            style={{ cursor: 'pointer', fontSize: '0.82rem', padding: '6px 13px' }}
            aria-label="Close highlight reel"
          >
            <X size={15} aria-hidden="true" />
            <span>Back to Slides</span>
          </button>
        </div>
      </div>

      {/* Screen-Sized Animated Loop Stage */}
      <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', overflow: 'hidden', padding: '12px 0' }}>
        <AnimatePresence mode="wait">
          {sceneIdx === 0 && (
            <motion.div
              key="scene-survey"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -14 }}
              transition={{ duration: 0.45, ease: MOTION.easeExpo }}
              style={{ width: '100%', height: '100%', display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 14 }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 12 }}>
                <div>
                  <h2 className="pres-display" style={{ margin: 0, fontSize: 'clamp(1.7rem, 3.2vw, 3rem)' }}>
                    AgriVyaan · <span style={{ color: 'var(--accent)' }}>Check before you spray.</span>
                  </h2>
                  <p style={{ margin: '4px 0 0', color: 'var(--muted)', fontSize: 'clamp(0.9rem, 1.15vw, 1.1rem)' }}>
                    All {SURVEY_ROLL.length} survey captures &amp; engine layers (Pratapgarh · EXIF &amp; GPS stripped) rolling continuously.
                  </p>
                </div>
                <EvidenceBadge kind="sourced" label={`Pratapgarh · ${SURVEY_ROLL.length} captures`} />
              </div>

              {/* Dual-Row Screen-Sized Rolling Survey Galleries */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12, overflow: 'hidden', width: '100%' }}>
                <div style={{ overflow: 'hidden', width: '100%', borderRadius: 16 }}>
                  <motion.div
                    animate={reducedMotion || !playing ? undefined : { x: ['0%', '-50%'] }}
                    transition={{ duration: 36, repeat: Infinity, ease: 'linear' }}
                    style={{ display: 'flex', gap: 16, width: 'max-content' }}
                  >
                    {[...ROW_A, ...ROW_A].map((item, idx) => (
                      <figure
                        key={`a-${item.key}-${idx}`}
                        className="pres-glass"
                        style={{ margin: 0, width: 'clamp(280px, 23vw, 400px)', padding: 10, flexShrink: 0 }}
                      >
                        <img
                          src={item.src}
                          alt={item.alt}
                          style={{ width: '100%', height: 'clamp(165px, 25vh, 255px)', objectFit: 'cover', borderRadius: 10 }}
                        />
                        <figcaption style={{ marginTop: 8, fontSize: '0.88rem', fontWeight: 700, color: 'var(--text)' }}>
                          {item.title}
                        </figcaption>
                      </figure>
                    ))}
                  </motion.div>
                </div>

                <div style={{ overflow: 'hidden', width: '100%', borderRadius: 16 }}>
                  <motion.div
                    animate={reducedMotion || !playing ? undefined : { x: ['-50%', '0%'] }}
                    transition={{ duration: 38, repeat: Infinity, ease: 'linear' }}
                    style={{ display: 'flex', gap: 16, width: 'max-content' }}
                  >
                    {[...ROW_B, ...ROW_B].map((item, idx) => (
                      <figure
                        key={`b-${item.key}-${idx}`}
                        className="pres-glass"
                        style={{ margin: 0, width: 'clamp(280px, 23vw, 400px)', padding: 10, flexShrink: 0 }}
                      >
                        <img
                          src={item.src}
                          alt={item.alt}
                          style={{ width: '100%', height: 'clamp(165px, 25vh, 255px)', objectFit: 'cover', borderRadius: 10 }}
                        />
                        <figcaption style={{ marginTop: 8, fontSize: '0.88rem', fontWeight: 700, color: 'var(--text)' }}>
                          {item.title}
                        </figcaption>
                      </figure>
                    ))}
                  </motion.div>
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
              transition={{ duration: 0.45, ease: MOTION.easeExpo }}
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
              transition={{ duration: 0.45, ease: MOTION.easeExpo }}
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
                  transition={{ duration: reducedMotion ? 0 : 0.85, ease: MOTION.easeExpo }}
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
        </AnimatePresence>
      </div>

      <div style={{ textAlign: 'center', fontSize: '0.8rem', color: 'var(--subtle)' }}>
        Prototype · Findings are possible patterns, verified by a person · All survey images EXIF-stripped
      </div>
    </div>
  );
};
