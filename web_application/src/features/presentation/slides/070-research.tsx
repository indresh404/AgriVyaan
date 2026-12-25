import { AnimatedHeadline } from '../components/AnimatedText';
import { BarRace, Donut } from '../components/Charts/D3Charts';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Research and Benchmarks',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: [
    'reading_level_existing_apps',
    'reading_level_target',
    'lab_to_field_ai_gap',
    'namo_drone_didi_target',
  ],
  notes:
    'Two key risks motivate our design: typical agritech advisories read at Gunning Fog 10.5 (target <= 6.0), and leaf AI drops from ~99% in lab datasets to ~31% on unseen field photos, so human verification is essential.',
};

export default function Slide070Research({ active, step, reducedMotion, t }: SlideProps) {
  const fogExisting = getVerifiedFact('reading_level_existing_apps');
  const fogTarget = getVerifiedFact('reading_level_target');
  const labToField = getVerifiedFact('lab_to_field_ai_gap');
  const droneDidi = getVerifiedFact('namo_drone_didi_target');

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Evidence & Design Targets', 'शोध और डिज़ाइन लक्ष्य')}</span>
        <AnimatedHeadline
          text={t('Why plain language and human checks matter', 'सरल भाषा और मानव जाँच क्यों ज़रूरी')}
          highlightWord="human"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 14, margin: '10px 0' }}>
        <div className="pres-glass" style={{ padding: 16 }}>
          <BarRace
            title="Advisory reading level (Gunning Fog)"
            xLabel="Grade level (lower = easier)"
            evidence="target"
            active={active}
            reducedMotion={reducedMotion}
            maxVal={14}
            altText="Bar chart comparing existing advisory Gunning Fog score of 10.5 against AgriVyaan design target of 6.0."
            items={[
              {
                label: 'Typical agritech text (Sourced)',
                value: Number(fogExisting?.value || 10.5),
                unit: 'Fog',
                color: 'var(--chart-2)',
              },
              {
                label: 'AgriVyaan target (Design target)',
                value: Number(fogTarget?.value || 6.0),
                unit: 'Fog',
                color: 'var(--chart-1)',
              },
            ]}
          />
        </div>

        <div className="pres-glass" style={{ padding: 16 }}>
          <Donut
            title="Cross-domain leaf AI drop (PlantVillage)"
            centerValue={`${labToField?.value || 31}%`}
            centerLabel="Field transfer"
            evidence="sourced"
            active={active}
            reducedMotion={reducedMotion}
            altText="Donut chart showing 31% field-transfer accuracy versus 69% accuracy drop from 99% lab accuracy."
            slices={[
              { label: 'Field-transfer accuracy', value: Number(labToField?.value || 31), color: 'var(--chart-1)' },
              { label: 'Lab-to-field drop', value: 100 - Number(labToField?.value || 31), color: 'var(--chart-5)' },
            ]}
          />
        </div>

        {droneDidi && (
          <div className="pres-glass" style={{ padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--muted)' }}>Namo Drone Didi spray fleet</span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--accent)' }}>
              <CountUp value={Number(droneDidi.value)} suffix="+" active={active} reducedMotion={reducedMotion} />
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
              Spraying drones rolling out — scouting still needed first.
            </div>
          </div>
        )}
      </div>

      <div
        className="pres-glass"
        style={{
          padding: '10px 14px',
          borderColor: 'var(--warn)',
          opacity: step >= 1 ? 1 : 0.72,
          fontSize: '0.82rem',
          display: 'flex',
          flexWrap: 'wrap',
          gap: 10,
          alignItems: 'center',
        }}
      >
        <EvidenceBadge kind="to_measure" label="Hypotheses to validate" />
        <span>Zone-only spraying reduces chemical load · Voice summaries improve action follow-through.</span>
      </div>

      <SourceFooter sources={meta.sources} />
    </div>
  );
}
