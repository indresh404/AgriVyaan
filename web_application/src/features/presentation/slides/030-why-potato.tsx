import { motion } from 'motion/react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { BarRace } from '../components/Charts/D3Charts';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Why Potato',
  steps: 2,
  adSeconds: 8,
  ad: 'short',
  sources: ['potato_production_india', 'potato_area_india', 'blight_loss_range'],
  notes:
    'India produces 51.3M tonnes of potato on 2.16M ha (FAOSTAT 2022 via ICAR-CPRI), concentrated in the Indo-Gangetic belt. Late blight can cause 20–75% yield loss in severe seasons.',
};

export default function Slide030WhyPotato({ active, step, reducedMotion, t }: SlideProps) {
  const prod = getVerifiedFact('potato_production_india');
  const area = getVerifiedFact('potato_area_india');
  const blight = getVerifiedFact('blight_loss_range');

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('First Target Crop', 'पहली लक्षित फसल')}</span>
        <AnimatedHeadline
          text={t('High value, fast blight risk', 'उच्च मूल्य, तेज़ झुलसा जोखिम')}
          highlightWord="blight"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 14, marginTop: 12 }}>
        {prod && (
          <motion.div
            className="pres-glass"
            style={{ padding: 18 }}
            initial={{ opacity: 0, y: 14 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
            transition={{ duration: reducedMotion ? 0.15 : 0.45, ease: MOTION.easeExpo }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>India annual output</span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--accent)' }}>
              <CountUp value={Number(prod.value)} decimals={1} suffix="M t" active={active} reducedMotion={reducedMotion} />
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--subtle)' }}>FAOSTAT 2022 · India</div>
          </motion.div>
        )}

        {area && (
          <motion.div
            className="pres-glass"
            style={{ padding: 18 }}
            initial={{ opacity: 0, y: 14 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
            transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : 0.08, ease: MOTION.easeExpo }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Harvested potato area</span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--text)' }}>
              <CountUp value={Number(area.value)} decimals={2} suffix="M ha" active={active} reducedMotion={reducedMotion} />
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--subtle)' }}>Indo-Gangetic belt core</div>
          </motion.div>
        )}

        {blight && (
          <motion.div
            className="pres-glass"
            style={{ padding: 18 }}
            initial={{ opacity: 0, y: 14 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 }}
            transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : 0.16, ease: MOTION.easeExpo }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>Late blight loss range</span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div className="tabular-nums" style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--bad)' }}>
              {blight.value}%
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--subtle)' }}>ICAR-CPRI · 2019–2022 · India</div>
          </motion.div>
        )}
      </div>

      <div className="pres-glass" style={{ padding: 18, marginTop: 12 }}>
        <BarRace
          title="Severe-season late blight yield loss bounds vs early scouting goal"
          xLabel="Yield loss (%)"
          evidence="sourced"
          active={active && step >= 0}
          reducedMotion={reducedMotion}
          maxVal={85}
          altText="Bar chart comparing severe late blight yield loss bounds of 20% to 75% in India."
          items={[
            { label: 'Moderate blight season (low bound)', value: 20, unit: '%', color: 'var(--chart-2)' },
            { label: 'Severe blight season (high bound)', value: 75, unit: '%', color: 'var(--chart-5)' },
          ]}
        />
      </div>

      <SourceFooter sources={meta.sources} />
    </div>
  );
}
