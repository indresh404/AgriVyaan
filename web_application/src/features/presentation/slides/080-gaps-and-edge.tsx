import { ComparisonMatrix } from '../components/ComparisonMatrix';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Differentiation',
    title: 'What we did not find combined elsewhere',
    sub: 'Public documentation check (2026-04-10). Unknown cells are shown as dashes, never guessed.',
  },
  hi: {
    pill: 'तुलनात्मक विश्लेषण',
    title: 'अन्य प्रणालियों में हमें क्या एक साथ नहीं मिला',
    sub: 'सार्वजनिक दस्तावेज़ जांच (2026-04-10)। अज्ञात जानकारी डैश (—) से दर्शाई गई है।',
  },
};

export const meta: SlideMeta = {
  title: 'What others lack and what we have',
  steps: 2,
  adSeconds: 12,
  notes: 'Never claim "nobody does this"; state "what we did not find combined elsewhere" with verified dates.',
};

export default function SlideGapsAndEdge({ active, step, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];
  return (
    <div className="flex flex-col h-full justify-between gap-3">
      <div>
        <span className="pres-pill mb-1.5">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
          {c.title}
        </h2>
        <p className="text-xs text-[var(--pres-text-muted)] m-0 mt-1">{c.sub}</p>
      </div>

      <div className="flex-1 flex flex-col justify-center">
        <ComparisonMatrix active={active} step={step} reducedMotion={reducedMotion} />
      </div>

      <SourceFooter extraNote="Verified against public docs on 2026-04-10" />
    </div>
  );
}
