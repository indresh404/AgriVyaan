import React, { useState } from 'react';
import { X } from 'lucide-react';

export interface SurveyFrame {
  src: string;
  caption: string;
}

export const SURVEY_FRAMES: SurveyFrame[] = [
  { src: '/assets/survey/full_field1.jpeg', caption: 'Whole-crop aerial pass 1 · Pratapgarh potato survey' },
  { src: '/assets/survey/full_field2.jpeg', caption: 'Whole-crop aerial pass 2 · Row uniformity & cover' },
  { src: '/assets/survey/full_field3.jpeg', caption: 'Whole-crop aerial pass 3 · Full boundary context' },
  { src: '/assets/survey/1.jpeg', caption: 'Ground close-up 1 · Canopy & leaf inspection' },
  { src: '/assets/survey/2.jpeg', caption: 'Ground close-up 2 · Lower-leaf moisture & spots' },
  { src: '/assets/survey/3.jpeg', caption: 'Ground close-up 3 · Row spacing & soil surface' },
  { src: '/assets/survey/4.jpeg', caption: 'Ground close-up 4 · Foliage colour variation' },
  { src: '/assets/survey/5.jpeg', caption: 'Ground close-up 5 · Edge-of-plot check' },
];

interface SurveyFilmstripProps {
  variant?: 'dark' | 'light';
  heightClass?: string;
  cardWidthClass?: string;
}

export const SurveyFilmstrip: React.FC<SurveyFilmstripProps> = ({
  variant = 'dark',
  heightClass = 'h-48 sm:h-56',
  cardWidthClass = 'w-72 sm:w-96',
}) => {
  const isLight = variant === 'light';
  const doubled = [...SURVEY_FRAMES, ...SURVEY_FRAMES];
  const [selected, setSelected] = useState<SurveyFrame | null>(null);

  return (
    <>
      <div
        className="pres-filmstrip-wrap relative w-full overflow-hidden rounded-2xl"
        aria-label="Continuous real survey photo reel"
      >
        <div
          className={`pointer-events-none absolute inset-y-0 left-0 w-10 z-10 ${
            isLight ? 'bg-gradient-to-r from-[#FFFFFF] to-transparent' : 'bg-gradient-to-r from-[#08120c] to-transparent'
          }`}
        />
        <div
          className={`pointer-events-none absolute inset-y-0 right-0 w-10 z-10 ${
            isLight ? 'bg-gradient-to-l from-[#FFFFFF] to-transparent' : 'bg-gradient-to-l from-[#08120c] to-transparent'
          }`}
        />

        <div className="pres-filmstrip-track flex gap-4 py-1.5">
          {doubled.map((frame, i) => (
            <figure
              key={`${frame.src}-${i}`}
              onClick={() => setSelected(frame)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') setSelected(frame);
              }}
              className={`m-0 shrink-0 ${cardWidthClass} rounded-2xl overflow-hidden border cursor-pointer transition-transform duration-300 hover:scale-[1.02] ${
                isLight
                  ? 'border-black/15 bg-[#0c140e] shadow-md'
                  : 'border-[var(--pres-border-strong)] bg-black/70 shadow-lg'
              }`}
            >
              <img
                src={frame.src}
                alt={frame.caption}
                loading="lazy"
                className={`w-full ${heightClass} object-contain bg-[#0c140e] block`}
              />
              <figcaption
                className={`px-3 py-2 text-xs truncate ${
                  isLight ? 'bg-white text-[#1E2B1D] font-semibold' : 'bg-[#0b160f] text-[var(--pres-text-muted)]'
                }`}
              >
                {frame.caption}
              </figcaption>
            </figure>
          ))}
        </div>
      </div>

      {selected && (
        <div
          className="fixed inset-0 z-[100] bg-black/90 backdrop-blur-md flex flex-col items-center justify-center p-4 sm:p-8"
          onClick={() => setSelected(null)}
        >
          <button
            type="button"
            onClick={() => setSelected(null)}
            aria-label="Close full image"
            className="absolute top-4 right-4 p-2 rounded-full bg-white/15 hover:bg-white/25 text-white"
          >
            <X className="w-5 h-5" />
          </button>
          <img
            src={selected.src}
            alt={selected.caption}
            className="max-w-full max-h-[82vh] object-contain rounded-xl shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          />
          <p className="text-sm text-white/90 mt-3 text-center m-0">{selected.caption}</p>
        </div>
      )}
    </>
  );
};
