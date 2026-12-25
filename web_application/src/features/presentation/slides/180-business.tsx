import { motion } from 'motion/react';
import { ArrowRight, CheckCircle2, Droplets, ScanSearch } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Business Model (Estimates & Hypotheses)',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: ['cost_per_acre_est', 'nso_2019_income', 'battery_coverage_est'],
  notes:
    'Three Drone-as-a-Service offerings. Payers (FPOs, processors, seed producers, insurers) are hypotheses to test. Unit economics fields remain open until field trials.',
};

const SERVICES = [
  { name: 'Crop check', desc: 'Two-stage scan + guided walk-through map', Icon: ScanSearch },
  { name: 'Spraying', desc: 'Targeted pass on operator-verified zones', Icon: Droplets },
  { name: 'Check & spray', desc: 'Combined inspect-first workflow', Icon: CheckCircle2 },
];

const PAYER_HYPOTHESES = ['FPOs & Cooperatives', 'Potato Processors', 'Seed Producers', 'Crop Insurers'];

export default function Slide180Business({ active, step, facts, reducedMotion, t }: SlideProps) {
  const est = facts['cost_per_acre_est'];
  const bat = facts['battery_coverage_est'];

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill warm">{t('Shared Fleet Model · Estimate', 'साझा ड्रोन सेवा · अनुमान')}</span>
        <AnimatedHeadline
          text={t('Shared drone service, zero farmer hardware cost', 'साझा ड्रोन सेवा, किसान पर कोई मशीन खर्च नहीं')}
          highlightWord="zero"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12, marginTop: 12 }}>
        {SERVICES.map((s, idx) => {
          const Icon = s.Icon;
          return (
            <motion.div
              key={s.name}
              className="pres-glass"
              initial={{ opacity: 0, y: 12 }}
              animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.44, delay: reducedMotion ? 0 : idx * 0.08, ease: MOTION.easeExpo }}
              style={{ padding: 15, display: 'flex', flexDirection: 'column', gap: 6 }}
            >
              <Icon size={20} style={{ color: 'var(--accent)' }} aria-hidden="true" />
              <strong style={{ fontSize: '0.98rem' }}>{s.name}</strong>
              <span style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>{s.desc}</span>
            </motion.div>
          );
        })}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: 14, margin: '12px 0' }}>
        <div className="pres-glass" style={{ padding: 15, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <strong style={{ fontSize: '0.9rem' }}>Target service price</strong>
            <EvidenceBadge kind="estimate" label="ESTIMATE" />
          </div>
          <div className="tabular-nums" style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--warn)' }}>
            ₹{est?.value || '150–250'} <span style={{ fontSize: '1rem', fontWeight: 500 }}>/ acre</span>
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
            Sized for affordability vs ₹10,218/mo farm household income. Battery estimate: {bat?.value || '4–6'} acres/pack.
          </div>
        </div>

        <div className="pres-glass" style={{ padding: 15, display: 'flex', flexDirection: 'column', gap: 8, opacity: step >= 1 ? 1 : 0.55 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <strong style={{ fontSize: '0.9rem' }}>Potential payers (hypotheses)</strong>
            <EvidenceBadge kind="to_measure" label="To test in trials" />
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {PAYER_HYPOTHESES.map((p) => (
              <span key={p} className="pres-pill">{p}</span>
            ))}
          </div>
          <div style={{ fontSize: '0.78rem', color: 'var(--subtle)', display: 'flex', alignItems: 'center', gap: 6, marginTop: 'auto' }}>
            <span>Unit economics (CAC, utilisation, margin):</span>
            <ArrowRight size={13} aria-hidden="true" />
            <strong>To be filled after field trials</strong>
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="All pricing & payer figures are estimates pending field trials"
      />
    </div>
  );
}
