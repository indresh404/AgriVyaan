import { motion } from 'motion/react';
import { History, Languages, ScanSearch, UserCheck } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Our Answer & 5 Phases',
  steps: 2,
  adSeconds: 9,
  ad: 'short',
  sources: ['reading_level_target', 'lab_to_field_ai_gap'],
  notes:
    'AgriVyaan answers the adoption gap with four pillars and a five-phase workflow from booking and full-crop scan to targeted rescan, operator verification, and farmer action.',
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

const PHASES = [
  { num: 1, title: 'Book & Setup', src: '/assets/about/phase_1.png' },
  { num: 2, title: 'Full-Crop Scan', src: '/assets/about/phase_2.png' },
  { num: 3, title: 'Close-Up Rescan', src: '/assets/about/phase_3.png' },
  { num: 4, title: 'Operator Check', src: '/assets/about/phase_4.png' },
  { num: 5, title: 'Farmer Action', src: '/assets/about/phase_5.png' },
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

      <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1.05fr) minmax(0, 1fr)', gap: 16, margin: '10px 0', alignItems: 'center' }}>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 12 }}>
          {PILLARS.map((p, idx) => {
            const Icon = p.Icon;
            return (
              <motion.div
                key={p.title}
                className="pres-glass"
                initial={{ opacity: 0, y: 16 }}
                animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 16 }}
                transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : idx * 0.07, ease: MOTION.easeExpo }}
                style={{
                  padding: 16,
                  borderTop: `3px solid ${p.color}`,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                }}
              >
                <Icon size={22} style={{ color: p.color }} aria-hidden="true" />
                <h3 className="pres-display" style={{ margin: 0, fontSize: '1.08rem' }}>{p.title}</h3>
                <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--muted)' }}>{p.desc}</p>
              </motion.div>
            );
          })}
        </div>

        {/* 5 Phases listed vertically with edge-to-edge 16:10 thumbnails */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {PHASES.map((ph, idx) => (
            <motion.figure
              key={ph.num}
              className="pres-glass"
              initial={{ opacity: 0, x: 16 }}
              animate={active && (step >= 1 || idx < 5) ? { opacity: 1, x: 0 } : { opacity: 0.4, x: 8 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : 0.15 + idx * 0.06, ease: MOTION.easeExpo }}
              style={{ margin: 0, padding: '8px 12px', display: 'flex', alignItems: 'center', gap: 14 }}
            >
              <div
                style={{
                  width: 'clamp(112px, 11vw, 140px)',
                  aspectRatio: '16 / 10',
                  borderRadius: 10,
                  overflow: 'hidden',
                  flexShrink: 0,
                }}
              >
                <img
                  src={ph.src}
                  alt={`Phase ${ph.num}: ${ph.title}`}
                  style={{
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    objectPosition: 'center',
                    display: 'block',
                  }}
                />
              </div>
              <figcaption style={{ fontSize: '0.94rem', fontWeight: 700, color: 'var(--text)' }}>
                Phase {ph.num} · {ph.title}
              </figcaption>
            </motion.figure>
          ))}
        </div>
      </div>

      <SourceFooter sources={meta.sources} extraNote="5-phase workflow from About & prototype architecture" />
    </div>
  );
}
