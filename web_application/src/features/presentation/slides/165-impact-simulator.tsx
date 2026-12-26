import { useEffect, useState } from 'react';
import { motion } from 'motion/react';
import { Droplets, Pause, Play, Sparkles, Zap } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: '10,000-Scenario Precision Impact',
  steps: 3,
  adSeconds: 11,
  ad: 'full',
  sources: [],
  notes:
    'Loads real 10,000-scenario synthetic simulation output from /simulation_10000.json. Clearly labelled as synthetic estimates, not field-validated.',
};

interface SimPreview {
  rows: number;
  cols: number;
  ground_truth_grid: number[][];
  initial_aoi_mask: number[][];
  detected_mask: number[][];
  treatment_mask: number[][];
  summary: {
    area_ha: number;
    spatial_pattern: string;
    pesticide_savings_pct: number | null;
    water_savings_pct: number | null;
    aoi_reduction_pct: number;
  };
}

interface SimBundle {
  completed_scenarios: number;
  aggregate: {
    pesticide_savings_pct: { mean: number | null; median: number | null };
    water_savings_pct: { mean: number | null; median: number | null };
    cost_savings_pct: { mean: number | null; median: number | null };
    energy_savings_pct: { mean: number | null; median: number | null };
    area_recall: { mean: number | null; median: number | null };
    blanket_recommended_count: number;
  };
  previews?: {
    successful?: SimPreview;
  };
}

function SlideGrid({
  label,
  grid,
  colorMap,
  activeBox,
}: {
  label: string;
  grid: number[][];
  colorMap: Record<number, string>;
  activeBox: boolean;
}) {
  const rows = grid.length;
  const cols = grid[0]?.length || 1;
  return (
    <motion.div
      className="pres-glass"
      animate={{
        scale: activeBox ? 1.03 : 1,
        borderColor: activeBox ? 'var(--ok)' : 'rgba(255,255,255,0.14)',
      }}
      transition={{ duration: 0.35 }}
      style={{
        padding: 10,
        borderRadius: 12,
        borderWidth: 2,
        borderStyle: 'solid',
      }}
    >
      <div style={{ fontSize: '0.72rem', fontWeight: 700, marginBottom: 6 }}>{label}</div>
      <svg viewBox={`0 0 ${cols} ${rows}`} style={{ width: '100%', borderRadius: 6, display: 'block' }} preserveAspectRatio="none">
        {grid.map((row, r) =>
          row.map((val, c) => (
            <rect key={`${r}-${c}`} x={c} y={r} width={1} height={1} fill={colorMap[val] || '#1e293b'} />
          ))
        )}
      </svg>
    </motion.div>
  );
}

export default function Slide165ImpactSimulator({ active, step, reducedMotion, t }: SlideProps) {
  const [bundle, setBundle] = useState<SimBundle | null>(null);
  const [phase, setPhase] = useState(0);
  const [playing, setPlaying] = useState(true);

  useEffect(() => {
    fetch('/simulation_10000.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d) setBundle(d);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!active || !playing || reducedMotion) return;
    const timer = window.setInterval(() => {
      setPhase((p) => (p + 1) % 4);
    }, 1800);
    return () => window.clearInterval(timer);
  }, [active, playing, reducedMotion]);

  const agg = bundle?.aggregate;
  const preview = bundle?.previews?.successful;
  const blanketGrid = preview
    ? Array.from({ length: preview.rows }, () => Array.from({ length: preview.cols }, () => 1))
    : [[1]];

  const kpis = [
    {
      label: t('Mean Pesticide Saved', 'औसत कीटनाशक बचत'),
      val: agg?.pesticide_savings_pct.mean ?? 0,
      suf: '%',
      color: 'var(--ok)',
      Icon: Sparkles,
    },
    {
      label: t('Mean Water & Cost Saved', 'पानी और लागत बचत'),
      val: agg?.water_savings_pct.mean ?? 0,
      suf: '%',
      color: 'var(--accent-cool)',
      Icon: Droplets,
    },
    {
      label: t('Mean Drone Energy Saved', 'ड्रोन ऊर्जा बचत'),
      val: agg?.energy_savings_pct.mean ?? 0,
      suf: '%',
      color: 'var(--accent)',
      Icon: Zap,
    },
    {
      label: t('Pest Detection Recall', 'रोग क्षेत्र पहचान'),
      val: (agg?.area_recall.mean ?? 0) * 100,
      suf: '%',
      color: 'var(--accent-warm)',
      Icon: Sparkles,
    },
  ];

  return (
    <div className="pres-stage-frame">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12, flexWrap: 'wrap' }}>
        <div>
          <span className="pres-pill">
            {t('10,000-Scenario Precision Simulator', '10,000 सिमुलेशन मूल्यांकन')}
          </span>
          <AnimatedHeadline
            text={t('Blanket Spraying vs. AgriVyaan Precision', 'पूरे खेत में छिड़काव बनाम सटीक छिड़काव')}
            highlightWord="Precision"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
          />
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <EvidenceBadge kind="estimate" label={t('Synthetic 10k Run', 'सिंथेटिक अनुमान')} />
          <button
            type="button"
            className="pres-glass"
            onClick={() => setPlaying((p) => !p)}
            style={{ padding: '6px 10px', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: 5, fontSize: '0.75rem' }}
          >
            {playing ? <Pause size={13} /> : <Play size={13} />}
            {playing ? t('Pause', 'रोकें') : t('Animate', 'चलाएं')}
          </button>
        </div>
      </div>

      {/* Animated KPIs */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 10 }}>
        {kpis.map((k, idx) => {
          const Icon = k.Icon;
          return (
            <motion.div
              key={k.label}
              className="pres-glass"
              initial={{ opacity: 0, y: 12 }}
              animate={active ? { opacity: 1, y: 0 } : { opacity: 0.35, y: 8 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : idx * 0.08, ease: MOTION.easeExpo }}
              style={{ padding: 12, borderTop: `3px solid ${k.color}` }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--muted)' }}>
                <span>{k.label}</span>
                <Icon size={14} style={{ color: k.color }} aria-hidden="true" />
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: 4, color: k.color }}>
                <CountUp value={k.val} decimals={1} suffix={k.suf} active={active} reducedMotion={reducedMotion} />
              </div>
            </motion.div>
          );
        })}
      </div>

      {/* Animated 4-Stage Pipeline Comparison */}
      {preview && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={active && step >= 1 ? { opacity: 1 } : { opacity: 0.6 }}
          style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 10 }}
        >
          <SlideGrid
            label={t('Before: Blanket (100%)', 'पहले: पूरा खेत (100%)')}
            grid={blanketGrid}
            colorMap={{ 1: '#ef4444' }}
            activeBox={phase === 0}
          />
          <SlideGrid
            label={t('1. Initial AOIs', '1. प्रारंभिक AOI')}
            grid={preview.initial_aoi_mask}
            colorMap={{ 0: '#1e293b', 1: '#f59e0b' }}
            activeBox={phase === 1}
          />
          <SlideGrid
            label={t('2. Merged AOIs', '2. मर्ज किए गए AOI')}
            grid={preview.detected_mask}
            colorMap={{ 0: '#1e293b', 1: '#0ea5e9' }}
            activeBox={phase === 2}
          />
          <SlideGrid
            label={t('3. Verified Spray Zones', '3. सत्यापित सटीक छिड़काव')}
            grid={preview.treatment_mask}
            colorMap={{ 0: '#1e293b', 1: '#10b981' }}
            activeBox={phase === 3}
          />
        </motion.div>
      )}

      <SourceFooter
        sources={meta.sources}
        extraNote={t(
          `Measured across ${bundle?.completed_scenarios?.toLocaleString() || '10,000'} synthetic fields (seed=42). Blanket spray recommended on ${agg?.blanket_recommended_count ?? 0} widespread cases. Not field-validated.`,
          '10,000 सिंथेटिक खेतों पर आधारित अनुमान — वास्तविक खेत परीक्षण से सत्यापित नहीं।'
        )}
      />
    </div>
  );
}
