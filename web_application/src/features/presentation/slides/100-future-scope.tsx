import { Roadmap } from '../components/Roadmap';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Future Scope & Validation Ladder',
    title: 'From single-drone proof to FPO-scale trials',
  },
  hi: {
    pill: 'भविष्य की योजना',
    title: 'सिंगल-ड्रोन प्रूफ से एफपीओ स्तर के परीक्षण तक',
  },
};

export const meta: SlideMeta = {
  title: 'Future scope',
  steps: 2,
  adSeconds: 10,
  notes: 'Emphasize that swarm is simulation-only and agronomist/KVK review precedes operational deployment.',
};

export default function SlideFutureScope({ active, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];
  return (
    <div className="flex flex-col h-full justify-between gap-4">
      <div>
        <span className="pres-pill info mb-1.5">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
          {c.title}
        </h2>
      </div>

      <div className="flex-1 flex flex-col justify-center gap-4">
        <Roadmap active={active} reducedMotion={reducedMotion} />

        <div className="pres-glass p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
          <strong className="text-[var(--pres-accent)]">Validation ladder:</strong>
          <span className="text-[var(--pres-text-muted)]">1. Lab &amp; synthetic tests (Done)</span>
          <span className="text-[var(--pres-text-muted)]">→ 2. Agronomist / KVK threshold review</span>
          <span className="text-[var(--pres-text-muted)]">→ 3. Controlled plot trials</span>
          <span className="text-[var(--pres-text-muted)]">→ 4. FPO seasonal pilot</span>
        </div>
      </div>

      <SourceFooter extraNote="Swarm coordination is simulation only; rules need agronomist/KVK review" />
    </div>
  );
}
