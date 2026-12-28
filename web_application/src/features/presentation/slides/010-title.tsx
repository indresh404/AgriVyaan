import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { animate } from 'animejs';
import { ArrowRight, Code2, ExternalLink, FileText, Film, Globe, Layers } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { KenBurns } from '../components/KenBurns';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

const BG_SCENES = [
  {
    src: '/presentation/survey/full_crop-1280.webp',
    alt: 'Aerial view of the surveyed potato crop plot in Pratapgarh',
    caption: '0.16-acre potato crop · Pratapgarh, UP',
  },
  {
    src: '/presentation/assets/map_1.webp',
    alt: 'Wide satellite map view of the surveyed agricultural area',
    caption: 'Survey area overview · Satellite context',
  },
  {
    src: '/assets/survey/full_field1.jpeg',
    alt: 'Ground-level view across the surveyed potato crop rows',
    caption: 'Field rows · Ground-truth survey capture',
  },
  {
    src: '/presentation/assets/map_2.webp',
    alt: 'Close-up satellite map view of the surveyed potato plot',
    caption: 'Plot boundary · Targeted inspection zone',
  },
  {
    src: '/presentation/survey/closeup_3-1280.webp',
    alt: 'Close-up inspection photograph of potato leaves in the surveyed plot',
    caption: 'Stage 2 close-up · Leaf-level evidence',
  },
] as const;

const PROJECT_LINKS = [
  { label: 'Website', url: 'https://agri-vyaan.vercel.app/about', Icon: Globe },
  { label: 'GitHub', url: 'https://github.com/indresh404/AgriVyaan', Icon: Code2 },
  { label: 'Architecture', url: 'https://app.eraser.io/workspace/FQgFgOph6NLvyP2EZMXd', Icon: Layers },
  { label: 'Video', url: 'https://www.youtube.com/watch?v=at0Fu8fcm9g', Icon: Film },
  { label: 'Reports', url: 'https://drive.google.com/drive/u/3/folders/14dY3xK73vRKuKdXNM2naxPbPctHVnJ3L', Icon: FileText },
] as const;

export const meta: SlideMeta = {
  title: 'AgriVyaan — Detect → Verify → Act',
  steps: 1,
  adSeconds: 8,
  ad: 'short',
  sources: ['census_2015_small_marginal_share', 'potato_production_india', 'cost_per_acre_est'],
  notes:
    'Documentary opening for AgriVyaan by Team Bharat Builders. Affordable, targeted drone-assisted crop scouting and decision-support for small and marginal farmers: Detect -> Verify -> Act.',
};

export default function Slide010Title({ active, reducedMotion, facts, t }: SlideProps) {
  const pathRef = useRef<SVGPathElement>(null);
  const [bgIdx, setBgIdx] = useState(0);
  const smallShare = getVerifiedFact('census_2015_small_marginal_share');
  const potatoProd = getVerifiedFact('potato_production_india');
  const estCost = facts['cost_per_acre_est'];

  // Cycle documentary background scenes every 4.2s
  useEffect(() => {
    if (!active || reducedMotion) return;
    const timer = window.setInterval(() => {
      setBgIdx((i) => (i + 1) % BG_SCENES.length);
    }, 4200);
    return () => window.clearInterval(timer);
  }, [active, reducedMotion]);

  // Preload next background image smoothly
  useEffect(() => {
    if (!active || typeof window === 'undefined') return;
    const nextScene = BG_SCENES[(bgIdx + 1) % BG_SCENES.length];
    const img = new Image();
    img.src = nextScene.src;
  }, [active, bgIdx]);

  // Subtle drone survey path animation
  useEffect(() => {
    if (!active || reducedMotion || !pathRef.current) return;
    const len = pathRef.current.getTotalLength();
    pathRef.current.style.strokeDasharray = `${len}`;
    pathRef.current.style.strokeDashoffset = `${len}`;
    const anim = animate(pathRef.current, {
      strokeDashoffset: [len, 0],
      duration: 1800,
      ease: MOTION.animeEaseExpo,
    });
    return () => {
      anim.pause();
    };
  }, [active, reducedMotion]);

  const currentBg = reducedMotion ? BG_SCENES[0] : BG_SCENES[bgIdx];

  return (
    <div className="pres-stage-frame" style={{ overflow: 'hidden', borderRadius: 16 }}>
      {/* Full-screen documentary photographic background slideshow */}
      <AnimatePresence mode="sync">
        <motion.div
          key={currentBg.src}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: reducedMotion ? 0 : 1.15, ease: 'easeInOut' }}
          style={{ position: 'absolute', inset: 0, zIndex: 0 }}
        >
          <KenBurns
            src={currentBg.src}
            alt={currentBg.alt}
            active={active}
            reducedMotion={reducedMotion}
            overlay="linear-gradient(180deg, rgba(6, 15, 9, 0.72) 0%, rgba(6, 15, 9, 0.44) 42%, rgba(6, 15, 9, 0.88) 100%)"
          />
        </motion.div>
      </AnimatePresence>

      {/* Subtle drone survey path SVG */}
      <svg
        viewBox="0 0 900 320"
        aria-hidden="true"
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          pointerEvents: 'none',
          opacity: 0.45,
          zIndex: 1,
        }}
      >
        <path
          ref={pathRef}
          d="M 80 230 C 210 90, 380 260, 520 120 S 760 210, 830 85"
          fill="none"
          stroke="#6cd482"
          strokeWidth="2"
          strokeDasharray="6 6"
        />
        <g>
          {!reducedMotion && active ? (
            <animateMotion
              dur="8s"
              repeatCount="indefinite"
              rotate="auto"
              path="M 80 230 C 210 90, 380 260, 520 120 S 760 210, 830 85"
            />
          ) : null}
          <circle r="12" fill="rgba(108, 212, 130, 0.16)" stroke="#6cd482" strokeWidth="1.2" />
          <line x1="-8" y1="-8" x2="8" y2="8" stroke="#ffffff" strokeWidth="1.8" strokeLinecap="round" />
          <line x1="-8" y1="8" x2="8" y2="-8" stroke="#ffffff" strokeWidth="1.8" strokeLinecap="round" />
          <rect x="-3.5" y="-3.5" width="7" height="7" rx="1.5" fill="#6cd482" />
        </g>
      </svg>

      {/* Foreground Documentary Typography & Info */}
      <div
        style={{
          position: 'relative',
          zIndex: 2,
          display: 'flex',
          flexDirection: 'column',
          height: '100%',
          justifyContent: 'space-between',
          gap: 10,
        }}
      >
        {/* Top eyebrow + scene indicator */}
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
          <span
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 8,
              padding: '5px 12px',
              borderRadius: 999,
              fontSize: '0.72rem',
              fontWeight: 700,
              letterSpacing: '0.1em',
              textTransform: 'uppercase',
              background: 'rgba(10, 24, 15, 0.72)',
              border: '1px solid rgba(108, 212, 130, 0.35)',
              color: '#9ce6ab',
              backdropFilter: 'blur(8px)',
            }}
          >
            Team Bharat Builders · Offline-First Crop Scouting
          </span>

          <span
            style={{
              fontSize: '0.72rem',
              fontWeight: 600,
              color: 'rgba(242, 247, 241, 0.85)',
              background: 'rgba(10, 24, 15, 0.62)',
              padding: '4px 10px',
              borderRadius: 999,
              border: '1px solid rgba(255,255,255,0.14)',
              backdropFilter: 'blur(6px)',
            }}
          >
            {currentBg.caption}
          </span>
        </div>

        {/* Center Hero Block */}
        <div style={{ maxWidth: 820, margin: 'auto 0' }}>
          <div
            style={{
              fontSize: '0.78rem',
              fontWeight: 700,
              letterSpacing: '0.18em',
              textTransform: 'uppercase',
              color: '#6cd482',
              marginBottom: 6,
            }}
          >
            {t('Detect → Verify → Act', 'पहचान → सत्यापन → कार्रवाई')}
          </div>

          <AnimatedHeadline
            as="h1"
            mode="letter"
            text="AGRIVYAAN"
            active={active}
            reducedMotion={reducedMotion}
            style={{
              fontSize: 'clamp(2.6rem, 5.8vw, 5.1rem)',
              color: '#ffffff',
              letterSpacing: '0.04em',
              lineHeight: 1.02,
              textShadow: '0 8px 32px rgba(0,0,0,0.55)',
            }}
          />

          <div
            style={{
              width: 72,
              height: 2,
              background: 'linear-gradient(90deg, #6cd482, rgba(240, 179, 66, 0.8))',
              margin: '12px 0',
              borderRadius: 2,
            }}
          />

          <motion.p
            initial={{ opacity: 0, y: 10 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 10 }}
            transition={{ duration: reducedMotion ? 0.1 : 0.45, delay: reducedMotion ? 0 : 0.25, ease: MOTION.easeExpo }}
            style={{
              margin: 0,
              fontSize: 'clamp(1.05rem, 1.85vw, 1.55rem)',
              fontWeight: 600,
              color: '#f2f7f1',
              textShadow: '0 2px 14px rgba(0,0,0,0.55)',
            }}
          >
            {t(
              'Affordable, Targeted Crop Intelligence for Smallholder Farmers',
              'छोटे किसानों के लिए सुलभ, लक्षित फसल बुद्धिमत्ता',
            )}
          </motion.p>

          <motion.p
            initial={{ opacity: 0, y: 8 }}
            animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }}
            transition={{ duration: reducedMotion ? 0.1 : 0.45, delay: reducedMotion ? 0 : 0.38, ease: MOTION.easeExpo }}
            style={{
              margin: '6px 0 0',
              fontSize: 'clamp(0.84rem, 1.1vw, 1.02rem)',
              color: 'rgba(226, 238, 228, 0.88)',
              maxWidth: 660,
              lineHeight: 1.45,
            }}
          >
            A drone-assisted crop scouting and decision-support platform: identify unusual crop areas,
            prioritise inspection, capture close-up evidence, and support human verification before any action.
          </motion.p>

          {/* Verified Project Links */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7, marginTop: 14 }}>
            {PROJECT_LINKS.map(({ label, url, Icon }) => (
              <a
                key={label}
                href={url}
                target="_blank"
                rel="noreferrer"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 5,
                  padding: '5px 11px',
                  borderRadius: 999,
                  background: 'rgba(12, 27, 17, 0.72)',
                  border: '1px solid rgba(140, 212, 160, 0.28)',
                  color: '#f2f7f1',
                  textDecoration: 'none',
                  fontSize: '0.73rem',
                  fontWeight: 600,
                  backdropFilter: 'blur(8px)',
                }}
              >
                <Icon size={12} color="#6cd482" />
                <span>{label}</span>
                <ExternalLink size={10} color="rgba(242,247,241,0.65)" />
              </a>
            ))}
          </div>
        </div>

        {/* Bottom Stats + Continue Indicator + Footer */}
        <div>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
              gap: 10,
              marginBottom: 8,
            }}
          >
            {smallShare && (
              <div
                style={{
                  padding: '10px 14px',
                  borderRadius: 12,
                  background: 'rgba(11, 24, 16, 0.76)',
                  border: '1px solid rgba(140, 212, 160, 0.22)',
                  backdropFilter: 'blur(10px)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 2 }}>
                  <span style={{ fontSize: '0.7rem', color: '#b7cbb9' }}>Small &amp; marginal holdings</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ fontSize: '1.45rem', fontWeight: 700, color: '#6cd482' }}>
                  <CountUp value={Number(smallShare.value)} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
                </div>
              </div>
            )}
            {potatoProd && (
              <div
                style={{
                  padding: '10px 14px',
                  borderRadius: 12,
                  background: 'rgba(11, 24, 16, 0.76)',
                  border: '1px solid rgba(140, 212, 160, 0.22)',
                  backdropFilter: 'blur(10px)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 2 }}>
                  <span style={{ fontSize: '0.7rem', color: '#b7cbb9' }}>India potato output</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ fontSize: '1.45rem', fontWeight: 700, color: '#f2f7f1' }}>
                  <CountUp value={Number(potatoProd.value)} decimals={1} suffix="M t" active={active} reducedMotion={reducedMotion} />
                </div>
              </div>
            )}
            {estCost && (
              <div
                style={{
                  padding: '10px 14px',
                  borderRadius: 12,
                  background: 'rgba(11, 24, 16, 0.76)',
                  border: '1px solid rgba(140, 212, 160, 0.22)',
                  backdropFilter: 'blur(10px)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 2 }}>
                  <span style={{ fontSize: '0.7rem', color: '#b7cbb9' }}>Target service fee</span>
                  <EvidenceBadge kind="estimate" />
                </div>
                <div className="tabular-nums" style={{ fontSize: '1.45rem', fontWeight: 700, color: '#f0b342' }}>
                  ₹{estCost.value}/acre
                </div>
              </div>
            )}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, color: 'rgba(242, 247, 241, 0.85)' }}>
            <div style={{ flex: 1, minWidth: 0 }}>
              <SourceFooter sources={meta.sources} extraNote="Team Bharat Builders · Survey: Pratapgarh potato plot (EXIF stripped)" />
            </div>
            <span
              className="pres-no-print"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                fontSize: '0.72rem',
                fontWeight: 600,
                color: '#9ce6ab',
                flexShrink: 0,
              }}
            >
              Continue <ArrowRight size={13} />
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
