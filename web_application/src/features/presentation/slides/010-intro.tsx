import { useEffect, useRef } from 'react';
import gsap from 'gsap';
import { AnimatedNumber } from '../components/AnimatedNumber';
import { HeroField3D } from '../components/HeroField3D';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Human-verified crop check service',
    title: 'AgriVyaan',
    tagline: 'Check before you spray.',
    sub: 'Low-altitude drone scans, plain-language voice reports, and guided crop walk-throughs for smallholders.',
    s1: 'Workforce in agriculture',
    s2: 'Small & marginal holdings',
    s3: 'India potato output',
  },
  hi: {
    pill: 'मानव-सत्यापित फसल जांच सेवा',
    title: 'एग्रीव्यान',
    tagline: 'छिड़काव से पहले जांचें।',
    sub: 'छोटे किसानों के लिए ड्रोन स्कैन, सरल भाषा में आवाज़ रिपोर्ट और खेत निरीक्षण मानचित्र।',
    s1: 'कृषि में कार्यबल',
    s2: 'छोटे और सीमांत किसान',
    s3: 'भारत आलू उत्पादन',
  },
};

export const meta: SlideMeta = {
  title: 'AgriVyaan: Check before you spray',
  steps: 2,
  adSeconds: 8,
  ad: 'short',
  needs3D: true,
  sources: ['agri_workforce_share', 'census_2015_small_marginal_share', 'potato_production_india'],
  notes: 'Introduce AgriVyaan as a Drone-as-a-Service crop check before spraying. Farmers never own the drone.',
};

export default function SlideIntro({ active, step, lang, reducedMotion, t }: SlideProps) {
  const titleRef = useRef<HTMLHeadingElement>(null);
  const c = copy[lang];

  useEffect(() => {
    const el = titleRef.current;
    if (!el || !active || reducedMotion) return;
    const chars = el.querySelectorAll('.av-char');
    const ctx = gsap.context(() => {
      gsap.fromTo(
        chars,
        { opacity: 0, y: 26 },
        { opacity: 1, y: 0, duration: MOTION.durationEnter, stagger: 0.04, ease: MOTION.easeExpo }
      );
    }, el);
    return () => ctx.revert();
  }, [active, reducedMotion, lang]);

  return (
    <div className="flex flex-col h-full justify-between gap-4">
      <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center flex-1">
        <div className="md:col-span-6 flex flex-col gap-4">
          <span className="pres-pill w-fit">{c.pill}</span>
          <h1
            ref={titleRef}
            className="m-0 font-bold tracking-tight text-white"
            style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h1)' }}
          >
            {c.title.split('').map((ch, i) => (
              <span key={i} className="av-char inline-block">
                {ch === ' ' ? '\u00A0' : ch}
              </span>
            ))}
          </h1>
          <p className="text-xl md:text-2xl font-semibold text-[var(--pres-accent-warm)] m-0">
            {t(copy.en.tagline, copy.hi.tagline)}
          </p>
          <p className="text-sm md:text-base text-[var(--pres-text-muted)] m-0 max-w-lg">
            {c.sub}
          </p>

          <div className={`grid grid-cols-3 gap-3 pt-2 transition-opacity duration-500 ${step >= 0 ? 'opacity-100' : 'opacity-0'}`}>
            <div className="pres-glass p-3">
              <div className="text-2xl font-bold text-[var(--pres-accent)]">
                <AnimatedNumber value={46.1} decimals={1} suffix="%" active={active} reducedMotion={reducedMotion} />
              </div>
              <div className="text-[11px] text-[var(--pres-text-muted)]">{c.s1}</div>
            </div>
            <div className="pres-glass p-3">
              <div className="text-2xl font-bold text-[var(--pres-accent-warm)]">
                <AnimatedNumber value={86.21} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
              </div>
              <div className="text-[11px] text-[var(--pres-text-muted)]">{c.s2}</div>
            </div>
            <div className="pres-glass p-3">
              <div className="text-2xl font-bold text-white">
                <AnimatedNumber value={51.3} decimals={1} suffix=" Mt" active={active} reducedMotion={reducedMotion} />
              </div>
              <div className="text-[11px] text-[var(--pres-text-muted)]">{c.s3}</div>
            </div>
          </div>
        </div>

        <div className="md:col-span-6 h-[250px] md:h-[360px] pres-glass p-2">
          <HeroField3D active={active} reducedMotion={reducedMotion} />
        </div>
      </div>

      <SourceFooter sources={meta.sources} extraNote="3D rows are illustrative" />
    </div>
  );
}
