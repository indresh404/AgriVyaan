import { motion } from 'motion/react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Farmer Reality in India',
  steps: 2,
  adSeconds: 8,
  ad: 'full',
  sources: [
    'census_2015_small_marginal_share',
    'census_2015_avg_holding',
    'nso_2019_income',
    'nso_2019_debt_share',
  ],
  notes:
    '86.21% of operational holdings are under 2 ha, averaging 1.08 ha (Census 2015-16). Average agricultural household income is INR 10,218/month and 50.2% carry debt (NSO 2018-19). Hardware ownership is out of reach.',
};

export default function Slide040FarmerReality({ active, step, reducedMotion, t }: SlideProps) {
  const cards = [
    {
      fact: getVerifiedFact('census_2015_small_marginal_share'),
      decimals: 2,
      prefix: '',
      suffix: '%',
      color: 'var(--accent)',
      caption: 'Holdings under 2 hectares',
    },
    {
      fact: getVerifiedFact('census_2015_avg_holding'),
      decimals: 2,
      prefix: '',
      suffix: ' ha',
      color: 'var(--accent-cool)',
      caption: 'National average holding size',
    },
    {
      fact: getVerifiedFact('nso_2019_income'),
      decimals: 0,
      prefix: '₹',
      suffix: '/mo',
      color: 'var(--warn)',
      caption: 'Average farm household income',
    },
    {
      fact: getVerifiedFact('nso_2019_debt_share'),
      decimals: 1,
      prefix: '',
      suffix: '%',
      color: 'var(--bad)',
      caption: 'Households with outstanding debt',
    },
  ];

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Smallholder Economics', 'छोटे किसानों की वास्तविकता')}</span>
        <AnimatedHeadline
          text={t('Built for 1-hectare reality', '1 हेक्टेयर की वास्तविकता के लिए')}
          highlightWord="1-hectare"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: 14, margin: '14px 0' }}>
        {cards.map((c, idx) => {
          if (!c.fact) return null;
          const visible = step >= 1 || idx < 2;
          return (
            <motion.div
              key={c.fact.key}
              className="pres-glass"
              style={{ padding: 20, display: 'flex', flexDirection: 'column', gap: 8 }}
              initial={{ opacity: 0, y: 16 }}
              animate={active && visible ? { opacity: 1, y: 0 } : { opacity: 0.28, y: 10 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : idx * 0.08, ease: MOTION.easeExpo }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                <span style={{ fontSize: '0.76rem', color: 'var(--muted)', fontWeight: 600 }}>{c.caption}</span>
                <EvidenceBadge kind="sourced" />
              </div>
              <div style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: c.color }}>
                <CountUp
                  value={Number(c.fact.value)}
                  decimals={c.decimals}
                  prefix={c.prefix}
                  suffix={c.suffix}
                  active={active && visible}
                  reducedMotion={reducedMotion}
                />
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--subtle)' }}>
                {c.fact.source} · {c.fact.year}
              </div>
            </motion.div>
          );
        })}
      </div>

      <SourceFooter sources={meta.sources} />
    </div>
  );
}
