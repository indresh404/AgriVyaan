import { useState } from 'react';
import systems from '../content/existing_systems.json';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Landscape Review',
    title: 'Existing systems & the smallholder gap',
    sub: 'Reviewed from public product documentation (checked 2026-04-10).',
  },
  hi: {
    pill: 'मौजूदा प्रणालियाँ',
    title: 'मौजूदा तकनीक और छोटे किसानों के लिए अंतर',
    sub: 'सार्वजनिक उत्पाद विवरण से समीक्षित (जांच 2026-04-10)।',
  },
};

export const meta: SlideMeta = {
  title: 'Existing systems',
  steps: 2,
  adSeconds: 12,
  sources: ['namo_drone_didi_target'],
  notes: 'Show that drone scouting tools target large estates, photo apps miss whole-crop patterns, and spray drones lack pre-spray scouting.',
};

export default function SlideExistingSystems({ lang }: SlideProps) {
  const c = copy[lang];
  const categories = ['All', ...Array.from(new Set(systems.map((s) => s.category)))];
  const [cat, setCat] = useState<string>('All');
  const shown = cat === 'All' ? systems : systems.filter((s) => s.category === cat);

  return (
    <div className="flex flex-col h-full justify-between gap-3">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <span className="pres-pill info mb-1.5">{c.pill}</span>
          <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
            {c.title}
          </h2>
          <p className="text-xs text-[var(--pres-text-muted)] m-0 mt-1">{c.sub}</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {categories.map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setCat(k)}
              className={`px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                cat === k ? 'bg-[var(--pres-accent)] text-[#08120c] border-transparent' : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
              }`}
            >
              {k}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-5 gap-2.5 overflow-y-auto pr-1 flex-1 content-start">
        {shown.map((s) => (
          <div key={s.name} className="pres-glass p-3 flex flex-col justify-between gap-1.5 hover:border-[var(--pres-accent)] transition-colors">
            <div>
              <div className="text-[10px] font-semibold text-[var(--pres-accent-warm)] uppercase tracking-wide">{s.category}</div>
              <div className="text-sm font-bold text-white">{s.name}</div>
              <p className="text-[11px] text-[var(--pres-text-muted)] m-0 mt-1 leading-snug">{s.what_it_does}</p>
            </div>
            <div className="pt-1.5 border-t border-[var(--pres-border)]/60 text-[10px] text-[var(--pres-text-subtle)]">
              <strong className="text-[var(--pres-text)]">Gap:</strong> {s.gap_for_smallholders}
            </div>
          </div>
        ))}
      </div>

      <SourceFooter sources={meta.sources} extraNote="Public pages checked 2026-04-10" />
    </div>
  );
}
