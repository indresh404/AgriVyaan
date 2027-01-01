import { useEffect, useState } from 'react';
import {
  ArrowLeft,
  Award,
  ChevronLeft,
  ChevronRight,
  CloudRain,
  Cpu,
  Droplets,
  Eye,
  FlaskConical,
  History,
  Maximize2,
  Pause,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sprout,
  Target,
  TrendingUp,
  X,
} from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: '6.5 AgriVyaan AI Intelligence Engine',
  steps: 6,
  adSeconds: 22,
  ad: 'full',
  sources: ['lab_to_field_ai_gap', 'reading_level_target'],
  notes:
    'Slide 6.5 (6 visual AI steps): 1. Farmer POV vs Aerial View; 2. Stage 1 ExG Heat, Color Classes & Circular AOIs; 3. Stage 2 Close-ups 1-3 + Model Accuracy & Spot Detection; 4. Full-Field Single-AOI Pinpoint; 5. Growth Delta, Soil Nutrient Deficiency & Suggested Treatment; 6. Tomorrow Rain, Agricultural Disasters (NADAMS/Reservoir/Bhuvan) & Field Memory.',
};

const STAGES = [
  { id: 1, label: '1. POV vs Aerial', title: 'Step 1: Farmer Ground POV vs Aerial View' },
  { id: 2, label: '2. Stage 1 & AOI', title: 'Step 2: Stage 1 Color Processing & Circular AOIs' },
  { id: 3, label: '3. Stage 2 & Accuracy', title: 'Step 3: Stage 2 Spot Detection, Close-Ups & Model Accuracy' },
  { id: 4, label: '4. Spot Pinpoint', title: 'Step 4: Full-Field AOI Pinpoint (Close-up 3)' },
  { id: 5, label: '5. Growth & Soil', title: 'Step 5: Growth Delta, Soil Deficiency & Treatment' },
  { id: 6, label: '6. Water & Disasters', title: 'Step 6: Irrigation, Agricultural Disasters & Field Memory' },
];

const SLIDE_CSS = `
@keyframes aiFadeUp {
  from { opacity: 0; transform: translateY(10px) scale(0.99); }
  to   { opacity: 1; transform: translateY(0) scale(1); }
}
@keyframes aiBarGrow {
  from { transform: scaleX(0); }
  to   { transform: scaleX(1); }
}
@keyframes aiPulseGlow {
  0%, 100% { box-shadow: 0 0 0 0 rgba(84, 214, 134, 0.35); }
  50%      { box-shadow: 0 0 18px 3px rgba(84, 214, 134, 0.55); }
}
.ai-step-enter { animation: aiFadeUp 340ms cubic-bezier(0.22, 1, 0.36, 1) both; }
.ai-card-hover { transition: transform 200ms ease, border-color 200ms ease, box-shadow 200ms ease; }
.ai-card-hover:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(0, 0, 0, 0.28); }
.ai-bar-fill { transform-origin: left center; animation: aiBarGrow 550ms cubic-bezier(0.22, 1, 0.36, 1) both; }
.ai-walkthrough-glow { animation: aiPulseGlow 2.4s ease-in-out infinite; }
`;

// ---------------------------------------------------------------------------
// Step 1: Farmer POV vs Aerial View (No highlights on aerial)
// ---------------------------------------------------------------------------
function Step1PovVsAerial({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  return (
    <div className="ai-step-enter" style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 10 }}>
      <div
        style={{
          padding: '8px 12px',
          borderRadius: 11,
          background: 'var(--surface-solid)',
          border: '1px solid var(--border)',
          fontSize: '0.75rem',
          color: 'var(--text)',
          lineHeight: 1.4,
        }}
      >
        <strong style={{ color: 'var(--warn)' }}>Why Aerial Beats Ground POV:</strong> From a farmer&apos;s ground-level
        view, overlapping potato rows block line-of-sight and hide early stress pockets just a few metres inside the
        field. A top-down aerial survey captures the entire canopy geometry at once — making spatial gaps and colour
        shifts immediately visible before any AI overlay is applied.
      </div>

      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 12 }}>
        <div
          className="ai-card-hover"
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
            minHeight: 0,
            padding: 10,
            borderRadius: 12,
            background: 'var(--surface-solid)',
            border: '1px solid var(--border)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.76rem', fontWeight: 800, color: 'var(--warn)', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Eye size={13} /> Farmer&apos;s Ground POV
            </span>
            <span style={{ fontSize: '0.65rem', fontWeight: 700, padding: '2px 8px', borderRadius: 999, background: 'rgba(240,179,66,0.16)', color: 'var(--warn)' }}>
              Limited Visibility
            </span>
          </div>
          <div
            onClick={() => onExpand('/assets/survey/full_field2.jpeg', "Farmer's Ground-Level POV")}
            style={{ flex: 1, minHeight: 0, position: 'relative', borderRadius: 10, overflow: 'hidden', background: '#07110b', cursor: 'zoom-in' }}
          >
            <img src="/assets/survey/full_field2.jpeg" alt="Farmer ground-level perspective of potato crop rows" style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }} />
            <span style={{ position: 'absolute', right: 8, top: 8, padding: 5, borderRadius: 7, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
              <Maximize2 size={12} />
            </span>
          </div>
          <div style={{ fontSize: '0.68rem', color: 'var(--muted)' }}>
            Foreground leaves obscure inner-row lesions, uneven growth, and early blight pockets.
          </div>
        </div>

        <div
          className="ai-card-hover"
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
            minHeight: 0,
            padding: 10,
            borderRadius: 12,
            background: 'var(--surface-solid)',
            border: '1.5px solid var(--ok)',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <span style={{ fontSize: '0.76rem', fontWeight: 800, color: 'var(--ok)', display: 'inline-flex', alignItems: 'center', gap: 5 }}>
              <Target size={13} /> Aerial Survey View (Unmarked)
            </span>
            <span style={{ fontSize: '0.65rem', fontWeight: 700, padding: '2px 8px', borderRadius: 999, background: 'rgba(84,214,134,0.16)', color: 'var(--ok)' }}>
              Full-Field Clarity
            </span>
          </div>
          <div
            onClick={() => onExpand('/presentation/survey/stitched_field.png', 'Reconstructed Aerial Survey View (16 Tiles Stitched)')}
            style={{ flex: 1, minHeight: 0, position: 'relative', borderRadius: 10, overflow: 'hidden', background: '#07110b', cursor: 'zoom-in' }}
          >
            <img src="/presentation/survey/stitched_field.png" alt="Top-down stitched aerial view of the full potato field from 16 drone tiles" style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }} />
            <span style={{ position: 'absolute', right: 8, top: 8, padding: 5, borderRadius: 7, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
              <Maximize2 size={12} />
            </span>
          </div>
          <div style={{ fontSize: '0.68rem', color: 'var(--muted)' }}>
            Every row, bare-soil gap, and canopy density gradient is visible in one frame — ready for Stage 1 AI.
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Step 2: Stage 1 Full-Color Processing & Circular AOI Highlight (No Stage 2 accuracy here)
// ---------------------------------------------------------------------------
const STAGE1_VIEWS = [
  {
    label: '4×4 Stitched Tiles',
    src: '/presentation/survey/stitched_field_preview.png',
    desc: '16 aerial tiles (tile-a1 to tile-d4) inspected and reconstructed into one georeferenced full-field image.',
  },
  {
    label: 'Circular AOIs',
    src: '/presentation/survey/stage1_aoi_circles.png',
    desc: 'All 7 detected Areas of Interest (P1–P7) highlighted with circular rings on the full aerial field.',
  },
  {
    label: 'ExG Heat (Red/Green)',
    src: '/presentation/survey/stage1_exg_heat.png',
    desc: 'Full-resolution Excess Green (ExG) thermal-style vegetation map: high vigour in warm/red-green vs stressed soil.',
  },
  {
    label: 'Color Classes (HSV)',
    src: '/presentation/survey/stage1_classes.png',
    desc: 'HSV tissue segmentation: green healthy foliage, yellow/dry stress, brown necrosis, and bare soil.',
  },
  {
    label: 'Plant Mask',
    src: '/presentation/survey/stage1_plant_mask.png',
    desc: 'Adaptive Otsu thresholding isolates pure foliage pixels so bare soil never skews disease scores.',
  },
  {
    label: '2m Cell Grid',
    src: '/presentation/survey/stage1_cell_grid.png',
    desc: '2 m × 2 m spatial grid with red-hatched poor cells merged into ranked AOI polygons.',
  },
  {
    label: 'Raw Aerial',
    src: '/presentation/survey/stage1_original.png',
    desc: 'Unprocessed orthorectified aerial capture aligned to the KML crop boundary (646.9 m²).',
  },
];

function Step2Stage1AndAoi({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  const [viewIdx, setViewIdx] = useState(0); // Default to Circular AOIs
  const cur = STAGE1_VIEWS[viewIdx] || STAGE1_VIEWS[0];

  return (
    <div className="ai-step-enter" style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.38fr) minmax(0, 0.85fr)', gap: 12 }}>
      {/* Left: Full-Resolution Stage 1 Image Switcher */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 7, minHeight: 0 }}>
        <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap' }}>
          {STAGE1_VIEWS.map((v, i) => (
            <button
              key={v.label}
              type="button"
              onClick={() => setViewIdx(i)}
              style={{
                fontSize: '0.67rem',
                fontWeight: 700,
                padding: '4px 9px',
                borderRadius: 999,
                cursor: 'pointer',
                transition: 'all 180ms ease',
                background: i === viewIdx ? 'var(--ok)' : 'var(--surface-solid)',
                color: i === viewIdx ? '#07110b' : 'var(--muted)',
                border: `1px solid ${i === viewIdx ? 'var(--ok)' : 'var(--border)'}`,
              }}
            >
              {v.label}
            </button>
          ))}
        </div>

        <div
          onClick={() => onExpand(cur.src, `Stage 1 — ${cur.label}`)}
          style={{
            flex: 1,
            minHeight: 0,
            position: 'relative',
            borderRadius: 12,
            overflow: 'hidden',
            background: '#07110b',
            border: '1.5px solid var(--border-strong)',
            cursor: 'zoom-in',
          }}
        >
          <img
            key={cur.src}
            src={cur.src}
            alt={`Stage 1 aerial processing view: ${cur.label}`}
            className="ai-step-enter"
            style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
          />
          <span style={{ position: 'absolute', right: 8, top: 8, padding: 5, borderRadius: 7, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
            <Maximize2 size={12} />
          </span>
          <span style={{ position: 'absolute', left: 10, bottom: 10, padding: '4px 10px', borderRadius: 999, background: 'rgba(7,17,11,0.88)', border: '1px solid var(--ok)', color: 'var(--ok)', fontSize: '0.68rem', fontWeight: 700 }}>
            {cur.label}
          </span>
        </div>

        <div style={{ padding: '6px 10px', borderRadius: 9, background: 'var(--surface-solid)', border: '1px solid var(--border)', fontSize: '0.69rem', color: 'var(--muted)' }}>
          {cur.desc}
        </div>
      </div>

      {/* Right: Stage 1 Spatial Screening Summary (No Stage 2 accuracy metrics here) */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'space-between' }}>
        <div className="ai-card-hover" style={{ padding: '10px 12px', borderRadius: 12, background: 'var(--surface-solid)', border: '1px solid var(--ok)' }}>
          <div style={{ fontSize: '0.8rem', fontWeight: 800, color: 'var(--ok)' }}>What Stage 1 Aerial AI Computed</div>
          <ul style={{ margin: '6px 0 0 16px', padding: 0, fontSize: '0.7rem', color: 'var(--text)', lineHeight: 1.45 }}>
            <li><strong>ExG &amp; VARI Maps:</strong> Scores chlorophyll vigour across every 2 m × 2 m cell inside the KML boundary.</li>
            <li><strong>HSV Tissue Classes:</strong> Separates healthy green foliage from yellow stress, brown spots, and bare soil.</li>
            <li><strong>Circular AOI Isolation:</strong> Flags 7 weak canopy pockets (P1–P7) for targeted close-up drone inspection.</li>
          </ul>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 8 }}>
          {[
            { k: 'Green Canopy', v: '42.46%', sub: '32.17% plant pixel share', c: 'var(--ok)' },
            { k: 'Weak Area', v: '28.0 m²', sub: '4.33% of 646.9 m² crop', c: 'var(--warn)' },
            { k: 'Circular AOIs', v: '7 Flagged', sub: 'P1–P7 ranked by severity', c: 'var(--bad)' },
            { k: 'Flight Saved', v: '61.34%', sub: 'Skip healthy zones in Stage 2', c: 'var(--accent-cool)' },
          ].map((m) => (
            <div key={m.k} className="ai-card-hover" style={{ padding: '9px 10px', borderRadius: 11, background: 'var(--surface-solid)', border: `1px solid ${m.c}` }}>
              <div style={{ fontSize: '0.64rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase' }}>{m.k}</div>
              <div className="tabular-nums" style={{ fontSize: '1.18rem', fontWeight: 800, color: m.c, margin: '2px 0' }}>{m.v}</div>
              <div style={{ fontSize: '0.64rem', color: 'var(--subtle)' }}>{m.sub}</div>
            </div>
          ))}
        </div>

        <div style={{ padding: '8px 10px', borderRadius: 10, background: 'rgba(240,179,66,0.12)', border: '1px solid var(--warn)', fontSize: '0.69rem', color: 'var(--text)' }}>
          <strong style={{ color: 'var(--warn)' }}>Next Step (Stage 2):</strong> Drone captures close-ups inside these circular AOIs so the disease classifier can verify leaf symptoms &amp; model confidence.
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Step 3: Stage 2 Close-ups 1, 2 & 3 + Model Accuracy & Spot Detection
// ---------------------------------------------------------------------------
interface CloseupItem {
  id: string;
  label: string;
  src: string;
  spotOverlaySrc?: string;
  status: 'healthy' | 'diseased';
  prediction: string;
  confidencePct: number;
  spotsCount: number;
  affectedPct: number;
  zone: string;
  summary: string;
}

const CLOSEUP_ITEMS: CloseupItem[] = [
  {
    id: 'closeup_1',
    label: 'Close-up 1',
    src: '/presentation/survey/input_closeup_1.png',
    status: 'healthy',
    prediction: 'Healthy Canopy',
    confidencePct: 94.8,
    spotsCount: 16,
    affectedPct: 1.17,
    zone: 'Zone B4',
    summary: 'Dense green foliage; minor soil/shadow edges suppressed by strict lesion-gated calibration.',
  },
  {
    id: 'closeup_2',
    label: 'Close-up 2',
    src: '/presentation/survey/input_closeup_2.png',
    status: 'healthy',
    prediction: 'Healthy Canopy',
    confidencePct: 94.8,
    spotsCount: 14,
    affectedPct: 0.69,
    zone: 'Zone E2',
    summary: 'Uniform green canopy with negligible necrotic pixels; no fungal lesion pattern detected.',
  },
  {
    id: 'closeup_3',
    label: 'Close-up 3 (Diseased)',
    src: '/presentation/survey/input_closeup_3.png',
    spotOverlaySrc: '/presentation/survey/stage2_closeup_3_annotated.png',
    status: 'diseased',
    prediction: 'Late Blight Detected',
    confidencePct: 94.98,
    spotsCount: 240,
    affectedPct: 3.08,
    zone: 'Zone C3',
    summary: '240 necrotic brown/dark lesions across 3.08% of plant area; ConvNeXt-Small + spot detector agree.',
  },
];

function Step3Stage2Closeups({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  const [showOverlay3, setShowOverlay3] = useState(true);

  return (
    <div className="ai-step-enter" style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 8 }}>
      {/* Stage 2 Model Accuracy Strip (Moved properly from Stage 1 to Stage 2) */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 8 }}>
        {[
          { k: 'Patch Screening Acc', v: '90.64%', sub: 'MobileNetV3-Large (n=908)', c: 'var(--ok)' },
          { k: 'Recall / Precision', v: '89.1% / 86.3%', sub: 'F1: 87.70% · ROC-AUC: 0.9652', c: 'var(--accent-cool)' },
          { k: 'Close-Up #3 Confidence', v: '94.98%', sub: 'ConvNeXt-Small + Spot Gate', c: 'var(--bad)' },
          { k: 'False-Positive Filter', v: '2/2 Cleared', sub: 'Close-ups 1 & 2 -> Healthy (94.8%)', c: 'var(--ok)' },
        ].map((m) => (
          <div key={m.k} className="ai-card-hover" style={{ padding: '6px 9px', borderRadius: 10, background: 'var(--surface-solid)', border: `1px solid ${m.c}` }}>
            <div style={{ fontSize: '0.6rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', display: 'flex', alignItems: 'center', gap: 4 }}>
              <Award size={10} color={m.c} /> {m.k}
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.02rem', fontWeight: 800, color: m.c }}>{m.v}</div>
            <div style={{ fontSize: '0.6rem', color: 'var(--subtle)' }}>{m.sub}</div>
          </div>
        ))}
      </div>

      {/* Toggle bar for Spot Detection Boxes on #3 */}
      <div
        style={{
          padding: '6px 11px',
          borderRadius: 10,
          background: 'var(--surface-solid)',
          border: '1px solid var(--border)',
          fontSize: '0.71rem',
          color: 'var(--text)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 10,
          flexWrap: 'wrap',
        }}
      >
        <span>
          <strong style={{ color: 'var(--accent-cool)' }}>Strict Spot-Gated Verification:</strong> Close-ups 1 &amp; 2
          are cleared as <strong>Healthy</strong>, while Close-up 3 detects <strong>240 necrotic lesions</strong> with{' '}
          <strong style={{ color: 'var(--bad)' }}>94.98% Late Blight</strong> confidence.
        </span>
        <button
          type="button"
          onClick={() => setShowOverlay3((v) => !v)}
          style={{
            padding: '3px 10px',
            borderRadius: 999,
            fontSize: '0.66rem',
            fontWeight: 700,
            cursor: 'pointer',
            background: showOverlay3 ? 'rgba(235,87,87,0.2)' : 'var(--bg-elevated)',
            color: showOverlay3 ? 'var(--bad)' : 'var(--text)',
            border: `1px solid ${showOverlay3 ? 'var(--bad)' : 'var(--border)'}`,
          }}
        >
          {showOverlay3 ? 'Spot Detection Boxes: ON (#3)' : 'Show Spot Detection Boxes (#3)'}
        </button>
      </div>

      {/* 3 Close-Up Cards */}
      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
        {CLOSEUP_ITEMS.map((item) => {
          const isBad = item.status === 'diseased';
          const accent = isBad ? 'var(--bad)' : 'var(--ok)';
          const activeSrc = isBad && showOverlay3 && item.spotOverlaySrc ? item.spotOverlaySrc : item.src;
          return (
            <div
              key={item.id}
              className="ai-card-hover"
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: 6,
                minHeight: 0,
                padding: 9,
                borderRadius: 12,
                background: 'var(--surface-solid)',
                border: `${isBad ? '2px' : '1px'} solid ${accent}`,
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 4 }}>
                <span style={{ fontSize: '0.74rem', fontWeight: 800, color: 'var(--text)' }}>{item.label}</span>
                <span
                  style={{
                    fontSize: '0.62rem',
                    fontWeight: 800,
                    padding: '2px 8px',
                    borderRadius: 999,
                    background: isBad ? 'rgba(235,87,87,0.18)' : 'rgba(84,214,134,0.16)',
                    color: accent,
                    border: `1px solid ${accent}`,
                  }}
                >
                  {isBad ? 'DISEASED' : 'HEALTHY'}
                </span>
              </div>

              <div
                onClick={() => onExpand(activeSrc, `${item.label} — ${item.prediction}`)}
                style={{ flex: 1, minHeight: 0, position: 'relative', borderRadius: 9, overflow: 'hidden', background: '#07110b', cursor: 'zoom-in' }}
              >
                <img src={activeSrc} alt={`${item.label} showing ${item.prediction}`} style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }} />
                <span style={{ position: 'absolute', right: 6, top: 6, padding: 4, borderRadius: 6, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
                  <Maximize2 size={11} />
                </span>
              </div>

              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.71rem', fontWeight: 800, color: accent }}>
                  <span>{item.prediction}</span>
                  <span className="tabular-nums">{item.confidencePct.toFixed(1)}%</span>
                </div>
                <div style={{ height: 6, borderRadius: 999, background: 'var(--bg-elevated)', overflow: 'hidden', marginTop: 3 }}>
                  <div className="ai-bar-fill" style={{ width: `${item.confidencePct}%`, height: '100%', background: accent, borderRadius: 999 }} />
                </div>
              </div>

              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 6, fontSize: '0.64rem' }}>
                <div style={{ padding: '3px 6px', borderRadius: 7, background: 'var(--bg-elevated)' }}>
                  <span style={{ color: 'var(--muted)' }}>Spots: </span>
                  <strong className="tabular-nums" style={{ color: accent }}>{item.spotsCount}</strong>
                </div>
                <div style={{ padding: '3px 6px', borderRadius: 7, background: 'var(--bg-elevated)' }}>
                  <span style={{ color: 'var(--muted)' }}>Affected: </span>
                  <strong className="tabular-nums" style={{ color: accent }}>{item.affectedPct}%</strong>
                </div>
              </div>

              <div style={{ fontSize: '0.64rem', color: 'var(--muted)', lineHeight: 1.3 }}>
                <strong style={{ color: 'var(--text)' }}>{item.zone}:</strong> {item.summary}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Step 4: Full-Field Single-AOI Spot Highlight (Referring to Close-up 3)
// ---------------------------------------------------------------------------
function Step4SpotPinpoint({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  return (
    <div className="ai-step-enter" style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.45fr) minmax(0, 0.85fr)', gap: 12 }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 6, minHeight: 0 }}>
        <div
          onClick={() => onExpand('/presentation/survey/stage1_spot_highlight.png', 'Full Field — Single AOI Spot Highlight (Zone C3 -> Close-up 3)')}
          style={{
            flex: 1,
            minHeight: 0,
            position: 'relative',
            borderRadius: 12,
            overflow: 'hidden',
            background: '#07110b',
            border: '2px solid var(--bad)',
            cursor: 'zoom-in',
          }}
        >
          <img
            src="/presentation/survey/stage1_spot_highlight.png"
            alt="Full aerial field image with single highlighted AOI circle on Zone C3 for Close-up 3"
            style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
          />
          <span style={{ position: 'absolute', right: 8, top: 8, padding: 5, borderRadius: 7, background: 'rgba(7,17,11,0.75)', color: '#fff' }}>
            <Maximize2 size={12} />
          </span>
          <span style={{ position: 'absolute', left: 10, bottom: 10, padding: '4px 10px', borderRadius: 999, background: 'rgba(7,17,11,0.88)', border: '1px solid var(--bad)', color: '#ff8a8a', fontSize: '0.7rem', fontWeight: 800 }}>
            Target AOI Circle: Zone C3 · Linked to Close-up 3
          </span>
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'space-between', minHeight: 0 }}>
        <div className="ai-card-hover" style={{ padding: '10px 12px', borderRadius: 12, background: 'rgba(235,87,87,0.12)', border: '1.5px solid var(--bad)' }}>
          <div style={{ fontSize: '0.82rem', fontWeight: 800, color: 'var(--bad)', display: 'flex', alignItems: 'center', gap: 6 }}>
            <ShieldAlert size={15} /> Single Confirmed Hotspot Isolated
          </div>
          <div style={{ fontSize: '0.71rem', color: 'var(--text)', marginTop: 4, lineHeight: 1.4 }}>
            Out of 7 circular AOIs, Stage 2 close-up verification cleared healthy zones and pinpointed{' '}
            <strong>1 active Late Blight pocket</strong> in <strong>Zone C3</strong> (Close-up 3).
          </div>
        </div>

        <div
          onClick={() => onExpand('/presentation/survey/stage2_closeup_3_annotated.png', 'Close-up 3 — Annotated Late Blight Lesions (Zone C3)')}
          style={{
            flex: 1,
            minHeight: 0,
            position: 'relative',
            borderRadius: 11,
            overflow: 'hidden',
            background: '#07110b',
            border: '1px solid var(--border-strong)',
            cursor: 'zoom-in',
          }}
        >
          <img
            src="/presentation/survey/stage2_closeup_3_annotated.png"
            alt="Close-up 3 leaf with annotated Late Blight lesion boxes in Zone C3"
            style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
          />
          <span style={{ position: 'absolute', left: 8, bottom: 8, padding: '3px 8px', borderRadius: 999, background: 'rgba(7,17,11,0.85)', color: '#ff8a8a', fontSize: '0.66rem', fontWeight: 700 }}>
            Close-up 3 · 240 Spots · 94.98% Late Blight
          </span>
        </div>

        <div className="ai-card-hover" style={{ padding: '9px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: '1px solid var(--border)', fontSize: '0.69rem', color: 'var(--muted)', lineHeight: 1.4 }}>
          <strong style={{ color: 'var(--ok)' }}>Precision Benefit:</strong> Instead of blanket-spraying all 647 m²,
          only <strong>Zone C3 (~18 m²)</strong> requires targeted spot intervention.
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Step 5: Growth Delta, Soil Nutrient Deficiency & Suggested Pesticide
// ---------------------------------------------------------------------------
const GROWTH_ZONES = [
  { zone: 'Zone A2', prev: 39.2, curr: 51.6, delta: '+12.4%', tone: 'ok' as const },
  { zone: 'Zone D4', prev: 38.0, curr: 47.8, delta: '+9.8%', tone: 'ok' as const },
  { zone: 'Zone A3 (Recovering)', prev: 31.4, curr: 37.6, delta: '+6.2%', tone: 'ok' as const },
  { zone: 'Zone C3 (Hotspot)', prev: 34.1, curr: 29.3, delta: '-4.8%', tone: 'bad' as const },
];

const SOIL_DEFICIENCIES = [
  { nutrient: 'Nitrogen (N)', val: '142 kg/ha', status: 'Low' },
  { nutrient: 'Phosphorus (P)', val: '9 kg/ha', status: 'Low' },
  { nutrient: 'Potassium (K)', val: '118 kg/ha', status: 'Low' },
  { nutrient: 'Zinc (Zn)', val: '0.42 ppm', status: 'Low' },
  { nutrient: 'Sulphur (S)', val: '8.4 ppm', status: 'Low' },
  { nutrient: 'Soil pH', val: '5.4', status: 'Acidic' },
];

function Step5GrowthAndSoil({ onExpand }: { onExpand: (src: string, title: string) => void }) {
  return (
    <div className="ai-step-enter" style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 0.95fr) minmax(0, 1.25fr)', gap: 12 }}>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 7, minHeight: 0 }}>
        <div
          onClick={() => onExpand('/presentation/survey/stage1_zone_heatmap.png', 'Full-Field Canopy Growth & Zone Delta')}
          style={{
            flex: 1,
            minHeight: 0,
            position: 'relative',
            borderRadius: 11,
            overflow: 'hidden',
            background: '#07110b',
            border: '1px solid var(--border-strong)',
            cursor: 'zoom-in',
          }}
        >
          <img
            src="/presentation/survey/stage1_zone_heatmap.png"
            alt="Full field zone heatmap showing growth progression and lagging zones"
            style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
          />
          <span style={{ position: 'absolute', left: 8, bottom: 8, padding: '3px 9px', borderRadius: 999, background: 'rgba(7,17,11,0.88)', color: 'var(--ok)', border: '1px solid var(--ok)', fontSize: '0.67rem', fontWeight: 800 }}>
            Field Canopy: 36.8% → 42.5% (+5.7%)
          </span>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 6 }}>
          {GROWTH_ZONES.map((gz) => (
            <div
              key={gz.zone}
              className="ai-card-hover"
              style={{ padding: '6px 8px', borderRadius: 9, background: 'var(--surface-solid)', border: `1px solid ${gz.tone === 'ok' ? 'var(--ok)' : 'var(--bad)'}` }}
            >
              <div style={{ fontSize: '0.65rem', fontWeight: 700, color: 'var(--muted)' }}>{gz.zone}</div>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', marginTop: 2 }}>
                <span className="tabular-nums" style={{ fontSize: '0.72rem', color: 'var(--text)', fontWeight: 700 }}>
                  {gz.prev}% → {gz.curr}%
                </span>
                <span className="tabular-nums" style={{ fontSize: '0.78rem', fontWeight: 800, color: gz.tone === 'ok' ? 'var(--ok)' : 'var(--bad)' }}>
                  {gz.delta}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, justifyContent: 'space-between', minHeight: 0 }}>
        <div className="ai-card-hover" style={{ padding: '9px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: '1px solid var(--warn)' }}>
          <div style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--warn)', display: 'flex', alignItems: 'center', gap: 5, marginBottom: 6 }}>
            <FlaskConical size={14} /> Soil Health Card — Nutrient Deficiency Detected
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 6 }}>
            {SOIL_DEFICIENCIES.map((s) => (
              <div key={s.nutrient} style={{ padding: '5px 7px', borderRadius: 8, background: 'var(--bg-elevated)', border: '1px solid rgba(240,179,66,0.35)' }}>
                <div style={{ fontSize: '0.62rem', color: 'var(--muted)' }}>{s.nutrient}</div>
                <div className="tabular-nums" style={{ fontSize: '0.76rem', fontWeight: 800, color: 'var(--warn)' }}>
                  {s.val} · {s.status}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="ai-card-hover" style={{ padding: '9px 11px', borderRadius: 11, background: 'var(--surface-solid)', border: '1px solid var(--accent-cool)' }}>
          <div style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--accent-cool)', display: 'flex', alignItems: 'center', gap: 5 }}>
            <TrendingUp size={14} /> AI Root-Cause Explanation
          </div>
          <div style={{ fontSize: '0.7rem', color: 'var(--text)', marginTop: 4, lineHeight: 1.4 }}>
            Low Nitrogen (142 kg/ha), Phosphorus (9 kg/ha), Potassium (118 kg/ha), and Zinc (0.42 ppm) slowed canopy
            expansion in <strong>Zone C3 (-4.8% growth)</strong>. Weakened cell walls and nutrient stress lowered natural
            immunity, allowing <strong>Late Blight</strong> (seen in Close-up 3) to establish.
          </div>
        </div>

        <div className="ai-card-hover" style={{ padding: '9px 11px', borderRadius: 11, background: 'rgba(84,214,134,0.10)', border: '1.5px solid var(--ok)' }}>
          <div style={{ fontSize: '0.75rem', fontWeight: 800, color: 'var(--ok)', display: 'flex', alignItems: 'center', gap: 5 }}>
            <Sprout size={14} /> Suggested Fungicide &amp; Nutrient Recovery Plan
          </div>
          <ul style={{ margin: '4px 0 0 16px', padding: 0, fontSize: '0.69rem', color: 'var(--text)', lineHeight: 1.4 }}>
            <li><strong>Targeted Spot Spray (Zone C3 only):</strong> Mancozeb 75% WP or Metalaxyl-M + Mancozeb (or Copper Oxychloride) after operator verification.</li>
            <li><strong>Nutrient Correction:</strong> Foliar NPK 19:19:19 + Zinc Sulphate + Sulphur to restore stalled growth in lagging zones.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Step 6: Tomorrow Weather, Agricultural Disasters (NADAMS/Reservoir/Bhuvan) & Field Memory
// ---------------------------------------------------------------------------
const AGRI_DISASTER_MONITORS = [
  { name: 'Drought (NADAMS)', status: 'Normal', note: 'Rainfall deficit & soil moisture within range', c: 'var(--ok)' },
  { name: 'Dam Storage (data.gov.in)', status: '62% Cap.', note: 'Potential irrigation supply only; not guaranteed delivery', c: 'var(--accent-cool)' },
  { name: 'Flood (ISRO Bhuvan)', status: 'Clear', note: 'No farmland inundation (inundation ≠ confirmed crop loss)', c: 'var(--ok)' },
  { name: 'Waterlogging', status: 'Watch', note: '14.5 mm rain tomorrow -> skip irrigation today', c: 'var(--warn)' },
  { name: 'Heat Stress', status: 'Normal', note: '19°C forecast; safe for tuber initiation stage', c: 'var(--ok)' },
];

function Step6WaterAndMemory() {
  return (
    <div className="ai-step-enter" style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1.05fr)', gap: 12 }}>
      {/* Left: Tomorrow Weather + Agricultural Disaster Monitors */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: 11, borderRadius: 12, background: 'var(--surface-solid)', border: '1.5px solid var(--accent-cool)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.8rem', fontWeight: 800, color: 'var(--accent-cool)', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <CloudRain size={15} /> Tomorrow&apos;s Weather &amp; Irrigation
          </span>
          <span style={{ fontSize: '0.64rem', fontWeight: 800, padding: '2px 8px', borderRadius: 999, background: 'rgba(240,179,66,0.18)', color: 'var(--warn)' }}>
            Skip Watering Today
          </span>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 6 }}>
          {[
            { k: 'Rain Chance', v: '82%' },
            { k: 'Expected Rain', v: '14.5 mm' },
            { k: 'Humidity / Temp', v: '88% · 19°C' },
          ].map((w) => (
            <div key={w.k} style={{ padding: '6px 8px', borderRadius: 8, background: 'var(--bg-elevated)' }}>
              <div style={{ fontSize: '0.6rem', color: 'var(--muted)' }}>{w.k}</div>
              <div className="tabular-nums" style={{ fontSize: '0.88rem', fontWeight: 800, color: 'var(--accent-cool)' }}>{w.v}</div>
            </div>
          ))}
        </div>

        <div style={{ padding: '8px 10px', borderRadius: 10, background: 'rgba(240,179,66,0.13)', border: '1px solid var(--warn)', fontSize: '0.69rem', color: 'var(--text)', lineHeight: 1.4 }}>
          <strong style={{ color: 'var(--warn)', display: 'inline-flex', alignItems: 'center', gap: 4 }}>
            <Droplets size={13} /> Do Not Water Today:
          </strong>{' '}
          Rain arrives tomorrow (14.5 mm). Skipping irrigation prevents root-zone waterlogging and avoids overnight leaf wetness that accelerates Late Blight.
        </div>

        {/* 5 Agricultural Disaster Sources */}
        <div style={{ fontSize: '0.7rem', fontWeight: 800, color: 'var(--text)', display: 'flex', alignItems: 'center', gap: 5, marginTop: 2 }}>
          <ShieldCheck size={13} color="var(--ok)" /> Farmer-Focused Agricultural Disaster Monitors
        </div>
        <div style={{ display: 'grid', gap: 4 }}>
          {AGRI_DISASTER_MONITORS.map((d) => (
            <div key={d.name} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, padding: '4px 8px', borderRadius: 7, background: 'var(--bg-elevated)', borderLeft: `3px solid ${d.c}`, fontSize: '0.64rem' }}>
              <div>
                <strong style={{ color: 'var(--text)' }}>{d.name}:</strong>{' '}
                <span style={{ color: 'var(--muted)' }}>{d.note}</span>
              </div>
              <span style={{ fontWeight: 800, color: d.c, whiteSpace: 'nowrap' }}>{d.status}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Right: Field Memory & Multi-Cycle Comparison */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: 9, padding: 11, borderRadius: 12, background: 'var(--surface-solid)', border: '1.5px solid var(--ok)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontSize: '0.8rem', fontWeight: 800, color: 'var(--ok)', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <History size={15} /> Field Memory (Multi-Crop Intelligence)
          </span>
          <span style={{ fontSize: '0.64rem', fontWeight: 800, padding: '2px 8px', borderRadius: 999, background: 'rgba(84,214,134,0.16)', color: 'var(--ok)' }}>
            180-Day Memory
          </span>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 8 }}>
          <div className="ai-card-hover" style={{ padding: '9px 10px', borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--ok)' }}>
            <div style={{ fontSize: '0.63rem', color: 'var(--muted)', textTransform: 'uppercase', fontWeight: 700 }}>Vs Previous Crop Cycle</div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 800, color: 'var(--ok)', margin: '2px 0' }}>+11.4% Vigor</div>
            <div style={{ fontSize: '0.64rem', color: 'var(--subtle)' }}>Stronger canopy density at Day 52</div>
          </div>
          <div className="ai-card-hover" style={{ padding: '9px 10px', borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--accent-cool)' }}>
            <div style={{ fontSize: '0.63rem', color: 'var(--muted)', textTransform: 'uppercase', fontWeight: 700 }}>Recovering Zones</div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 800, color: 'var(--accent-cool)', margin: '2px 0' }}>A3 &amp; D2</div>
            <div style={{ fontSize: '0.64rem', color: 'var(--subtle)' }}>+6.2% &amp; +5.4% gain after drainage fix</div>
          </div>
        </div>

        <div style={{ padding: '10px 11px', borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--border)', fontSize: '0.7rem', color: 'var(--text)', lineHeight: 1.45 }}>
          <strong style={{ color: 'var(--ok)' }}>What Field Memory Learned:</strong>
          <ul style={{ margin: '4px 0 0 16px', padding: 0 }}>
            <li>Zones <strong>A3 and D2</strong> lagged in earlier scans, but are now growing steadily following organic carbon &amp; ridge-drainage improvements.</li>
            <li>Overall crop health is tracking well ahead of your previous potato cycle, isolating risk strictly to <strong>Zone C3</strong>.</li>
            <li>Regional context uses <strong>PIB crop-damage/relief baselines</strong> and <strong>ISRO Drought Manual</strong> dry-spell thresholds.</li>
          </ul>
        </div>

        <div style={{ marginTop: 'auto', padding: '8px 12px', borderRadius: 10, background: 'rgba(84,214,134,0.14)', border: '1px solid var(--ok)', textAlign: 'center', fontSize: '0.8rem', fontWeight: 800, color: 'var(--ok)' }}>
          “See the whole field. Pinpoint the one spot. Explain why. Act only where needed.”
        </div>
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
  const [walkthroughActive, setWalkthroughActive] = useState<boolean>(false);
  const [expanded, setExpanded] = useState<{ src: string; title: string } | null>(null);

  useEffect(() => {
    setStageIdx(Math.max(0, Math.min(STAGES.length - 1, step)));
  }, [step]);

  useEffect(() => {
    if (!walkthroughActive) return;
    const timer = window.setInterval(() => {
      setStageIdx((prev) => {
        if (prev >= STAGES.length - 1) {
          setWalkthroughActive(false);
          return prev;
        }
        return prev + 1;
      });
    }, 4500);
    return () => window.clearInterval(timer);
  }, [walkthroughActive]);

  const current = STAGES[stageIdx] || STAGES[0];
  const progressPct = ((stageIdx + 1) / STAGES.length) * 100;

  const startWalkthrough = () => {
    setTechView(false);
    if (stageIdx >= STAGES.length - 1) {
      setStageIdx(0);
    }
    setWalkthroughActive((prev) => !prev);
  };

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
      <style>{SLIDE_CSS}</style>

      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span className="pres-pill">
              {t('Slide 6.5 — AgriVyaan AI Intelligence Engine (POV → Aerial → Verify → Act)', 'स्लाइड 6.5 — एग्रीव्यान AI इंजन')}
            </span>
            <button
              type="button"
              onClick={startWalkthrough}
              className={!walkthroughActive ? 'ai-walkthrough-glow' : undefined}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '4px 12px',
                borderRadius: 999,
                fontSize: '0.72rem',
                fontWeight: 800,
                cursor: 'pointer',
                background: walkthroughActive ? 'rgba(240,179,66,0.22)' : 'var(--ok)',
                color: walkthroughActive ? 'var(--warn)' : '#07110b',
                border: `1.5px solid ${walkthroughActive ? 'var(--warn)' : 'var(--ok)'}`,
              }}
            >
              {walkthroughActive ? <Pause size={12} /> : <Play size={12} />}
              {walkthroughActive ? 'Pause Live Walkthrough' : 'Run Live AI Walkthrough'}
            </button>
            {walkthroughActive && (
              <button
                type="button"
                onClick={() => {
                  setWalkthroughActive(false);
                  setStageIdx(0);
                }}
                title="Reset walkthrough to Step 1"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '4px 8px',
                  borderRadius: 999,
                  fontSize: '0.68rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  background: 'var(--surface-solid)',
                  color: 'var(--muted)',
                  border: '1px solid var(--border)',
                }}
              >
                <RotateCcw size={11} /> Reset
              </button>
            )}
          </div>

          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {STAGES.map((st, idx) => (
              <button
                key={st.id}
                type="button"
                onClick={() => {
                  setWalkthroughActive(false);
                  setTechView(false);
                  setStageIdx(idx);
                }}
                style={{
                  fontSize: '0.65rem',
                  fontWeight: 700,
                  padding: '3px 8px',
                  borderRadius: 999,
                  cursor: 'pointer',
                  transition: 'all 180ms ease',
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

        {/* Smooth Step Progress Bar */}
        <div style={{ height: 3, borderRadius: 999, background: 'var(--bg-elevated)', overflow: 'hidden', marginTop: 6 }}>
          <div style={{ width: `${progressPct}%`, height: '100%', background: 'linear-gradient(90deg, var(--ok), var(--accent-cool))', transition: 'width 320ms ease' }} />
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
          <div className="ai-step-enter" style={{ flex: 1, display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 12 }}>
            {[
              { t: 'Stage 1 Aerial Engine', d: 'OpenCV ExG + VARI + HSV + Otsu + 6×6 zone anomaly scoring + Circular AOI isolation (7 areas, 28.0 m², 61.34% flight reduction).', c: 'var(--warn)' },
              { t: 'Stage 2 Lesion-Gated Classifier', d: 'MobileNetV3-Large (90.64% acc, 0.9652 ROC-AUC) + ConvNeXt-Small calibrated with necrotic spot density (94.98% Late Blight on Close-up 3; 94.8% Healthy on 1 & 2).', c: 'var(--accent-cool)' },
              { t: 'Soil, Growth & Disaster Fusion', d: 'Links Soil Health Card deficiencies (NPK, Zn, S, pH), per-zone growth deltas, NADAMS drought, data.gov.in reservoir storage, and ISRO Bhuvan flood inundation.', c: 'var(--ok)' },
              { t: 'Field Memory & Spot Pinpoint', d: '180-day local memory tracks recovering zones (A3, D2) and maps confirmed close-up #3 Late Blight back to a single target circle in Zone C3.', c: 'var(--bad)' },
            ].map((box) => (
              <div key={box.t} className="ai-card-hover" style={{ padding: 16, borderRadius: 12, background: 'var(--surface-solid)', border: `1.5px solid ${box.c}` }}>
                <div style={{ fontSize: '0.92rem', fontWeight: 800, color: box.c }}>{box.t}</div>
                <div style={{ fontSize: '0.78rem', color: 'var(--muted)', marginTop: 6, lineHeight: 1.45 }}>{box.d}</div>
              </div>
            ))}
          </div>
        ) : (
          <>
            {stageIdx === 0 && <Step1PovVsAerial onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 1 && <Step2Stage1AndAoi onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 2 && <Step3Stage2Closeups onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 3 && <Step4SpotPinpoint onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 4 && <Step5GrowthAndSoil onExpand={(src, title) => setExpanded({ src, title })} />}
            {stageIdx === 5 && <Step6WaterAndMemory />}
          </>
        )}
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
        <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
          <button
            type="button"
            onClick={() => {
              setWalkthroughActive(false);
              setStageIdx((p) => Math.max(0, p - 1));
            }}
            disabled={stageIdx === 0}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              padding: '4px 10px',
              borderRadius: 999,
              background: 'var(--surface-solid)',
              border: '1px solid var(--border)',
              color: 'var(--text)',
              cursor: 'pointer',
              fontSize: '0.72rem',
              fontWeight: 700,
              opacity: stageIdx === 0 ? 0.4 : 1,
            }}
          >
            <ChevronLeft size={13} /> Prev
          </button>
          <button
            type="button"
            onClick={() => {
              setWalkthroughActive(false);
              setStageIdx((p) => Math.min(STAGES.length - 1, p + 1));
            }}
            disabled={stageIdx === STAGES.length - 1}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              padding: '4px 10px',
              borderRadius: 999,
              background: 'var(--surface-solid)',
              border: '1px solid var(--border)',
              color: 'var(--text)',
              cursor: 'pointer',
              fontSize: '0.72rem',
              fontWeight: 700,
              opacity: stageIdx === STAGES.length - 1 ? 0.4 : 1,
            }}
          >
            Next <ChevronRight size={13} />
          </button>
          <span className="tabular-nums" style={{ fontSize: '0.68rem', color: 'var(--muted)', marginLeft: 4 }}>
            Step {stageIdx + 1} / {STAGES.length}
          </span>
        </div>

        <button
          type="button"
          onClick={() => {
            setWalkthroughActive(false);
            setTechView((v) => !v);
          }}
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
          {techView ? 'Back to AI Steps' : 'View Technical Architecture'}
        </button>
      </div>

      {expanded && (
        <div
          onClick={() => setExpanded(null)}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 999,
            background: 'rgba(0,0,0,0.86)',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 24,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', width: '100%', maxWidth: 980, marginBottom: 10, color: '#fff' }}>
            <span style={{ fontWeight: 800, fontSize: '0.95rem' }}>{expanded.title}</span>
            <button type="button" onClick={() => setExpanded(null)} style={{ background: 'transparent', border: 'none', color: '#fff', cursor: 'pointer' }}>
              <X size={22} />
            </button>
          </div>
          <img src={expanded.src} alt={expanded.title} style={{ maxWidth: '92vw', maxHeight: '82vh', objectFit: 'contain', borderRadius: 12, background: '#07110b' }} />
        </div>
      )}

      <div
        style={{
          padding: '8px 12px',
          borderRadius: 10,
          background: 'rgba(16, 185, 129, 0.08)',
          border: '1px solid rgba(16, 185, 129, 0.35)',
          fontSize: '0.73rem',
          color: 'var(--text)',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 10,
          flexWrap: 'wrap',
        }}
      >
        <span>
          <b>Potato Disease Knowledge Base:</b> Early Blight (<i>Alternaria solani</i>) &amp; Late Blight (<i>Phytophthora infestans</i>) — TNAU-grounded symptoms, favourable conditions &amp; non-chemical care.
        </span>
        <span style={{ color: 'var(--warn)', fontWeight: 700 }}>
          AI Prediction → KB Lookup → Field Inquiry · Chemical guidance gated on CIBRC/CPRI verification
        </span>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 6.5: UAV 2022 test split (n=908), lesion-gated Stage 2 verification, Potato Disease Knowledge Base (TNAU), and NADAMS / Reservoir / Bhuvan integration."
      />
    </div>
  );
}
