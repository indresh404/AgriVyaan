import { motion } from 'motion/react';
import { ArrowRight, Building2, Leaf, Sprout, UserCog } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Impact and Benefits',
  steps: 2,
  adSeconds: 9,
  ad: 'full',
  sources: ['census_2015_small_marginal_share', 'census_2015_total_holdings'],
  notes:
    'Every benefit is tagged To be measured until field trials complete. No yield gain is promised.',
};

const FLOW = [
  {
    actor: 'Farmer',
    Icon: Sprout,
    how: 'Walks straight to flagged corners instead of spraying the whole crop.',
    color: 'var(--accent)',
  },
  {
    actor: 'Local Operator',
    Icon: UserCog,
    how: 'Earns per-acre service fees flying a shared drone without farmer capex.',
    color: 'var(--accent-cool)',
  },
  {
    actor: 'FPO & KVK',
    Icon: Building2,
    how: 'Reviews verified village-level patterns for timely advisory outreach.',
    color: 'var(--accent-warm)',
  },
  {
    actor: 'Environment',
    Icon: Leaf,
    how: 'Aims to cut unnecessary blanket sprays and excess irrigation.',
    color: 'var(--ok)',
  },
];

export default function Slide160Impact({ active, step, reducedMotion, t }: SlideProps) {
  const holdings = getVerifiedFact('census_2015_total_holdings');
  const smallShare = getVerifiedFact('census_2015_small_marginal_share');

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Intended Value Chain', 'प्रभाव और लाभ')}</span>
        <AnimatedHeadline
          text={t('From one scan to shared value', 'एक स्कैन से साझा लाभ')}
          highlightWord="shared"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 12, margin: '12px 0' }}>
        {FLOW.map((item, idx) => {
          const Icon = item.Icon;
          return (
            <motion.div
              key={item.actor}
              className="pres-glass"
              initial={{ opacity: 0, y: 14 }}
              animate={active && (step >= 1 || idx < 2) ? { opacity: 1, y: 0 } : { opacity: 0.35, y: 8 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.45, delay: reducedMotion ? 0 : idx * 0.08, ease: MOTION.easeExpo }}
              style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 8, borderTop: `3px solid ${item.color}` }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <Icon size={20} style={{ color: item.color }} aria-hidden="true" />
                <EvidenceBadge kind="to_measure" />
              </div>
              <strong style={{ fontSize: '1rem', display: 'flex', alignItems: 'center', gap: 6 }}>
                {item.actor}
                {idx < FLOW.length - 1 && <ArrowRight size={14} style={{ color: 'var(--subtle)' }} aria-hidden="true" />}
              </strong>
              <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--muted)' }}>{item.how}</p>
            </motion.div>
          );
        })}
      </div>

      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
        {holdings && (
          <div className="pres-glass" style={{ padding: '10px 14px', display: 'flex', alignItems: 'center', gap: 10 }}>
            <EvidenceBadge kind="sourced" label="Baseline" />
            <span style={{ fontSize: '0.84rem' }}>
              <strong className="tabular-nums">
                <CountUp value={Number(holdings.value)} decimals={2} suffix="M" active={active} reducedMotion={reducedMotion} />
              </strong>{' '}
              holdings in India ({smallShare?.value}% small & marginal)
            </span>
          </div>
        )}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="No yield gain promised; all impact metrics tagged To be measured"
      />
    </div>
  );
}
