export const MOTION = {
  easeOut: [0.22, 1, 0.36, 1] as const,
  easeExpo: [0.16, 1, 0.3, 1] as const,
  easeInOut: [0.65, 0, 0.35, 1] as const,
  animeEaseOut: 'outCubic',
  animeEaseExpo: 'outExpo',
  durationEnterMs: 520,
  durationEnterSec: 0.52,
  durationChartMs: 700,
  durationChartSec: 0.7,
  durationCountMs: 950,
  staggerMs: 75,
  staggerSec: 0.075,
} as const;

export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
