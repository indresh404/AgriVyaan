import { motion } from 'motion/react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { BeforeAfter } from '../components/BeforeAfter';
import { SourceFooter } from '../components/SourceFooter';
import manifestRaw from '../content/assets.manifest.json';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

const ASSETS = manifestRaw.assets;

export const meta: SlideMeta = {
  title: 'Real Survey Photos',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: ['potato_area_india'],
  notes:
    'Real captures from the Pratapgarh potato survey: Stage 1 full-crop aerial photo, engine overlay comparison, and three Stage 2 close-ups. All EXIF and GPS metadata stripped during export.',
};

export default function Slide085SurveyPhotos({ active, step, reducedMotion, t }: SlideProps) {
  const closeups = [ASSETS.closeup_1, ASSETS.closeup_2, ASSETS.closeup_3];

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Captured Imagery', 'खेत की वास्तविक तस्वीरें')}</span>
        <AnimatedHeadline
          text={t('From full crop to leaf close-ups', 'पूरे खेत से पत्तियों के क्लोज़-अप तक')}
          highlightWord="leaf"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.2fr) minmax(0, 1fr)', gap: 16, margin: '10px 0', alignItems: 'stretch' }}>
        <div className="pres-glass" style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div style={{ fontSize: '0.8rem', fontWeight: 600, color: 'var(--muted)' }}>
            Drag slider: Original Stage 1 vs Engine overlay
          </div>
          <BeforeAfter
            beforeSrc={ASSETS.stage1_before.src}
            afterSrc={ASSETS.stage1_after.src}
            beforeLabel="Captured crop"
            afterLabel="Engine zones"
            beforeAlt={ASSETS.stage1_before.alt}
            afterAlt={ASSETS.stage1_after.alt}
          />
        </div>

        <div style={{ display: 'grid', gridTemplateRows: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
          {closeups.map((c, idx) => (
            <motion.figure
              key={c.src}
              className="pres-glass"
              initial={{ opacity: 0, x: 16 }}
              animate={active && (step >= 1 || idx === 0) ? { opacity: 1, x: 0 } : { opacity: 0.35, x: 8 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : idx * 0.08, ease: MOTION.easeExpo }}
              style={{ margin: 0, overflow: 'hidden', display: 'grid', gridTemplateColumns: '120px 1fr', alignItems: 'center', gap: 12, padding: 8 }}
            >
              <img
                src={c.src}
                alt={c.alt}
                loading="lazy"
                style={{ width: '100%', height: 78, objectFit: 'cover', borderRadius: 8 }}
              />
              <figcaption style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                <strong style={{ display: 'block', color: 'var(--text)' }}>Close-up #{idx + 1}</strong>
                {c.alt}
              </figcaption>
            </motion.figure>
          ))}
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="EXIF & GPS metadata stripped in export-web"
      />
    </div>
  );
}
