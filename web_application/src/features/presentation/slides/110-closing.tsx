import { SourceFooter } from '../components/SourceFooter';
import { SurveyFilmstrip } from '../components/SurveyFilmstrip';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'AgriVyaan',
    title: 'Check before you spray.',
    sub: 'Human-verified drone crop checks, plain-language voice reports, and guided walk-throughs built for India’s smallholders.',
  },
  hi: {
    pill: 'एग्रीव्यान',
    title: 'छिड़काव से पहले जांचें।',
    sub: 'छोटे किसानों के लिए मानव-सत्यापित ड्रोन जांच, सरल भाषा आवाज़ रिपोर्ट और खेत निरीक्षण मानचित्र।',
  },
};

export const meta: SlideMeta = {
  title: 'Closing',
  steps: 1,
  adSeconds: 6,
  ad: 'short',
  notes: 'Thank the audience, summarize the three services, and invite questions or KVK/FPO trial collaboration.',
};

export default function SlideClosing({ lang }: SlideProps) {
  const c = copy[lang];
  return (
    <div className="flex flex-col h-full justify-between items-center text-center gap-6">
      <div className="my-auto flex flex-col items-center gap-4 max-w-3xl">
        <span className="pres-pill">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h1)' }}>
          {c.title}
        </h2>
        <p className="text-base md:text-lg text-[var(--pres-text-muted)] m-0">{c.sub}</p>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 w-full pt-4">
          <div className="pres-glass p-4">
            <div className="text-sm font-bold text-[var(--pres-accent)]">Crop check</div>
            <div className="text-xs text-[var(--pres-text-muted)] mt-1">Aerial scan + walk-through map</div>
          </div>
          <div className="pres-glass p-4">
            <div className="text-sm font-bold text-[var(--pres-accent-warm)]">Spraying</div>
            <div className="text-xs text-[var(--pres-text-muted)] mt-1">Targeted delivery on verified zones</div>
          </div>
          <div className="pres-glass p-4">
            <div className="text-sm font-bold text-white">Check and spray</div>
            <div className="text-xs text-[var(--pres-text-muted)] mt-1">Full seasonal monitoring cycle</div>
          </div>
        </div>
      </div>

      <div className="w-full">
        <SurveyFilmstrip
          variant="dark"
          heightClass="h-36 md:h-44"
          cardWidthClass="w-64 md:w-80"
        />
      </div>

      <SourceFooter extraNote="AgriVyaan · Pratapgarh survey · All thresholds are starting values pending KVK review" />
    </div>
  );
}
