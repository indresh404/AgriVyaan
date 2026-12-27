import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { animate } from 'animejs';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { KenBurns } from '../components/KenBurns';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

const BG_MAPS = [
  {
    src: '/assets/survey/map_1.png',
    alt: 'Wide satellite map view of the surveyed agricultural area',
    label: 'Survey area overview',
  },
  {
    src: '/assets/survey/map_2.png',
    alt: 'Close-up satellite map view of the surveyed potato plot',
    label: 'Surveyed plot close-up',
  },
];

export const meta: SlideMeta = {
  title: 'AgriVyaan — Check Before You Spray',
  steps: 1,
  adSeconds: 7,
  ad: 'short',
  sources: ['census_2015_small_marginal_share', 'potato_production_india', 'cost_per_acre_est'],
  notes:
    'Open calmly. AgriVyaan is an offline-first, two-stage drone inspection prototype built for smallholder potato growers. Background alternates between the wide survey map and the close-up plot view.',
};

export default function Slide010Title({ active, reducedMotion, facts, t }: SlideProps) {
  const pathRef = useRef<SVGPathElement>(null);
  const [bgIdx, setBgIdx] = useState(0);
  const smallShare = getVerifiedFact('census_2015_small_marginal_share');
  const potatoProd = getVerifiedFact('potato_production_india');
  const estCost = facts['cost_per_acre_est'];

  useEffect(() => {
    if (!active || reducedMotion) return;
    const timer = window.setInterval(() => {
      setBgIdx((i) => (i + 1) % BG_MAPS.length);
    }, 4500);
    return () => window.clearInterval(timer);
  }, [active, reducedMotion]);

  useEffect(() => {
    if (!active || reducedMotion || !pathRef.current) return;
    const len = pathRef.current.getTotalLength();
    pathRef.current.style.strokeDasharray = `${len}`;
    pathRef.current.style.strokeDashoffset = `${len}`;
    const anim = animate(pathRef.current, {
      strokeDashoffset: [len, 0],
      duration: 1600,
      ease: MOTION.animeEaseExpo,
    });
    return () => {
      anim.pause();
    };
  }, [active, reducedMotion]);

  const currentBg = reducedMotion ? BG_MAPS[1] : BG_MAPS[bgIdx];

  return (
    <div className="pres-stage-frame" style={{ overflow: 'hidden', borderRadius: 16 }}>
      <AnimatePresence mode="sync">
        <motion.div
          key={currentBg.src}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: reducedMotion ? 0 : 1.1, ease: 'easeInOut' }}
          style={{ position: 'absolute', inset: 0, zIndex: 0 }}
        >
          <KenBurns
            src={currentBg.src}
            alt={currentBg.alt}
            active={active}
            reducedMotion={reducedMotion}
            overlay="var(--photo-scrim)"
          />
        </motion.div>
      </AnimatePresence>

      {/* Dashed drone survey path SVG + animated 2D quadcopter */}
      <svg
        viewBox="0 0 900 320"
        aria-hidden="true"
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          pointerEvents: 'none',
          opacity: 0.78,
        }}
      >
        <path
          ref={pathRef}
          d="M 80 230 C 210 90, 380 260, 520 120 S 760 210, 830 85"
          fill="none"
          stroke="var(--accent)"
          strokeWidth="2.5"
          strokeDasharray="7 6"
        />
        <g>
          {!reducedMotion && active ? (
            <animateMotion
              dur="7s"
              repeatCount="indefinite"
              rotate="auto"
              path="M 80 230 C 210 90, 380 260, 520 120 S 760 210, 830 85"
            />
          ) : null}
          <circle r="14" fill="rgba(108, 212, 130, 0.16)" stroke="var(--accent)" strokeWidth="1.2" />
          <line x1="-10" y1="-10" x2="10" y2="10" stroke="#ffffff" strokeWidth="2" strokeLinecap="round" />
          <line x1="-10" y1="10" x2="10" y2="-10" stroke="#ffffff" strokeWidth="2" strokeLinecap="round" />
          <circle cx="-10" cy="-10" r="4" fill="none" stroke="var(--accent-warm)" strokeWidth="1.5" />
          <circle cx="10" cy="10" r="4" fill="none" stroke="var(--accent-warm)" strokeWidth="1.5" />
          <circle cx="-10" cy="10" r="4" fill="none" stroke="var(--accent-warm)" strokeWidth="1.5" />
          <circle cx="10" cy="-10" r="4" fill="none" stroke="var(--accent-warm)" strokeWidth="1.5" />
          <rect x="-4" y="-4" width="8" height="8" rx="2" fill="var(--accent)" />
        </g>
      </svg>

      <div style={{ position: 'relative', zIndex: 2, display: 'flex', flexDirection: 'column', height: '100%', justifyContent: 'space-between' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
          <span className="pres-pill" style={{ background: 'var(--surface-strong)' }}>
            {t('Prototype · Offline-first Crop Inspection', 'प्रोटोटाइप · ऑफ़लाइन फसल जाँच')}
          </span>
        </div>

        <div style={{ maxWidth: 740, margin: 'auto 0' }}>
          <AnimatedHeadline
            as="h1"
            mode="letter"
            text="AgriVyaan"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'clamp(2.8rem, 6.2vw, 5.4rem)', color: '#ffffff', textShadow: '0 6px 28px rgba(0,0,0,0.45)' }}
          />
          <motion.p
            initial={{ opacity: 0, y: 12 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }}
            transition={{ duration: reducedMotion ? 0.15 : 0.5, delay: reducedMotion ? 0 : 0.35, ease: MOTION.easeExpo }}
            style={{
              margin: '12px 0 0',
              fontSize: 'clamp(1.15rem, 2.1vw, 1.85rem)',
              fontWeight: 600,
              color: '#f2f7f1',
              textShadow: '0 3px 16px rgba(0,0,0,0.5)',
            }}
          >
            {t('Check before you spray.', 'छिड़काव से पहले जाँच करें।')}
          </motion.p>
        </div>

        <div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 12, marginBottom: 10 }}>
            {smallShare && (
              <div className="pres-glass" style={{ padding: '12px 14px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                  <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Small & marginal</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ fontSize: '1.55rem', fontWeight: 700, color: 'var(--accent)' }}>
                  <CountUp value={Number(smallShare.value)} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
                </div>
              </div>
            )}
            {potatoProd && (
              <div className="pres-glass" style={{ padding: '12px 14px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                  <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>India potato output</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ fontSize: '1.55rem', fontWeight: 700, color: 'var(--text)' }}>
                  <CountUp value={Number(potatoProd.value)} decimals={1} suffix="M t" active={active} reducedMotion={reducedMotion} />
                </div>
              </div>
            )}
            {estCost && (
              <div className="pres-glass" style={{ padding: '12px 14px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                  <span style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Target service fee</span>
                  <EvidenceBadge kind="estimate" />
                </div>
                <div className="tabular-nums" style={{ fontSize: '1.55rem', fontWeight: 700, color: 'var(--warn)' }}>
                  ₹{estCost.value}/acre
                </div>
              </div>
            )}
          </div>
          <div style={{ color: 'rgba(242, 247, 241, 0.88)' }}>
            <SourceFooter sources={meta.sources} extraNote="Survey photo: Pratapgarh potato plot (EXIF stripped)" />
          </div>
        </div>
      </div>
    </div>
  );
}
