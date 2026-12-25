import { motion } from 'motion/react';
import { Volume2 } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import interviewsRaw from '../content/interviews.json';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'What Farmers Said',
  steps: 4,
  adSeconds: 11,
  ad: 'full',
  sources: ['census_2015_small_marginal_share'],
  notes:
    'Field conversation statements recorded in Pratapgarh. No fabricated farmer count is displayed when n is null. Quotes are shown only with explicit consent.',
};

export default function Slide090FarmersSaid({ active, step, reducedMotion, t }: SlideProps) {
  const findings = interviewsRaw.findings || [];
  const activeIdx = Math.min(step, Math.max(0, findings.length - 1));

  return (
    <div className="pres-stage-frame">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <span className="pres-pill warm">{t('Field Reality', 'किसानों की बात')}</span>
          <AnimatedHeadline
            text={t('What farmers told us', 'किसानों ने जो बताया')}
            highlightWord="told"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
          />
        </div>
        <span className="pres-pill">
          {interviewsRaw.district} · {interviewsRaw.crop}
          {interviewsRaw.n ? ` · n=${interviewsRaw.n}` : ''}
        </span>
      </div>

      <div style={{ display: 'grid', gap: 12, margin: '14px 0' }}>
        {findings.map((f, idx) => {
          const isCurrent = idx === activeIdx;
          const isRevealed = idx <= activeIdx;
          return (
            <motion.div
              key={f.id}
              className="pres-glass"
              initial={{ opacity: 0, x: -16 }}
              animate={
                active && isRevealed
                  ? { opacity: isCurrent ? 1 : 0.62, x: 0, scale: isCurrent ? 1.01 : 1 }
                  : { opacity: 0.18, x: -8, scale: 1 }
              }
              transition={{ duration: reducedMotion ? 0.15 : 0.42, ease: MOTION.easeExpo }}
              style={{
                padding: '16px 18px',
                borderLeft: `4px solid ${isCurrent ? 'var(--accent-warm)' : 'var(--border)'}`,
                display: 'flex',
                alignItems: 'center',
                gap: 14,
              }}
            >
              <Volume2
                size={22}
                style={{ color: isCurrent ? 'var(--accent-warm)' : 'var(--subtle)', flexShrink: 0 }}
                aria-hidden="true"
              />
              <div>
                <div className="pres-display" style={{ fontSize: 'clamp(1.05rem, 1.65vw, 1.4rem)', fontWeight: 700 }}>
                  “{f.statement}”
                </div>
                {isCurrent && (
                  <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 4 }}>{f.detail}</div>
                )}
              </div>
            </motion.div>
          );
        })}
      </div>

      {/* Progress rail */}
      <div style={{ display: 'flex', gap: 6, marginBottom: 6 }}>
        {findings.map((f, idx) => (
          <div
            key={f.id}
            style={{
              flex: 1,
              height: 4,
              borderRadius: 99,
              background: idx <= activeIdx ? 'var(--accent-warm)' : 'var(--border)',
              transition: reducedMotion ? 'none' : 'background 260ms ease',
            }}
          />
        ))}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote={`Field observations (${interviewsRaw.district})`}
      />
    </div>
  );
}
