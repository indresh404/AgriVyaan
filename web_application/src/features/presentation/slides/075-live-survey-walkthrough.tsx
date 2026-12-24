import { LiveMap } from '../components/LiveMap';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Interactive Walk-Through',
    title: 'Guided crop check on the real survey map',
  },
  hi: {
    pill: 'इंटरैक्टिव मानचित्र',
    title: 'वास्तविक सर्वेक्षण मानचित्र पर खेत निरीक्षण मार्गदर्शन',
  },
};

export const meta: SlideMeta = {
  title: 'Live survey walk-through',
  steps: 2,
  adSeconds: 14,
  needs3D: true,
  notes: 'Move cursor over the crop to guide the phone arrow to a target; click on arrival to mark done.',
};

export default function SlideLiveWalkthrough({ active, mode, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];
  return (
    <div className="flex flex-col h-full justify-between gap-2.5">
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div>
          <span className="pres-pill mb-1">{c.pill}</span>
          <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
            {c.title}
          </h2>
        </div>
        <span className="text-xs text-[var(--pres-text-muted)]">
          {mode === 'ad' ? 'Scripted walk-through' : 'Move pointer over map · click on arrival'}
        </span>
      </div>

      <div className="flex-1 min-h-0">
        <LiveMap active={active} mode={mode} reducedMotion={reducedMotion} />
      </div>

      <SourceFooter extraNote="Local metre frame · approximate area" />
    </div>
  );
}
