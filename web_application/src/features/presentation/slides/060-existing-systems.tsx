import { motion } from 'motion/react';
import { CheckCircle2, AlertTriangle } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import existingSystemsRaw from '../content/existing_systems.json';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

interface ExistingSystemItem {
  name: string;
  category: string;
  what_it_does: string;
  who_it_serves: string;
  gap_for_smallholders: string;
  source: string;
  url: string;
  verified_on: string;
}

const SYSTEMS = existingSystemsRaw as ExistingSystemItem[];
const CATEGORIES = ['Drone scouting', 'Data platform', 'Indian platform', 'Photo & advisory', 'Spraying drone'];

export const meta: SlideMeta = {
  title: 'Existing Systems and Their Gaps',
  steps: 5,
  adSeconds: 12,
  ad: 'full',
  sources: ['namo_drone_didi_target'],
  notes:
    'Review of 14 existing systems across 5 categories, checked on 2026-04-10 from public product pages. They serve large estates, researchers, or single-leaf uploads — leaving a smallholder whole-crop gap.',
};

export default function Slide060ExistingSystems({ active, step, reducedMotion, t }: SlideProps) {
  const activeCat = CATEGORIES[Math.min(step, CATEGORIES.length - 1)];
  const items = SYSTEMS.filter((s) => s.category === activeCat);

  return (
    <div className="pres-stage-frame">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <span className="pres-pill">{t('Landscape Scan', 'मौजूदा प्रणालियाँ')}</span>
          <AnimatedHeadline
            text={t('What exists, and where smallholders get left out', 'मौजूदा विकल्प और छोटे किसानों की कमी')}
            highlightWord="left"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
          />
        </div>
        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {CATEGORIES.map((cat, idx) => (
            <span
              key={cat}
              className="pres-pill"
              style={{
                background: idx === step ? 'var(--accent)' : 'var(--surface)',
                color: idx === step ? 'var(--accent-contrast)' : 'var(--muted)',
                borderColor: idx === step ? 'var(--accent)' : 'var(--border)',
              }}
            >
              {cat}
            </span>
          ))}
        </div>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))',
          gap: 12,
          margin: '14px 0',
        }}
      >
        {items.map((item, idx) => (
          <motion.article
            key={item.name}
            className="pres-glass"
            initial={{ opacity: 0, y: 14 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
            transition={{ duration: reducedMotion ? 0.15 : 0.44, delay: reducedMotion ? 0 : idx * 0.075, ease: MOTION.easeExpo }}
            style={{ padding: 15, display: 'flex', flexDirection: 'column', gap: 8 }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 }}>
              <h3 className="pres-display" style={{ margin: 0, fontSize: '1.05rem' }}>{item.name}</h3>
              <span style={{ fontSize: '0.68rem', color: 'var(--subtle)' }}>Checked {item.verified_on}</span>
            </div>

            <div style={{ display: 'flex', gap: 6, alignItems: 'flex-start', fontSize: '0.8rem', color: 'var(--ok)' }}>
              <CheckCircle2 size={14} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
              <span><strong>Does well:</strong> {item.what_it_does}</span>
            </div>

            <div style={{ display: 'flex', gap: 6, alignItems: 'flex-start', fontSize: '0.8rem', color: 'var(--warn)' }}>
              <AlertTriangle size={14} style={{ flexShrink: 0, marginTop: 2 }} aria-hidden="true" />
              <span><strong>Smallholder gap:</strong> {item.gap_for_smallholders}</span>
            </div>

            <div style={{ marginTop: 'auto', fontSize: '0.7rem', color: 'var(--subtle)' }}>
              Source: {item.source}
            </div>
          </motion.article>
        ))}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Public product pages checked 2026-04-10 (step through categories)"
      />
    </div>
  );
}
