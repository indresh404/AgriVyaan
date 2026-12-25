import { useState } from 'react';
import { motion } from 'motion/react';
import {
  ArrowRight,
  BookOpen,
  Droplets,
  EyeOff,
  SprayCan,
  UserX,
  Wallet,
  WifiOff,
} from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Seven Field Problems',
  steps: 3,
  adSeconds: 10,
  ad: 'full',
  sources: ['blight_loss_range', 'reading_level_existing_apps', 'census_2015_small_marginal_share'],
  notes:
    'Seven daily constraints observed in smallholder potato farming: late detection, whole-crop spraying, guesswork watering, no easy expert access, literacy/language barriers, patchy connectivity, and hardware cost.',
};

const PROBLEMS = [
  {
    id: 'late',
    title: 'Late detection',
    severity: 'bad',
    color: 'var(--bad)',
    Icon: EyeOff,
    evidence: 'Sourced · 20–75% blight risk',
    proof: 'Visual damage spreads before foot scouting catches it.',
  },
  {
    id: 'spray',
    title: 'Spraying the whole crop',
    severity: 'bad',
    color: 'var(--bad)',
    Icon: SprayCan,
    evidence: 'Survey finding · Pratapgarh',
    proof: 'Healthy rows get sprayed alongside stressed corners.',
  },
  {
    id: 'water',
    title: 'Watering by guess',
    severity: 'warn',
    color: 'var(--warn)',
    Icon: Droplets,
    evidence: 'Survey finding · Pratapgarh',
    proof: 'Calendar irrigation ignores local soil-moisture balance.',
  },
  {
    id: 'expert',
    title: 'No easy expert access',
    severity: 'warn',
    color: 'var(--warn)',
    Icon: UserX,
    evidence: 'Survey finding · Verbal advice',
    proof: 'Farmers call a neighbour or dealer without crop photos.',
  },
  {
    id: 'literacy',
    title: 'Language & reading barrier',
    severity: 'warn',
    color: 'var(--warn)',
    Icon: BookOpen,
    evidence: 'Sourced · Fog 10.5 grade',
    proof: 'English text advisories exclude low-literacy readers.',
  },
  {
    id: 'offline',
    title: 'Patchy connectivity',
    severity: 'cool',
    color: 'var(--accent-cool)',
    Icon: WifiOff,
    evidence: 'Field constraint',
    proof: 'Cloud-only apps fail at the crop edge.',
  },
  {
    id: 'cost',
    title: 'Cost of tools',
    severity: 'bad',
    color: 'var(--bad)',
    Icon: Wallet,
    evidence: 'Sourced · 86.21% < 2 ha',
    proof: 'Hardware ownership does not pencil out on 1 ha.',
  },
];

export default function Slide050Problems({ active, step, reducedMotion, t }: SlideProps) {
  const [hovered, setHovered] = useState<string | null>(null);
  const showProof = step >= 1;
  const showGap = step >= 2;

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill bad">{t('The Adoption Gap', 'मुख्य समस्याएँ')}</span>
        <AnimatedHeadline
          text={t('Seven barriers on the ground', 'ज़मीन पर सात बड़ी बाधाएँ')}
          highlightWord="seven"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 12, margin: '12px 0' }}>
        {PROBLEMS.map((p, idx) => {
          const Icon = p.Icon;
          const isProofVisible = showProof || hovered === p.id;
          return (
            <motion.div
              key={p.id}
              className="pres-glass"
              tabIndex={0}
              onMouseEnter={() => setHovered(p.id)}
              onMouseLeave={() => setHovered(null)}
              onFocus={() => setHovered(p.id)}
              onBlur={() => setHovered(null)}
              initial={{ opacity: 0, scale: 0.94, y: 12 }}
              animate={active ? { opacity: 1, scale: 1, y: 0 } : { opacity: 0, scale: 0.94, y: 12 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.42, delay: reducedMotion ? 0 : idx * 0.065, ease: MOTION.easeExpo }}
              style={{
                padding: '15px 16px',
                borderLeft: `4px solid ${p.color}`,
                display: 'flex',
                flexDirection: 'column',
                gap: 7,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <motion.span
                  animate={reducedMotion || !active ? undefined : { scale: [1, 1.12, 1] }}
                  transition={{ duration: 2.6, repeat: Infinity, delay: idx * 0.25 }}
                  style={{
                    display: 'inline-grid',
                    placeItems: 'center',
                    width: 30,
                    height: 30,
                    borderRadius: 8,
                    background: `color-mix(in srgb, ${p.color} 16%, transparent)`,
                    flexShrink: 0,
                  }}
                >
                  <Icon size={17} style={{ color: p.color }} aria-hidden="true" />
                </motion.span>
                <strong style={{ fontSize: '0.95rem' }}>{p.title}</strong>
              </div>
              <div style={{ fontSize: '0.74rem', color: p.color, fontWeight: 600 }}>{p.evidence}</div>
              {isProofVisible && (
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>{p.proof}</div>
              )}
            </motion.div>
          );
        })}
      </div>

      <motion.div
        className="pres-glass"
        initial={{ opacity: 0, y: 10 }}
        animate={active && showGap ? { opacity: 1, y: 0 } : { opacity: 0.35, y: 6 }}
        transition={{ duration: reducedMotion ? 0.15 : 0.45, ease: MOTION.easeExpo }}
        style={{
          padding: '10px 16px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          borderColor: 'var(--accent)',
        }}
      >
        <span style={{ fontWeight: 600, fontSize: '0.9rem' }}>
          All seven point to one gap: no offline, affordable, human-checked zone guide.
        </span>
        <ArrowRight size={20} style={{ color: 'var(--accent)', flexShrink: 0 }} aria-hidden="true" />
      </motion.div>

      <SourceFooter sources={meta.sources} extraNote="Hover or step to reveal evidence" />
    </div>
  );
}
