import React from 'react';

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
}

export const SurveyFilmstrip: React.FC<SurveyFilmstripProps> = ({
  variant = 'dark',
  heightClass = 'h-32 md:h-40',
}) => {
  const isLight = variant === 'light';
  const doubled = [...SURVEY_FRAMES, ...SURVEY_FRAMES];

  return (
    <div
      className="pres-filmstrip-wrap relative w-full overflow-hidden rounded-2xl"
      aria-label="Continuous real survey photo reel"
    >
      <div
        className={`pointer-events-none absolute inset-y-0 left-0 w-12 z-10 ${
          isLight ? 'bg-gradient-to-r from-[#F6F7F3] to-transparent' : 'bg-gradient-to-r from-[#08120c] to-transparent'
        }`}
      />
      <div
        className={`pointer-events-none absolute inset-y-0 right-0 w-12 z-10 ${
          isLight ? 'bg-gradient-to-l from-[#F6F7F3] to-transparent' : 'bg-gradient-to-l from-[#08120c] to-transparent'
        }`}
      />

      <div className="pres-filmstrip-track flex gap-3 py-1">
        {doubled.map((frame, i) => (
          <figure
            key={`${frame.src}-${i}`}
            className={`m-0 shrink-0 w-52 md:w-64 rounded-xl overflow-hidden border ${
              isLight
                ? 'border-black/10 bg-white shadow-sm'
                : 'border-[var(--pres-border)] bg-black/40'
            }`}
          >
            <img
              src={frame.src}
              alt={frame.caption}
              loading="lazy"
              className={`w-full ${heightClass} object-cover block`}
            />
            <figcaption
              className={`px-2.5 py-1.5 text-[11px] truncate ${
                isLight ? 'text-[#2C3E2A] font-medium' : 'text-[var(--pres-text-muted)]'
              }`}
            >
              {frame.caption}
            </figcaption>
          </figure>
        ))}
      </div>
    </div>
  );
};
