import { useEffect, useState } from 'react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { BeforeAfter } from '../components/BeforeAfter';
import { BarRace } from '../components/Charts/D3Charts';
import { SourceFooter } from '../components/SourceFooter';
import manifestRaw from '../content/assets.manifest.json';
import type { SlideMeta, SlideProps } from '../types';

interface SurveyManifest {
  run_id?: string;
  stage1?: {
    green_pct?: number;
    poor_area_count?: number;
    poor_area_total_m2?: number;
    position_error_m?: number;
    classes?: {
      green_pct?: number;
      yellow_dry_pct?: number;
      brown_pct?: number;
      soil_pct?: number;
    };
  };
  stage2?: {
    closeup_count?: number;
    total_spots?: number;
    note?: string;
  };
}

const STEPS = [
  '1. Place photo on crop map',
  '2. Green vs soil maths (ExG)',
  '3. Weak areas ranked',
  '4. Leaf close-ups',
  '5. Weather & soil context',
  '6. Priority fusion -> person verifies',
];

export const meta: SlideMeta = {
  title: 'AI & Engine Process',
  steps: 6,
  adSeconds: 14,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'All numbers come directly from public/presentation/data/survey_manifest.json exported by the engine. No trained disease classifier is running yet; rules find where to look and an operator verifies.',
};

export default function Slide120AiProcess({ active, step, reducedMotion, t }: SlideProps) {
  const [manifest, setManifest] = useState<SurveyManifest | null>(null);

  useEffect(() => {
    fetch('/presentation/data/survey_manifest.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setManifest(d))
      .catch(() => {});
  }, []);

  const currentStep = Math.min(step, STEPS.length - 1);
  const s1 = manifest?.stage1;
  const classes = s1?.classes;

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Transparent Engine', 'स्पष्ट और जाँच-योग्य प्रक्रिया')}</span>
        <AnimatedHeadline
          text={t('Rules find where to look. A person verifies.', 'नियम दिखाएँ कहाँ देखना है। इंसान पुष्टि करे।')}
          highlightWord="person"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      {/* 6-step bar */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(145px, 1fr))', gap: 6, marginTop: 10 }}>
        {STEPS.map((label, idx) => (
          <div
            key={label}
            className="pres-glass"
            style={{
              padding: '7px 10px',
              fontSize: '0.74rem',
              fontWeight: idx === currentStep ? 700 : 500,
              borderColor: idx === currentStep ? 'var(--accent)' : 'var(--border)',
              color: idx === currentStep ? 'var(--accent)' : 'var(--muted)',
            }}
          >
            {label}
          </div>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.15fr) minmax(0, 1fr)', gap: 14, margin: '10px 0', alignItems: 'stretch' }}>
        <div className="pres-glass" style={{ padding: 12 }}>
          <BeforeAfter
            beforeSrc={manifestRaw.assets.stage1_before.src}
            afterSrc={currentStep >= 2 ? manifestRaw.assets.stage1_after.src : manifestRaw.assets.stage1_exg_heat.src}
            beforeLabel="Captured"
            afterLabel={currentStep >= 2 ? 'Ranked zones' : 'ExG green math'}
            beforeAlt={manifestRaw.assets.stage1_before.alt}
            afterAlt={manifestRaw.assets.stage1_after.alt}
          />
        </div>

        <div className="pres-glass" style={{ padding: 14, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 10 }}>
          {classes ? (
            <BarRace
              title={`Stage 1 cover split (${manifest?.run_id || 'latest run'})`}
              xLabel="Share of crop pixels (%)"
              evidence="sourced"
              active={active}
              reducedMotion={reducedMotion}
              maxVal={60}
              altText="Bar chart of measured canopy classes from the latest engine run."
              items={[
                { label: 'Green canopy', value: classes.green_pct ?? 0, unit: '%', color: 'var(--chart-1)' },
                { label: 'Yellow / dry', value: classes.yellow_dry_pct ?? 0, unit: '%', color: 'var(--chart-2)' },
                { label: 'Brown', value: classes.brown_pct ?? 0, unit: '%', color: 'var(--chart-4)' },
                { label: 'Bare soil', value: classes.soil_pct ?? 0, unit: '%', color: 'var(--chart-6)' },
              ]}
            />
          ) : (
            <div style={{ color: 'var(--muted)', fontSize: '0.85rem' }}>Loading engine numbers…</div>
          )}

          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', fontSize: '0.78rem' }} className="tabular-nums">
            <span className="pres-pill">Weak areas: {s1?.poor_area_count ?? '—'} ({s1?.poor_area_total_m2 ?? '—'} m²)</span>
            <span className="pres-pill warm">Close-ups: {manifest?.stage2?.closeup_count ?? '—'} · Spots: {manifest?.stage2?.total_spots ?? '—'}</span>
          </div>

          <div
            style={{
              padding: '9px 11px',
              borderRadius: 10,
              background: 'color-mix(in srgb, var(--warn) 12%, transparent)',
              border: '1px solid color-mix(in srgb, var(--warn) 35%, transparent)',
              fontSize: '0.78rem',
            }}
          >
            <strong>Honest model status:</strong> No trained model is running yet. Rules find where to look. A model hint is optional and marked not validated.
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote={`Limits: 1 crop & 3 close-ups; approximate position (~${s1?.position_error_m ?? '—'} m) until corners match.`}
      />
    </div>
  );
}
