import { motion } from 'motion/react';
import { RotateCcw } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Closing — AgriVyaan',
  steps: 1,
  adSeconds: 8,
  ad: 'short',
  sources: ['cost_per_acre_est'],
  notes:
    'Closing slide: reiterate that AgriVyaan is a prototype, findings are possible patterns verified by a person, and offer replay.',
};

export default function Slide200Closing({ active, reducedMotion, t }: SlideProps) {
  return (
    <div className="pres-stage-frame" style={{ justifyContent: 'space-between' }}>
      <div>
        <span className="pres-pill warm">{t('Prototype Status', 'प्रोटोटाइप स्थिति')}</span>
        <AnimatedHeadline
          text={t('Check before you spray.', 'छिड़काव से पहले जाँच करें।')}
          highlightWord="spray."
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'clamp(2.1rem, 4.4vw, 4rem)', marginTop: 10 }}
        />
      </div>

      <motion.div
        className="pres-glass"
        initial={{ opacity: 0, y: 14 }}
        animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
        transition={{ duration: reducedMotion ? 0.15 : 0.5, ease: MOTION.easeExpo }}
        style={{ padding: 24, display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 18, margin: '14px 0' }}
      >
        <div>
          <h3 className="pres-display" style={{ margin: '0 0 8px', fontSize: '1.05rem', color: 'var(--accent)' }}>
            Three DaaS Services
          </h3>
          <ul style={{ margin: 0, paddingLeft: 18, color: 'var(--muted)', fontSize: '0.9rem', lineHeight: 1.7 }}>
            <li>Crop check (two-stage scan)</li>
            <li>Targeted spraying</li>
            <li>Check &amp; spray combined</li>
          </ul>
        </div>

        <div>
          <h3 className="pres-display" style={{ margin: '0 0 8px', fontSize: '1.05rem', color: 'var(--accent-cool)' }}>
            Honest Prototype Note
          </h3>
          <p style={{ margin: 0, color: 'var(--muted)', fontSize: '0.9rem', lineHeight: 1.6 }}>
            Prototype. Findings are possible patterns, verified by a person. Rules await KVK / agronomist review.
          </p>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 10 }}>
          <div>
            <h3 className="pres-display" style={{ margin: '0 0 6px', fontSize: '1.05rem' }}>
              Project Links
            </h3>
            <div style={{ fontSize: '0.86rem', color: 'var(--muted)' }}>
              AgriVyaan · Pratapgarh Potato Prototype · Web &amp; Offline App
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              window.location.hash = '#1';
              window.dispatchEvent(new HashChangeEvent('hashchange'));
            }}
            className="pres-pill"
            style={{
              cursor: 'pointer',
              alignSelf: 'flex-start',
              padding: '9px 16px',
              background: 'var(--accent)',
              color: 'var(--accent-contrast)',
              fontSize: '0.86rem',
            }}
          >
            <RotateCcw size={15} aria-hidden="true" />
            <span>Replay from slide 1</span>
          </button>
        </div>
      </motion.div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Prototype · Findings are possible patterns, verified by a person."
      />
    </div>
  );
}
