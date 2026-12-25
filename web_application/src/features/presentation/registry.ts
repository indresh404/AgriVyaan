import type { ComponentType } from 'react';
import type { RegisteredSlide, SlideMeta, SlideProps } from './types';

interface SlideModule {
  meta: SlideMeta;
  default: ComponentType<SlideProps>;
}

const slideModules = import.meta.glob<SlideModule>('./slides/*.tsx', { eager: true });

export function getRegisteredSlides(): RegisteredSlide[] {
  const entries = Object.entries(slideModules)
    .map(([path, mod]) => {
      const filename = path.split('/').pop() || path;
      return { path, filename, mod };
    })
    .filter(({ filename, mod }) => {
      if (filename.startsWith('_')) return false;
      if (!mod?.meta || mod.meta.enabled === false) return false;
      return true;
    })
    .sort((a, b) => a.filename.localeCompare(b.filename));

  return entries.map(({ filename, mod }) => ({
    id: filename.replace(/\.(tsx|jsx)$/, ''),
    filename,
    meta: mod.meta,
    Component: mod.default,
  }));
}
