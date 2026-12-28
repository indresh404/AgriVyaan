import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Maximize2,
  X,
} from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: '6.5 AgriVyaan AI Intelligence Engine',
  steps: 4,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap', 'reading_level_target'],
  notes:
    'Slide 6.5 (4 crisp stages): 1. Detect & AOI Screening (MobileNetV3-Large 90.64% acc / 61.34% patch reduction); 2. Verify Close-Up Leaf (ConvNeXt-Small); 3. Multi-Signal Fusion & Zone B4 (0.5554 review); 4. Field Memory, Comparison & Action.',
};

const STAGES = [
  { id: 1, label: '1. Detect & AOI', title: 'Detect: Aerial Screening & AOI Reduction' },
  { id: 2, label: '2. Verify Leaf', title: 'Verify: Close-Up Disease Assessment' },
  { id: 3, label: '3. Fusion & B4', title: 'Multi-Signal Fusion & Zone B4' },
  { id: 4, label: '4. Memory & Eval', title: 'Field Memory, Model Eval & Action' },
];

// ---------------------------------------------------------------------------
// Stage 1: Detect & AOI Reduction (+ Optional Saved Eval Charts Toggle)
// ---------------------------------------------------------------------------
const DETECT_VIEWS = [
  { label: 'Original', src: '/presentation/survey/stage1_original-1280.webp' },
  { label: 'Patch Grid', src: '/presentation/assets/stage1_cell_grid.webp' },
  { label: 'ExG Heat', src: '/presentation/survey/stage1_exg_heat-1280.webp' },
  { label: 'Before AOI', src: '/presentation/survey/stage1_before-1280.webp' },
  { label: 'Flagged AOIs', src: '/presentation/survey/stage1_after-1280.webp' },
];

const EVAL_CHARTS = [
  { label: 'Confusion Matrix', src: '/presentation/assets/confusion_matrix.webp' },
  { label: 'ROC & PR Curves', src: '/presentation/assets/roc_pr_curves.webp' },
  { label: 'AOI vs Recall', src: '/presentation/assets/aoi_coverage.webp' },
  { label: 'Comparison', src: '/presentation/assets/metrics_comparison.webp' },
];

function Stage1Detect({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  const [imgIdx, setImgIdx] = useState(4);
  const [showCharts, setShowCharts] = useState(false);
  const [chartIdx, setChartIdx] = useState(0);

  const curList = showCharts ? EVAL_CHARTS : DETECT_VIEWS;
  const cur = curList[(showCharts ? chartIdx : imgIdx) % curList.length];

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.28fr) minmax(0, 0.95fr)', gap: 14 }}>
      {/* Left: Clean Image / Chart Viewer */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 7, minHeight: 0 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap' }}>
            {curList.map((v, i) => {
              const activeIdx = showCharts ? chartIdx : imgIdx;
              return (
                <button
                  key={v.label}
                  type="button"
                  onClick={() => (showCharts ? setChartIdx(i) : setImgIdx(i))}
                  style={{
                    fontSize: '0.67rem',
                    fontWeight: 700,
                    padding: '3px 8px',
                    borderRadius: 999,
                    cursor: 'pointer',
                    background: i === activeIdx ? 'var(--ok)' : 'var(--surface-solid)',
                    color: i === activeIdx ? '#07110b' : 'var(--muted)',
                    border: '1px solid var(--border)',
                  }}
                >
                  {v.label}
                </button>
              );
            })}
          </div>
          <button
            type="button"
            onClick={() => setShowCharts((s) => !s)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              fontSize: '0.67rem',
              fontWeight: 700,
              padding: '3px 9px',
              borderRadius: 999,
              cursor: 'pointer',
              background: showCharts ? 'rgba(240, 179, 66, 0.16)' : 'var(--surface-solid)',
              border: '1px solid var(--warn)',
              color: 'var(--warn)',
            }}
          >
            <BarChart3 size={11} /> {showCharts ? 'Back to Field' : 'Eval Charts'}
          </button>
        </div>

        <div
          onClick={() => onExpand(cur.src, cur.label)}
          style={{
            flex: 1,
            minHeight: 0,
            position: 'relative',
            borderRadius: 12,
            overflow: 'hidden',
            background: showCharts ? '#ffffff' : '#07110b',
            border: '1px solid var(--border-strong)',
            cursor: 'zoom-in',
            padding: showCharts ? 6 : 0,
          }}
        >
          <img src={cur.src} alt={cur.label} style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }} />
          <span style={{ position: 'absolute', right: 8, top: 8, padding: 5, borderRadius: 7, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
            <Maximize2 size={12} />
          </span>
        </div>
      </div>

      {/* Right: Concise Key Metrics */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'space-between' }}>
        <div style={{ padding: '10px 12px', borderRadius: 12, background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
          <div style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--ok)' }}>Fine-tuned MobileNetV3-Large</div>
          <div style={{ fontSize: '0.71rem', color: 'var(--muted)', marginTop: 2 }}>
            UAV Potato Alternaria 2022 · 224×224 patches · Threshold 0.70
          </div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 8 }}>
          {[
            { k: 'Accuracy', v: '90.64%', sub: 'n = 908 untouched (Jul 12)', c: 'var(--ok)' },
            { k: 'Recall / Prec', v: '89.1% / 86.3%', sub: 'F1: 87.70% · Bal Acc: 90.33%', c: 'var(--warn)' },
            { k: 'Patch Reduction', v: '61.34%', sub: '38.66% (351/908) flagged', c: 'var(--ok)' },
            { k: 'ROC-AUC', v: '0.9652', sub: '303/340 captured · 37 missed', c: 'var(--accent-cool)' },
          ].map((m) => (
            <div key={m.k} style={{ padding: '10px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: `1px solid ${m.c}` }}>
              <div style={{ fontSize: '0.67rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>{m.k}</div>
              <div className="tabular-nums" style={{ fontSize: '1.30rem', fontWeight: 800, color: m.c, margin: '2px 0' }}>{m.v}</div>
              <div style={{ fontSize: '0.66rem', color: 'var(--subtle)' }}>{m.sub}</div>
            </div>
          ))}
        </div>

        <div style={{ padding: '8px 11px', borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)', fontSize: '0.69rem', color: 'var(--muted)', lineHeight: 1.35 }}>
          <b>Date-grouped split:</b> Train 1,350 (Jul 4 &amp; 6) · Val 899 (Jul 8) · Test 908 (Jul 12).<br />
          Dataset patch results only — not measured field savings or guaranteed healthy unflagged patches.
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Stage 2: Verify — Close-Up Disease Assessment (No Healthy % shown)
// ---------------------------------------------------------------------------
type ReviewStatus = 'pending' | 'healthy_on_inspection' | 'suspected_disease' | 'confirmed_finding' | 'inconclusive';

interface CloseupAssessment {
  id: string;
  src: string;
  predictedTopClass: 'Late Blight' | 'Early Blight' | 'Healthy' | 'Unavailable';
  earlyBlightPct: number;
  lateBlightPct: number;
  thresholdPct: number;
  framingNote: string;
  zoneId: string | null;
  basePriority: number | null;
  defaultReview: ReviewStatus;
  reviewObservation: string;
  soilAvailable: boolean;
  soilEvidence: string;
  soilVisualNote: string;
  nextStep: string;
}

const CLOSEUPS: CloseupAssessment[] = [
  {
    id: '3.png',
    src: '/presentation/assets/survey_image_3.webp',
    predictedTopClass: 'Late Blight',
    earlyBlightPct: 20.6,
    lateBlightPct: 77.2,
    thresholdPct: 45.0,
    framingNote: 'Multi-plant row-crop view (1072×1467) — request a closer single-leaf photo for verification.',
    zoneId: 'B4',
    basePriority: 0.5554,
    defaultReview: 'suspected_disease',
    reviewObservation: 'Necrotic brown/yellow foliar lesions (moderate · Zone B4); no expert diagnosis yet.',
    soilAvailable: true,
    soilEvidence: 'Zone B4 linked: 18.0% VWC moisture (+0.06) · SHC N 118 / P 9 / pH 5.2 (+0.04)',
    soilVisualNote: 'Visual cue: dry/cracked soil (0 numeric adjustment; does not prove blight).',
    nextStep: 'Capture closer single-leaf photo & request agronomist review before treatment.',
  },
  {
    id: '1.png',
    src: '/presentation/assets/survey_image_1.webp',
    predictedTopClass: 'Late Blight',
    earlyBlightPct: 29.1,
    lateBlightPct: 66.7,
    thresholdPct: 45.0,
    framingNote: 'Multi-plant row-crop view (261×472) — request a closer single-leaf photo for verification.',
    zoneId: null,
    basePriority: null,
    defaultReview: 'healthy_on_inspection',
    reviewObservation: 'Green potato canopy confirmed healthy on visual inspection (disagrees with model).',
    soilAvailable: false,
    soilEvidence: 'Soil measurement unavailable for this image',
    soilVisualNote: 'Visual cue: dry soil between rows (0 numeric adjustment).',
    nextStep: 'Continue routine monitoring; raw model scores retained for audit.',
  },
  {
    id: '2.png',
    src: '/presentation/assets/survey_image_2.webp',
    predictedTopClass: 'Late Blight',
    earlyBlightPct: 32.3,
    lateBlightPct: 62.0,
    thresholdPct: 45.0,
    framingNote: 'Multi-plant row-crop view (265×462) — request a closer single-leaf photo for verification.',
    zoneId: null,
    basePriority: null,
    defaultReview: 'healthy_on_inspection',
    reviewObservation: 'Green potato canopy confirmed healthy on visual inspection (disagrees with model).',
    soilAvailable: false,
    soilEvidence: 'Soil measurement unavailable for this image',
    soilVisualNote: 'Visual cue: dry soil between rows (0 numeric adjustment).',
    nextStep: 'Continue routine monitoring; raw model scores retained for audit.',
  },
];

function getBackendAssessmentLabel(cu: CloseupAssessment): { label: string; tone: 'bad' | 'warn' | 'muted' } {
  if (cu.predictedTopClass === 'Unavailable') {
    return { label: 'Prediction unavailable.', tone: 'muted' };
  }
  if (cu.predictedTopClass === 'Healthy') {
    return { label: 'No clear blight prediction.', tone: 'muted' };
  }
  const topScore = Math.max(cu.earlyBlightPct, cu.lateBlightPct);
  if (topScore < cu.thresholdPct) {
    return { label: 'Inconclusive — human review required.', tone: 'warn' };
  }
  return {
    label: cu.predictedTopClass === 'Early Blight' ? 'Possible Early Blight' : 'Possible Late Blight',
    tone: 'bad',
  };
}

function getReviewBadge(status: ReviewStatus): { text: string; bg: string; fg: string; border: string } {
  if (status === 'healthy_on_inspection') {
    return {
      text: 'Healthy on operator inspection',
      bg: 'rgba(84, 214, 134, 0.16)',
      fg: 'var(--ok)',
      border: 'var(--ok)',
    };
  }
  if (status === 'suspected_disease') {
    return {
      text: 'Disease symptoms flagged by operator',
      bg: 'rgba(235, 87, 87, 0.18)',
      fg: 'var(--bad)',
      border: 'var(--bad)',
    };
  }
  if (status === 'confirmed_finding') {
    return {
      text: 'Confirmed finding recorded by reviewer',
      bg: 'rgba(235, 87, 87, 0.22)',
      fg: 'var(--bad)',
      border: 'var(--bad)',
    };
  }
  if (status === 'inconclusive') {
    return {
      text: 'Inconclusive on review',
      bg: 'rgba(148, 163, 184, 0.16)',
      fg: 'var(--muted)',
      border: 'var(--subtle)',
    };
  }
  return {
    text: 'Operator review pending',
    bg: 'rgba(240, 179, 66, 0.18)',
    fg: 'var(--warn)',
    border: 'var(--warn)',
  };
}

function Stage2Verify({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  const [sel, setSel] = useState(0); // 3.png is default
  const [reviews, setReviews] = useState<Record<string, ReviewStatus>>({
    '3.png': 'suspected_disease',
    '1.png': 'healthy_on_inspection',
    '2.png': 'healthy_on_inspection',
  });
  const [useLinkedSoil, setUseLinkedSoil] = useState(true);

  const cu = CLOSEUPS[sel] || CLOSEUPS[0];
  const assessment = getBackendAssessmentLabel(cu);
  const currentReview: ReviewStatus = reviews[cu.id] ?? cu.defaultReview;
  const reviewBadge = getReviewBadge(currentReview);
  const assessmentColor =
    assessment.tone === 'bad' ? 'var(--bad)' : assessment.tone === 'warn' ? 'var(--warn)' : 'var(--muted)';

  // Idempotent inspection priority calculation (matches backend fusion.py calculate_inspection_priority)
  const baseP = cu.basePriority ?? 0;
  const opAdj = currentReview === 'suspected_disease' ? 0.12 : currentReview === 'confirmed_finding' ? 0.16 : 0;
  const soilAdj = cu.soilAvailable && useLinkedSoil && cu.zoneId ? 0.10 : 0;
  const finalP = Math.min(1, Math.max(0, Number((baseP + opAdj + soilAdj).toFixed(4))));
  const finalBand = finalP >= 0.7 ? 'escalate' : finalP >= 0.4 ? 'review' : 'monitor';

  const diseaseBars: Array<{ label: string; pct: number; color: string }> = [
    { label: 'Early Blight', pct: cu.earlyBlightPct, color: 'var(--warn)' },
    { label: 'Late Blight', pct: cu.lateBlightPct, color: 'var(--bad)' },
  ];

  return (
    <div style={{ flex: 1, minHeight: 0, minWidth: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 0.44fr) minmax(0, 0.56fr)', gap: 12, alignItems: 'stretch' }}>
      {/* Left 44%: Selector + Contained Image (never stretched or cropped) */}
      <div style={{ display: 'grid', gridTemplateRows: 'auto minmax(0, 1fr) auto', gap: 6, minHeight: 0, minWidth: 0 }}>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {CLOSEUPS.map((c, i) => (
            <button
              key={c.id}
              type="button"
              onClick={() => setSel(i)}
              style={{
                padding: '4px 11px',
                borderRadius: 999,
                cursor: 'pointer',
                fontSize: '0.72rem',
                fontWeight: 700,
                background: i === sel ? 'var(--ok)' : 'var(--surface-solid)',
                color: i === sel ? '#07110b' : 'var(--muted)',
                border: '1px solid var(--border)',
              }}
            >
              {c.id}
            </button>
          ))}
        </div>
        <div
          key={cu.id}
          onClick={() => onExpand(cu.src, cu.id)}
          style={{
            minHeight: 0,
            minWidth: 0,
            position: 'relative',
            borderRadius: 12,
            overflow: 'hidden',
            background: '#07110b',
            border: '1.5px solid var(--border-strong)',
            cursor: 'zoom-in',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            animation: 'fadeSlideIn 260ms ease',
          }}
        >
          <img
            src={cu.src}
            alt={`Survey field image ${cu.id}`}
            style={{ maxWidth: '100%', maxHeight: '100%', width: 'auto', height: 'auto', objectFit: 'contain', display: 'block' }}
          />
          <span style={{ position: 'absolute', right: 8, top: 8, padding: 5, borderRadius: 7, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
            <Maximize2 size={12} />
          </span>
        </div>
        <div style={{ padding: '5px 9px', borderRadius: 8, background: 'var(--surface-solid)', border: '1px solid var(--border)', fontSize: '0.66rem', color: 'var(--muted)' }}>
          <b style={{ color: 'var(--warn)' }}>Limitation:</b> {cu.framingNote}
        </div>
      </div>

      {/* Right 56%: Model Screening, Operator Review, Soil Context & Priority Progression */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 7, justifyContent: 'flex-start', minHeight: 0, minWidth: 0, overflowY: 'auto' }}>
        {/* 1. Model Screening + Model Scores */}
        <div style={{ padding: '8px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: '1px solid var(--border)', display: 'grid', gap: 6 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.76rem', fontWeight: 800, color: 'var(--accent-cool)' }}>
              Model screening: {assessment.label}
            </span>
            <span style={{ fontSize: '0.64rem', color: 'var(--muted)' }}>
              ConvNeXt-Small (unmodified scores)
            </span>
          </div>
          <div style={{ fontSize: '0.67rem', fontWeight: 800, color: 'var(--text)', textTransform: 'uppercase' }}>
            Model scores
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 10 }}>
            {diseaseBars.map((b) => (
              <div key={b.label}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', fontWeight: 700 }}>
                  <span>{b.label}</span>
                  <span className="tabular-nums" style={{ color: b.color }}>{b.pct.toFixed(1)}%</span>
                </div>
                <div style={{ height: 8, borderRadius: 999, background: 'var(--bg-elevated)', overflow: 'hidden', marginTop: 3 }}>
                  <div style={{ width: `${b.pct}%`, height: '100%', background: b.color, borderRadius: 999, transition: 'width 420ms ease' }} />
                </div>
              </div>
            ))}
          </div>
          <div style={{ fontSize: '0.64rem', color: 'var(--muted)' }}>
            Scores reflect model predictions, not disease severity or a confirmed diagnosis.
          </div>
        </div>

        {/* 2. Operator Review (separate from model prediction) */}
        <div style={{ padding: '7px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: `1.5px solid ${reviewBadge.border}`, display: 'grid', gap: 4 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.68rem', fontWeight: 800, color: 'var(--muted)', textTransform: 'uppercase' }}>Operator review</span>
            <span style={{ fontSize: '0.68rem', fontWeight: 800, padding: '2px 8px', borderRadius: 999, background: reviewBadge.bg, color: reviewBadge.fg, border: `1px solid ${reviewBadge.border}` }}>
              {reviewBadge.text}
            </span>
          </div>
          <div style={{ fontSize: '0.7rem', color: 'var(--text)' }}>{cu.reviewObservation}</div>
          <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', marginTop: 2 }}>
            {(
              [
                ['healthy_on_inspection', 'Healthy'],
                ['suspected_disease', 'Flag disease'],
                ['pending', 'Pending'],
              ] as Array<[ReviewStatus, string]>
            ).map(([val, lbl]) => (
              <button
                key={val}
                type="button"
                onClick={() => setReviews((p) => ({ ...p, [cu.id]: val }))}
                style={{
                  padding: '2px 8px',
                  borderRadius: 999,
                  fontSize: '0.63rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  background: currentReview === val ? 'var(--accent-cool)' : 'var(--bg-elevated)',
                  color: currentReview === val ? '#07110b' : 'var(--text)',
                  border: '1px solid var(--border)',
                }}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>

        {/* 3. Soil Context & Linked Evidence */}
        <div style={{ padding: '7px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: `1px solid ${cu.soilAvailable && useLinkedSoil ? 'var(--warn)' : 'var(--border)'}`, display: 'grid', gap: 3 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.68rem', fontWeight: 800, color: 'var(--earth)', textTransform: 'uppercase' }}>Soil context</span>
            {cu.soilAvailable && (
              <button
                type="button"
                onClick={() => setUseLinkedSoil((v) => !v)}
                style={{
                  padding: '2px 8px',
                  borderRadius: 999,
                  fontSize: '0.62rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  background: useLinkedSoil ? 'rgba(240,179,66,0.2)' : 'var(--bg-elevated)',
                  color: useLinkedSoil ? 'var(--warn)' : 'var(--muted)',
                  border: '1px solid var(--border)',
                }}
              >
                {useLinkedSoil ? 'Linked Zone B4 soil: ON' : 'Soil unavailable: OFF'}
              </button>
            )}
          </div>
          <div style={{ fontSize: '0.69rem', color: cu.soilAvailable && useLinkedSoil ? 'var(--text)' : 'var(--muted)' }}>
            {cu.soilAvailable && !useLinkedSoil ? 'Soil data marked unavailable (0.00 adjustment).' : cu.soilEvidence}
          </div>
          <div style={{ fontSize: '0.64rem', color: 'var(--muted)' }}>{cu.soilVisualNote}</div>
        </div>

        {/* 4. Inspection Priority (Step-by-Step Increase from Base -> Operator -> Soil) */}
        <div style={{ padding: '7px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: `1.5px solid ${cu.zoneId ? assessmentColor : 'var(--border)'}`, display: 'grid', gap: 4 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.68rem', fontWeight: 800, color: 'var(--text)', textTransform: 'uppercase' }}>
              Inspection priority {cu.zoneId ? `(Zone ${cu.zoneId})` : '(Image-level only)'}
            </span>
            <span className="tabular-nums" style={{ fontSize: '0.82rem', fontWeight: 800, color: finalBand === 'escalate' ? 'var(--bad)' : finalBand === 'review' ? 'var(--warn)' : 'var(--ok)' }}>
              {cu.zoneId ? `${(finalP * 100).toFixed(1)}% (${finalP.toFixed(4)} · ${finalBand})` : 'No zone boost (0.0000)'}
            </span>
          </div>
          {cu.zoneId && (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 6, fontSize: '0.64rem' }}>
              <div style={{ padding: '4px 6px', borderRadius: 7, background: 'var(--bg-elevated)' }}>
                <div style={{ color: 'var(--muted)' }}>Base Zone B4</div>
                <div className="tabular-nums" style={{ fontWeight: 800, color: 'var(--text)' }}>{(baseP * 100).toFixed(1)}%</div>
              </div>
              <div style={{ padding: '4px 6px', borderRadius: 7, background: 'var(--bg-elevated)' }}>
                <div style={{ color: 'var(--muted)' }}>+ Operator flag</div>
                <div className="tabular-nums" style={{ fontWeight: 800, color: opAdj > 0 ? 'var(--warn)' : 'var(--muted)' }}>+{(opAdj * 100).toFixed(1)}%</div>
              </div>
              <div style={{ padding: '4px 6px', borderRadius: 7, background: 'var(--bg-elevated)' }}>
                <div style={{ color: 'var(--muted)' }}>+ Linked soil</div>
                <div className="tabular-nums" style={{ fontWeight: 800, color: soilAdj > 0 ? 'var(--bad)' : 'var(--muted)' }}>+{(soilAdj * 100).toFixed(1)}%</div>
              </div>
            </div>
          )}
          <div style={{ fontSize: '0.66rem', color: 'var(--muted)' }}>
            <b>Next step:</b> {cu.nextStep}
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Stage 3: Multi-Signal Fusion & Zone B4 Worked Example
// ---------------------------------------------------------------------------
const FUSION_SIGNALS = [
  { name: 'Aerial anomaly', w: '0.25', c: 'var(--warn)' },
  { name: 'Field history', w: '0.20', c: 'var(--warn)' },
  { name: 'Weather (Open-Meteo)', w: '0.15', c: 'var(--ok)' },
  { name: 'Growth stage', w: '0.15', c: 'var(--ok)' },
  { name: 'Spot recency', w: '0.10', c: 'var(--accent-cool)' },
  { name: 'Neighbour alert', w: '0.15 (N/A)', c: 'var(--subtle)' },
  { name: 'Soil card & SACHET', w: 'Prior / Rules', c: 'var(--earth)' },
  { name: 'Close-up leaf', w: 'Linked AOI', c: 'var(--accent-cool)' },
];

function Stage3FusionB4({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  return (
    <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 0.95fr)', gap: 14 }}>
      {/* Left: Fusion Signals + Deterministic Output */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'space-between' }}>
        <div style={{ fontSize: '0.76rem', color: 'var(--muted)' }}>
          “One image cannot explain the entire field.” Weights below are <b>starting values</b> (`run_20261226_134122_3d2e`).
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 7 }}>
          {FUSION_SIGNALS.map((s) => (
            <div key={s.name} style={{ padding: '7px 10px', borderRadius: 9, background: 'var(--surface-solid)', border: `1px solid ${s.c}`, display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.73rem' }}>
              <span style={{ fontWeight: 700, color: 'var(--text)' }}>{s.name}</span>
              <span className="tabular-nums" style={{ fontWeight: 800, color: s.c }}>{s.w}</span>
            </div>
          ))}
        </div>

        <div style={{ padding: 12, borderRadius: 12, background: 'rgba(240, 179, 66, 0.14)', border: '1.5px solid var(--warn)' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.88rem', fontWeight: 800, color: 'var(--warn)' }}>Top Zone B4 · Priority 0.5554 (Review)</span>
            <span style={{ fontSize: '0.66rem', fontWeight: 700, color: 'var(--text)' }}>Next: Operator Verify</span>
          </div>
          <div style={{ fontSize: '0.73rem', color: 'var(--text)', marginTop: 4, lineHeight: 1.35 }}>
            Green cover 16.36% (lowest) · Worse vs 7.2d ago · Weather 0.80 · Tuber initiation 0.80 · Soil card baseline · Close-up verify pending.
          </div>
        </div>

        <div style={{ fontSize: '0.69rem', color: 'var(--muted)' }}>
          Missing neighbour data = unavailable (0 weight), not zero-risk. <b>Priority score ≠ disease probability.</b>
        </div>
      </div>

      {/* Right: Zone Heatmap */}
      <div
        onClick={() => onExpand('/presentation/assets/stage1_zone_heatmap.webp', 'Zone Heatmap — Zone B4')}
        style={{ position: 'relative', borderRadius: 12, overflow: 'hidden', background: '#07110b', border: '1.5px solid var(--border-strong)', cursor: 'zoom-in' }}
      >
        <img src="/presentation/assets/stage1_zone_heatmap.webp" alt="Zone heatmap highlighting Zone B4" style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }} />
        <span style={{ position: 'absolute', left: 10, bottom: 10, padding: '4px 10px', borderRadius: 999, background: 'rgba(7,17,11,0.86)', border: '1px solid var(--warn)', color: 'var(--warn)', fontSize: '0.72rem', fontWeight: 800 }}>
          Zone B4 · Priority: Review
        </span>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Stage 4: Field Memory, Model Comparison & Action
// ---------------------------------------------------------------------------
const EVAL_ROWS = [
  { name: 'Majority baseline', acc: '62.56%', prec: 'N/A', rec: '0.00%', f1: '0.00%', best: false },
  { name: 'Vegetation anomaly', acc: '52.09%', prec: '42.07%', rec: '74.12%', f1: '53.67%', best: false },
  { name: 'Fine-tuned MobileNetV3', acc: '90.64%', prec: '86.32%', rec: '89.12%', f1: '87.70%', best: true },
  { name: 'Combined veg + aerial', acc: '83.81%', prec: '88.76%', rec: '65.00%', f1: '75.04%', best: false },
];

function Stage4MemoryEval() {
  const flow = ['Current Scan', 'Past Scan Compare', 'Zone Ranking', 'Operator Verify', 'Farmer Report'];

  return (
    <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10, justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 4, flexWrap: 'wrap' }}>
        {flow.map((s, i) => (
          <div key={s} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
            <span style={{ padding: '4px 10px', borderRadius: 999, background: 'var(--surface-solid)', border: '1.5px solid var(--ok)', fontSize: '0.70rem', fontWeight: 800, color: 'var(--ok)' }}>
              {i + 1}. {s}
            </span>
            {i < flow.length - 1 && <ArrowRight size={13} color="var(--muted)" />}
          </div>
        ))}
      </div>

      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1.1fr)', gap: 12 }}>
        {/* Left: Field Memory KPIs */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 8 }}>
          {[
            { k: 'Green Cover', v: '38.21% → 42.46%', sub: '+4.25% vs 7.2d before', c: 'var(--ok)' },
            { k: 'Weak Area Size', v: '24.64 → 28.00 m²', sub: '7 flagged areas (4.33%)', c: 'var(--warn)' },
            { k: 'Worse Zones', v: '8 Zones', sub: 'E2, C3, B4, D4, A5, C5, F5, B6', c: 'var(--bad)' },
            { k: 'Farmer Report', v: 'Fog 3.56 + Voice', sub: 'Local language audio + PDF', c: 'var(--accent-cool)' },
          ].map((c) => (
            <div key={c.k} style={{ padding: 10, borderRadius: 11, background: 'var(--surface-solid)', border: `1px solid ${c.c}`, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
              <div style={{ fontSize: '0.66rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>{c.k}</div>
              <div className="tabular-nums" style={{ fontSize: '1.12rem', fontWeight: 800, color: c.c, margin: '3px 0' }}>{c.v}</div>
              <div style={{ fontSize: '0.66rem', color: 'var(--subtle)' }}>{c.sub}</div>
            </div>
          ))}
        </div>

        {/* Right: Held-out Model Comparison Table */}
        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 8 }}>
          <div style={{ borderRadius: 11, overflow: 'hidden', background: 'var(--surface-solid)', border: '1px solid var(--border)' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.73rem' }}>
              <thead>
                <tr style={{ background: 'var(--bg-elevated)', color: 'var(--muted)', textAlign: 'left' }}>
                  <th style={{ padding: '7px 9px' }}>Pipeline (n=908)</th>
                  <th style={{ padding: '7px 6px' }}>Acc</th>
                  <th style={{ padding: '7px 6px' }}>Prec</th>
                  <th style={{ padding: '7px 6px' }}>Rec</th>
                  <th style={{ padding: '7px 6px' }}>F1</th>
                </tr>
              </thead>
              <tbody>
                {EVAL_ROWS.map((r) => (
                  <tr key={r.name} style={{ background: r.best ? 'rgba(108, 212, 130, 0.14)' : undefined, fontWeight: r.best ? 800 : 500, borderTop: '1px solid var(--border)' }}>
                    <td style={{ padding: '7px 9px', color: r.best ? 'var(--ok)' : 'var(--text)' }}>{r.name}</td>
                    <td className="tabular-nums" style={{ padding: '7px 6px' }}>{r.acc}</td>
                    <td className="tabular-nums" style={{ padding: '7px 6px' }}>{r.prec}</td>
                    <td className="tabular-nums" style={{ padding: '7px 6px' }}>{r.rec}</td>
                    <td className="tabular-nums" style={{ padding: '7px 6px' }}>{r.f1}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div style={{ padding: '8px 10px', borderRadius: 10, background: 'var(--surface-solid)', border: '1px solid var(--border)', fontSize: '0.68rem', color: 'var(--muted)', lineHeight: 1.35 }}>
            Combined veg + aerial raised precision (88.76%) but missed more positives (65.00% recall); fine-tuned MobileNetV3 gave the best recall/F1 balance. YOLO detector is disabled (no weights).
          </div>
        </div>
      </div>

      <div style={{ padding: '9px 14px', borderRadius: 11, background: 'var(--surface-solid)', border: '1.5px solid var(--ok)', textAlign: 'center', fontSize: '0.94rem', fontWeight: 800, color: 'var(--ok)' }}>
        “Detect suspicious areas. Verify with evidence. Prioritise action.”
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 6.5 Component
// ---------------------------------------------------------------------------
export default function Slide120AiEngine({ active, step, reducedMotion, t }: SlideProps) {
  const [stageIdx, setStageIdx] = useState<number>(step);
  const [techView, setTechView] = useState<boolean>(false);
  const [expanded, setExpanded] = useState<{ src: string; title: string } | null>(null);

  useEffect(() => {
    setStageIdx(Math.max(0, Math.min(STAGES.length - 1, step)));
  }, [step]);

  const current = STAGES[stageIdx] || STAGES[0];

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <span className="pres-pill">
            {t('Slide 6.5 — AgriVyaan AI Intelligence Engine (Detect → Verify → Act)', 'स्लाइड 6.5 — एग्रीव्यान AI इंजन')}
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }}>
            {STAGES.map((st, idx) => (
              <button
                key={st.id}
                type="button"
                onClick={() => {
                  setTechView(false);
                  setStageIdx(idx);
                }}
                style={{
                  fontSize: '0.70rem',
                  fontWeight: 700,
                  padding: '4px 10px',
                  borderRadius: 999,
                  cursor: 'pointer',
                  border: `1px solid ${!techView && idx === stageIdx ? 'var(--ok)' : 'var(--border)'}`,
                  background: !techView && idx === stageIdx ? 'var(--ok)' : 'var(--surface-solid)',
                  color: !techView && idx === stageIdx ? '#07110b' : 'var(--muted)',
                }}
              >
                {st.label}
              </button>
            ))}
          </div>
        </div>

        <AnimatedHeadline
          text={techView ? 'Technical Architecture (FastAPI + ONNX + PyTorch)' : current.title}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
      </div>

      <div key={`${stageIdx}-${techView}`} style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', margin: '6px 0' }}>
        {techView ? (
          <div style={{ flex: 1, display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 12 }}>
            {[
              { t: 'Stage 1 Aerial Engine', d: 'OpenCV ExG + VARI + HSV + Otsu + grid anomaly scoring + MobileNetV3-Large ONNX patch classifier (90.64% acc on UAV 2022).', c: 'var(--warn)' },
              { t: 'Stage 2 Leaf Classifier', d: 'ConvNeXt-Small (ixrbhii/potato-disease-convnext) on CPU via PyTorch + timm, 224×224 RGB, softmax scores + quality gate. Operator verification required.', c: 'var(--accent-cool)' },
              { t: 'Deterministic Fusion & Risk', d: 'Weighted zone priority (starting values: 0.25 anomaly, 0.20 change, 0.15 weather, 0.15 stage, 0.10 recency) + Open-Meteo & NDMA SACHET rules.', c: 'var(--ok)' },
              { t: 'Disabled Models', d: 'yolo_blight remains disabled (requires bounding-box labels; no trained weights). Dataset patch results are not field-trial accuracy.', c: 'var(--bad)' },
            ].map((box) => (
              <div key={box.t} style={{ padding: 16, borderRadius: 12, background: 'var(--surface-solid)', border: `1.5px solid ${box.c}` }}>
                <div style={{ fontSize: '0.92rem', fontWeight: 800, color: box.c }}>{box.t}</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 6, lineHeight: 1.45 }}>{box.d}</div>
              </div>
            ))}
          </div>
        ) : (
          <>
            {stageIdx === 0 && <Stage1Detect onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 1 && <Stage2Verify onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 2 && <Stage3FusionB4 onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 3 && <Stage4MemoryEval />}
          </>
        )}
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <div style={{ display: 'flex', gap: 6 }}>
          <button type="button" onClick={() => setStageIdx((p) => Math.max(0, p - 1))} disabled={stageIdx === 0} style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '4px 10px', borderRadius: 999, background: 'var(--surface-solid)', border: '1px solid var(--border)', color: 'var(--text)', cursor: 'pointer', fontSize: '0.72rem', fontWeight: 700, opacity: stageIdx === 0 ? 0.4 : 1 }}>
            <ChevronLeft size={13} /> Prev
          </button>
          <button type="button" onClick={() => setStageIdx((p) => Math.min(STAGES.length - 1, p + 1))} disabled={stageIdx === STAGES.length - 1} style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '4px 10px', borderRadius: 999, background: 'var(--surface-solid)', border: '1px solid var(--border)', color: 'var(--text)', cursor: 'pointer', fontSize: '0.72rem', fontWeight: 700, opacity: stageIdx === STAGES.length - 1 ? 0.4 : 1 }}>
            Next <ChevronRight size={13} />
          </button>
        </div>

        <button
          type="button"
          onClick={() => setTechView((v) => !v)}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '5px 12px',
            borderRadius: 999,
            fontSize: '0.72rem',
            fontWeight: 700,
            cursor: 'pointer',
            background: 'rgba(108, 212, 130, 0.14)',
            border: '1.5px solid var(--ok)',
            color: 'var(--ok)',
          }}
        >
          {techView ? <ArrowLeft size={13} /> : <Cpu size={13} />}
          {techView ? 'Back to AI Stages' : 'View Technical Architecture'}
        </button>
      </div>

      {expanded && (
        <div onClick={() => setExpanded(null)} style={{ position: 'fixed', inset: 0, zIndex: 999, background: 'rgba(0,0,0,0.86)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', padding: 24 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', maxWidth: 980, marginBottom: 10, color: '#fff' }}>
            <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>{expanded.title}</span>
            <button type="button" onClick={() => setExpanded(null)} style={{ background: 'transparent', border: 'none', color: '#fff', cursor: 'pointer' }}>
              <X size={22} />
            </button>
          </div>
          <img src={expanded.src} alt={expanded.title} style={{ maxWidth: '92vw', maxHeight: '82vh', objectFit: 'contain', borderRadius: 12, background: '#fff' }} />
        </div>
      )}

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 6.5: Measured UAV 2022 test split (n=908) & run_20261226_134122_3d2e outputs; author ConvNeXt benchmark (96% / 247 images) is separate."
      />
    </div>
  );
}
