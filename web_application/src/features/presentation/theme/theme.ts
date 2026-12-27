import type { PresentationTheme } from '../types';

const STORAGE_KEY = 'agrivyaan_pres_theme';

export function getInitialTheme(): PresentationTheme {
  if (typeof window === 'undefined') return 'dark';
  try {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === 'light' || saved === 'dark') {
      return saved;
    }
    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
      return 'light';
    }
  } catch {
    // ignore storage errors
  }
  return 'dark';
}

export function applyThemeAttribute(theme: PresentationTheme): void {
  if (typeof document === 'undefined') return;
  document.documentElement.setAttribute('data-pres-theme', theme);
  try {
    window.localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // ignore storage errors
  }
}

export function toggleThemeWithReveal(
  nextTheme: PresentationTheme,
  setTheme: (t: PresentationTheme) => void,
  originEl?: HTMLElement | null,
  reducedMotion = false,
): void {
  if (typeof document === 'undefined') {
    setTheme(nextTheme);
    return;
  }

  const root = document.documentElement;
  if (originEl) {
    const rect = originEl.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const maxR = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y),
    );
    root.style.setProperty('--reveal-x', `${Math.round(x)}px`);
    root.style.setProperty('--reveal-y', `${Math.round(y)}px`);
    root.style.setProperty('--reveal-r', `${Math.ceil(maxR)}px`);
  } else {
    root.style.setProperty('--reveal-x', '92%');
    root.style.setProperty('--reveal-y', '28px');
    root.style.setProperty('--reveal-r', '150vmax');
  }

  const doc = document as Document & {
    startViewTransition?: (cb: () => void) => { finished: Promise<void> };
  };

  if (!reducedMotion && typeof doc.startViewTransition === 'function') {
    doc.startViewTransition(() => {
      applyThemeAttribute(nextTheme);
      setTheme(nextTheme);
    });
    return;
  }

  applyThemeAttribute(nextTheme);
  setTheme(nextTheme);
}
