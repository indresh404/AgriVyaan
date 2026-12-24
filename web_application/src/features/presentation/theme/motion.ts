export const MOTION = {
  easeOut: 'power3.out',
  easeExpo: 'expo.out',
  easeInOut: 'power2.inOut',
  durationEnter: 0.62,
  durationChart: 0.85,
  durationCount: 1.2,
  staggerMs: 75,
  staggerSec: 0.075,
} as const;

export function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
