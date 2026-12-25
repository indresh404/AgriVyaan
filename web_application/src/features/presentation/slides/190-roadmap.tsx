import { motion } from 'motion/react';
import { CheckCircle2, CircleDot } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Roadmap',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: ['battery_coverage_est'],
  notes:
    'Honest progression from today’s working prototype to ground validation, repeat-flight change detection, KVK/agronomist verification, small field pilot, additional crops, multispectral, and swarm (simulation only).',
};

const MILESTONES = [
  { label: 'Prototype built', detail: 'Engine, Flutter app, web portal, offline guide', done: true },
  { label: 'Ground validation', detail: 'Match crop corners and verify spot positions', done: false },
  { label: 'Second flight & change detection', detail: 'Compare repeat scans over the same crop', done: false },
  { label: 'Expert verification', detail: 'KVK / agronomist review of water & blight rules', done: false },
  { label: 'Small field pilot', detail: 'Measure real unit economics & farmer follow-through', done: false },
  { label: 'More crops (own data)', detail: 'Expand beyond potato with crop-specific datasets', done: false },
  { label: 'Multispectral camera', detail: 'Evaluate narrow-band indices where budget allows', done: false },
  { label: 'Multi-drone swarm', detail: 'Simulation only — not deployed in field', done: false },
];

export default function Slide190Roadmap({ active, step, reducedMotion, t }: SlideProps) {
  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Step-by-Step Validation', 'आगे की राह')}</span>
        <AnimatedHeadline
          text={t('From prototype to verified field pilot', 'प्रोटोटाइप से सत्यापित फ़ील्ड पायलट तक')}
          highlightWord="verified"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10, margin: '14px 0' }}>
        {MILESTONES.map((m, idx) => {
          const visible = step >= 1 || idx < 4;
          return (
            <motion.div
              key={m.label}
              className="pres-glass"
              initial={{ opacity: 0, y: 12 }}
              animate={active && visible ? { opacity: 1, y: 0 } : { opacity: 0.3, y: 6 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.42, delay: reducedMotion ? 0 : idx * 0.06, ease: MOTION.easeExpo }}
              style={{
                padding: 13,
                borderLeft: `4px solid ${m.done ? 'var(--ok)' : 'var(--border-strong)'}`,
                display: 'flex',
                flexDirection: 'column',
                gap: 5,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                {m.done ? (
                  <CheckCircle2 size={15} style={{ color: 'var(--ok)', flexShrink: 0 }} aria-hidden="true" />
                ) : (
                  <CircleDot size={15} style={{ color: 'var(--warn)', flexShrink: 0 }} aria-hidden="true" />
                )}
                <strong style={{ fontSize: '0.88rem' }}>
                  {idx + 1}. {m.label}
                </strong>
              </div>
              <span style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>{m.detail}</span>
            </motion.div>
          );
        })}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Swarm coordination is simulation only; rules await KVK / agronomist review"
      />
    </div>
  );
}
