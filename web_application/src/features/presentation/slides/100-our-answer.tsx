import { motion } from 'motion/react';
import { History, Languages, ScanSearch, UserCheck } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Our Answer',
  steps: 2,
  adSeconds: 8,
  ad: 'short',
  sources: ['reading_level_target', 'lab_to_field_ai_gap'],
  notes:
    'AgriVyaan answers the adoption gap with four pillars: smart two-stage inspection, human verification, farmer language and voice, and follow-up memory.',
};

const PILLARS = [
  {
    title: 'Smart two-stage inspection',
    desc: 'Full-crop sweep flags weak zones before close-up capture.',
    Icon: ScanSearch,
    color: 'var(--accent)',
  },
  {
    title: 'Human verification',
    desc: 'Every pattern is checked by an operator before reaching the farmer.',
    Icon: UserCheck,
    color: 'var(--accent-cool)',
  },
  {
    title: 'Farmer language & voice',
    desc: 'Plain words at Fog <= 6 paired with regional voice notes.',
    Icon: Languages,
    color: 'var(--accent-warm)',
  },
  {
    title: 'Follow-up memory',
    desc: 'Tracks recurring weak spots across scans over the season.',
    Icon: History,
    color: 'var(--earth)',
  },
];

export default function Slide100OurAnswer({ active, step, reducedMotion, t }: SlideProps) {
  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('The AgriVyaan Approach', 'हमारा समाधान')}</span>
        <AnimatedHeadline
          text={t('Where to look. What to do. Checked by a person.', 'कहाँ देखना है। क्या करना है। इंसान द्वारा जाँचा गया।')}
          highlightWord="Checked"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 14, margin: '18px 0' }}>
        {PILLARS.map((p, idx) => {
          const Icon = p.Icon;
          const revealed = step >= 1 || idx < 2;
          return (
            <motion.div
              key={p.title}
              className="pres-glass"
              initial={{ opacity: 0, y: 18 }}
              animate={active && revealed ? { opacity: 1, y: 0 } : { opacity: 0.25, y: 10 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.48, delay: reducedMotion ? 0 : idx * 0.08, ease: MOTION.easeExpo }}
              style={{
                padding: 20,
                borderTop: `3px solid ${p.color}`,
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
              }}
            >
              <Icon size={24} style={{ color: p.color }} aria-hidden="true" />
              <h3 className="pres-display" style={{ margin: 0, fontSize: '1.1rem' }}>{p.title}</h3>
              <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--muted)' }}>{p.desc}</p>
            </motion.div>
          );
        })}
      </div>

      <SourceFooter sources={meta.sources} extraNote="Prototype design architecture" />
    </div>
  );
}
