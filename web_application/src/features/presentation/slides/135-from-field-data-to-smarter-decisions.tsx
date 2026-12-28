import { ArrowRight, CheckCircle2, Crosshair, Layers, Navigation, ScanSearch } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'From Field Data to Smarter Decisions',
  steps: 1,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'What to say: "AgriVyaan does not depend on a single image to understand crop health. It first scans the field and identifies suspicious areas. Those areas are examined more closely, while soil conditions, weather and previous field observations provide additional context. Our fusion engine prioritises which areas need attention. The operator reviews the evidence before action is taken. This way, instead of treating the entire field equally, we help focus attention where it may be needed most." Transition: "Now, let\'s see how AgriVyaan turns these insights into a practical field-level service for farmers."',
};

const WORKFLOW = [
  {
    num: '01',
    title: 'DETECT',
    desc: 'Identify suspicious crop patterns from aerial imagery.',
    img: '/presentation/survey/stage1_after-640.webp',
    Icon: ScanSearch,
    color: '#65D995',
  },
  {
    num: '02',
    title: 'VERIFY',
    desc: 'Examine close-up images and collect operator observations.',
    img: '/presentation/survey/closeup_3-640.webp',
    Icon: CheckCircle2,
    color: '#4db8c9',
  },
  {
    num: '03',
    title: 'UNDERSTAND',
    desc: 'Combine crop imagery, soil, weather and field history.',
    img: '/presentation/survey/stage1_exg_heat-640.webp',
    Icon: Layers,
    color: '#f0b342',
  },
  {
    num: '04',
    title: 'PRIORITISE',
    desc: 'Rank areas that need attention and human inspection.',
    img: '/presentation/assets/stage1_zone_heatmap.webp',
    Icon: Crosshair,
    color: '#f06d5b',
  },
  {
    num: '05',
    title: 'ACT',
    desc: 'Support informed decisions with evidence and local guidance.',
    img: '/presentation/survey/full_crop-1280.webp',
    Icon: Navigation,
    color: '#65D995',
  },
] as const;

export default function FromFieldDataToSmarterDecisionsSlide({ active, reducedMotion }: SlideProps) {
  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 10 }}>
      <div style={{ flexShrink: 0 }}>
        <span className="pres-pill">AI WORKFLOW · FROM DETECTION TO DECISION</span>
        <AnimatedHeadline
          text="From Field Data to Smarter Decisions"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
        />
      </div>

      {/* 5-stage visual workflow */}
      <div
        style={{
          flex: '1 1 0',
          minHeight: 0,
          overflow: 'hidden',
          display: 'grid',
          gridTemplateColumns: 'repeat(5, minmax(0, 1fr))',
          gridTemplateRows: 'minmax(0, 1fr)',
          gap: 10,
          alignItems: 'stretch',
        }}
      >
        {WORKFLOW.map((step, idx) => {
          const Icon = step.Icon;
          return (
            <div
              key={step.num}
              className="pres-glass"
              style={{
                padding: 10,
                height: '100%',
                boxSizing: 'border-box',
                display: 'flex',
                flexDirection: 'column',
                gap: 6,
                minHeight: 0,
                overflow: 'hidden',
                position: 'relative',
                borderColor: `${step.color}55`,
                opacity: active ? 1 : 0,
                transform: active || reducedMotion ? 'translateY(0)' : 'translateY(10px)',
                transition: reducedMotion ? 'none' : `all 320ms ease ${idx * 70}ms`,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexShrink: 0 }}>
                <span style={{ fontSize: '0.72rem', fontWeight: 800, color: step.color, letterSpacing: '0.06em' }}>
                  {step.num}. {step.title}
                </span>
                <Icon size={15} color={step.color} />
              </div>

              <div style={{ flex: '1 1 0', minHeight: 0, borderRadius: 8, overflow: 'hidden', background: '#07110b', position: 'relative' }}>
                <img
                  src={step.img}
                  alt={`${step.num} ${step.title}`}
                  style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover' }}
                />
              </div>

              <p style={{ margin: 0, fontSize: '0.72rem', color: 'var(--muted)', lineHeight: 1.35, flexShrink: 0 }}>
                {step.desc}
              </p>

              {idx < WORKFLOW.length - 1 && (
                <ArrowRight
                  size={14}
                  color="var(--muted)"
                  style={{ position: 'absolute', right: -12, top: '50%', transform: 'translateY(-50%)', zIndex: 2 }}
                />
              )}
            </div>
          );
        })}
      </div>

      {/* Exact closing statement + Compare Farming Approaches CTA */}
      <div
        className="pres-glass"
        style={{
          flexShrink: 0,
          padding: '10px 16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 16,
          flexWrap: 'wrap',
          borderColor: 'var(--ok)',
          background: 'color-mix(in srgb, var(--ok) 10%, var(--surface))',
        }}
      >
        <div style={{ fontSize: '0.88rem', lineHeight: 1.45 }}>
          <strong style={{ color: 'var(--text)' }}>We don&rsquo;t just detect problems.</strong>{' '}
          <span style={{ color: 'var(--muted)' }}>
            We help farmers know where to look, what to verify, and where to act.
          </span>
        </div>
        <button
          type="button"
          className="pres-no-print"
          onClick={() => window.dispatchEvent(new CustomEvent('agrivyaan:open-compare'))}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 6,
            padding: '7px 14px',
            borderRadius: 999,
            border: '1px solid var(--warn)',
            background: 'var(--warn)',
            color: '#07110b',
            fontWeight: 800,
            fontSize: '0.78rem',
            cursor: 'pointer',
          }}
        >
          Compare Farming Approaches
        </button>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Offline-first five-stage workflow: aerial screening, close-up & operator verification, multi-signal fusion, triage ranking, and guided action."
      />
    </div>
  );
}
