import React, { Suspense, lazy, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Expand,
  Film,
  Grid3x3,
  HelpCircle,
  Languages,
  MessageSquareText,
  Pause,
  Play,
  Pointer,
  Repeat,
  RotateCcw,
  X,
} from 'lucide-react';
import './theme/fonts.css';
import './theme/tokens.css';
import { FACTS } from './facts';
import { getRegisteredSlides } from './registry';
import { prefersReducedMotion } from './theme/motion';
import { applyThemeAttribute, getInitialTheme, toggleThemeWithReveal } from './theme/theme';
import { AmbientBackdrop2D } from './components/AmbientBackdrop2D';
import { SlideshowReel } from './components/SlideshowReel';
import { ThemeToggle } from './components/ThemeToggle';
import type { PresentationLang, PresentationMode, PresentationTheme } from './types';

const CompareApproachesModal = lazy(() =>
  import('./components/CompareApproachesModal').then((m) => ({ default: m.CompareApproachesModal })),
);

interface PresentationShellProps {
  onExit: () => void;
  initialAutoPlay?: boolean;
  initialMode?: PresentationMode;
}

export const PresentationShell: React.FC<PresentationShellProps> = ({
  onExit,
  initialAutoPlay = false,
  initialMode = 'present',
}) => {
  const slides = useMemo(() => getRegisteredSlides(), []);

  const [theme, setTheme] = useState<PresentationTheme>(() => {
    const initial = getInitialTheme();
    applyThemeAttribute(initial);
    return initial;
  });

  const [slideIdx, setSlideIdx] = useState<number>(() => {
    if (typeof window === 'undefined') return 0;
    const h = window.location.hash.replace('#', '');
    const n = parseInt(h.split('.')[0] || '1', 10);
    if (!Number.isNaN(n) && n >= 1 && n <= slides.length) return n - 1;
    return 0;
  });

  const [step, setStep] = useState<number>(() => {
    if (typeof window === 'undefined') return 0;
    const h = window.location.hash.replace('#', '');
    const s = parseInt(h.split('.')[1] || '0', 10);
    return Number.isNaN(s) ? 0 : Math.max(0, s);
  });

  const [lang, setLang] = useState<PresentationLang>('en');
  const [notesOpen, setNotesOpen] = useState<boolean>(false);
  const [overviewOpen, setOverviewOpen] = useState<boolean>(false);
  const [helpOpen, setHelpOpen] = useState<boolean>(false);
  const [reelOpen, setReelOpen] = useState<boolean>(false);
  const [compareOpen, setCompareOpen] = useState<boolean>(false);
  const [printMode, setPrintMode] = useState<boolean>(false);
  const [laserOn, setLaserOn] = useState<boolean>(false);
  const [autoPlay, setAutoPlay] = useState<boolean>(initialAutoPlay && !prefersReducedMotion());
  const [loop, setLoop] = useState<boolean>(false);
  const [controlsVisible, setControlsVisible] = useState<boolean>(true);
  const [reducedMotion, setReducedMotion] = useState<boolean>(prefersReducedMotion);
  const [tabHidden, setTabHidden] = useState<boolean>(false);

  const rootRef = useRef<HTMLDivElement>(null);
  const laserCanvasRef = useRef<HTMLCanvasElement>(null);
  const trailRef = useRef<{ x: number; y: number; t: number }[]>([]);
  const hideTimerRef = useRef<number | null>(null);
  const touchStartRef = useRef<{ x: number; y: number } | null>(null);

  const current = slides[slideIdx];
  const maxSteps = Math.max(1, current?.meta.steps || 1);
  const clampedStep = Math.min(step, maxSteps - 1);

  useEffect(() => {
    if (!window.matchMedia) return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => {
      setReducedMotion(mq.matches);
      if (mq.matches) setAutoPlay(false);
    };
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);

  useEffect(() => {
    const onVis = () => {
      setTabHidden(document.hidden);
      if (document.hidden) setAutoPlay(false);
    };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    window.history.replaceState(
      null,
      '',
      `#${slideIdx + 1}${clampedStep > 0 ? `.${clampedStep}` : ''}`,
    );
  }, [slideIdx, clampedStep]);

  useEffect(() => {
    const onHash = () => {
      const h = window.location.hash.replace('#', '');
      const parts = h.split('.');
      const n = parseInt(parts[0] || '1', 10);
      const s = parseInt(parts[1] || '0', 10);
      if (!Number.isNaN(n) && n >= 1 && n <= slides.length) {
        setSlideIdx(n - 1);
        setStep(Number.isNaN(s) ? 0 : Math.max(0, s));
      }
    };
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, [slides.length]);

  const handleDownloadPdf = useCallback(async () => {
    setPrintMode(true);
    // Wait for React to mount all slides in .pres-print-deck, fonts, and images
    await new Promise((r) => setTimeout(r, 150));
    try {
      if (document.fonts?.ready) {
        await document.fonts.ready;
      }
      const deck = document.querySelector('.pres-print-deck');
      if (deck) {
        const imgs = Array.from(deck.querySelectorAll('img'));
        await Promise.all(
          imgs.map((img) => {
            if (img.complete) return Promise.resolve();
            return new Promise<void>((resolve) => {
              const done = () => resolve();
              img.addEventListener('load', done, { once: true });
              img.addEventListener('error', done, { once: true });
              setTimeout(done, 4000);
            });
          }),
        );
      }
      await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    } finally {
      window.print();
    }
  }, []);

  useEffect(() => {
    const onOpenCompare = () => setCompareOpen(true);
    const onDownloadPdf = () => {
      void handleDownloadPdf();
    };
    const onBeforePrint = () => setPrintMode(true);
    const onAfterPrint = () => {
      setPrintMode(false);
    };
    window.addEventListener('agrivyaan:open-compare', onOpenCompare);
    window.addEventListener('agrivyaan:download-pdf', onDownloadPdf);
    window.addEventListener('beforeprint', onBeforePrint);
    window.addEventListener('afterprint', onAfterPrint);
    return () => {
      window.removeEventListener('agrivyaan:open-compare', onOpenCompare);
      window.removeEventListener('agrivyaan:download-pdf', onDownloadPdf);
      window.removeEventListener('beforeprint', onBeforePrint);
      window.removeEventListener('afterprint', onAfterPrint);
    };
  }, [handleDownloadPdf]);

  const handleToggleTheme = useCallback(
    (btnEl?: HTMLButtonElement | null) => {
      const next: PresentationTheme = theme === 'dark' ? 'light' : 'dark';
      toggleThemeWithReveal(next, setTheme, btnEl, reducedMotion);
    },
    [theme, reducedMotion],
  );

  const goNext = useCallback(() => {
    if (clampedStep + 1 < maxSteps) {
      setStep(clampedStep + 1);
    } else if (slideIdx + 1 < slides.length) {
      setSlideIdx((i) => i + 1);
      setStep(0);
    } else if (loop && autoPlay) {
      setSlideIdx(0);
      setStep(0);
    }
  }, [clampedStep, maxSteps, slideIdx, slides.length, loop, autoPlay]);

  const goPrev = useCallback(() => {
    if (clampedStep > 0) {
      setStep(clampedStep - 1);
    } else if (slideIdx > 0) {
      const prevIdx = slideIdx - 1;
      const prevSteps = Math.max(1, slides[prevIdx]?.meta.steps || 1);
      setSlideIdx(prevIdx);
      setStep(prevSteps - 1);
    }
  }, [clampedStep, slideIdx, slides]);

  const replayDeck = useCallback(() => {
    setSlideIdx(0);
    setStep(0);
    if (!reducedMotion) setAutoPlay(true);
  }, [reducedMotion]);

  const toggleFullscreen = useCallback(() => {
    const el = rootRef.current || document.documentElement;
    if (!document.fullscreenElement) {
      el.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  // Auto-play timer
  useEffect(() => {
    if (!autoPlay || reducedMotion || tabHidden || !current || overviewOpen || helpOpen) return;
    const totalMs = Math.max(4000, (current.meta.adSeconds || 9) * 1000);
    const intervalMs = totalMs / maxSteps;
    const timer = window.setTimeout(() => {
      if (clampedStep + 1 < maxSteps) {
        setStep(clampedStep + 1);
      } else if (slideIdx + 1 < slides.length) {
        setSlideIdx((i) => i + 1);
        setStep(0);
      } else if (loop) {
        setSlideIdx(0);
        setStep(0);
      } else {
        setAutoPlay(false);
      }
    }, intervalMs);
    return () => window.clearTimeout(timer);
  }, [
    autoPlay,
    reducedMotion,
    tabHidden,
    current,
    maxSteps,
    clampedStep,
    slideIdx,
    slides.length,
    loop,
    overviewOpen,
    helpOpen,
  ]);

  // Keyboard shortcuts
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === 'ArrowRight' || e.key === 'PageDown') {
        e.preventDefault();
        goNext();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        e.preventDefault();
        goPrev();
      } else if (e.key === ' ') {
        e.preventDefault();
        if (e.shiftKey) goPrev();
        else goNext();
      } else if (e.key === 'Home') {
        e.preventDefault();
        setSlideIdx(0);
        setStep(0);
      } else if (e.key === 'End') {
        e.preventDefault();
        setSlideIdx(slides.length - 1);
        setStep(0);
      } else if (e.key === 'f' || e.key === 'F') {
        e.preventDefault();
        toggleFullscreen();
      } else if (e.key === 'n' || e.key === 'N') {
        e.preventDefault();
        setNotesOpen((v) => !v);
      } else if (e.key === 'o' || e.key === 'O') {
        e.preventDefault();
        setOverviewOpen((v) => !v);
      } else if (e.key === 'd' || e.key === 'D') {
        e.preventDefault();
        handleToggleTheme(null);
      } else if (e.key === 'l' || e.key === 'L') {
        e.preventDefault();
        setLaserOn((v) => !v);
      } else if (e.key === 't' || e.key === 'T') {
        e.preventDefault();
        setLang((l) => (l === 'en' ? 'hi' : 'en'));
      } else if (e.key === 'p' || e.key === 'P') {
        e.preventDefault();
        if (!reducedMotion) setAutoPlay((v) => !v);
      } else if (e.key === '?') {
        e.preventDefault();
        setHelpOpen((v) => !v);
      } else if (e.key === 'Escape') {
        if (reelOpen) setReelOpen(false);
        else if (overviewOpen) setOverviewOpen(false);
        else if (helpOpen) setHelpOpen(false);
        else if (notesOpen) setNotesOpen(false);
        else if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
        else onExit();
      } else if (/^[1-9]$/.test(e.key)) {
        const idx = parseInt(e.key, 10) - 1;
        if (idx < slides.length) {
          setSlideIdx(idx);
          setStep(0);
        }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [
    goNext,
    goPrev,
    slides.length,
    toggleFullscreen,
    handleToggleTheme,
    overviewOpen,
    helpOpen,
    notesOpen,
    reelOpen,
    onExit,
    reducedMotion,
  ]);

  // Auto-hide controls after 2.6s idle
  const pokeControls = useCallback(() => {
    setControlsVisible(true);
    if (hideTimerRef.current) window.clearTimeout(hideTimerRef.current);
    hideTimerRef.current = window.setTimeout(() => {
      if (!overviewOpen && !helpOpen && !notesOpen) {
        setControlsVisible(false);
      }
    }, 2600);
  }, [overviewOpen, helpOpen, notesOpen]);

  useEffect(() => {
    pokeControls();
    return () => {
      if (hideTimerRef.current) window.clearTimeout(hideTimerRef.current);
    };
  }, [pokeControls, slideIdx]);

  // Laser pointer canvas loop
  useEffect(() => {
    if (!laserOn) return;
    const canvas = laserCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const resize = () => {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    };
    resize();
    window.addEventListener('resize', resize);

    let rafId = 0;
    const draw = () => {
      const now = performance.now();
      trailRef.current = trailRef.current.filter((p) => now - p.t < 420);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const pts = trailRef.current;
      for (let i = 1; i < pts.length; i++) {
        const p0 = pts[i - 1];
        const p1 = pts[i];
        const alpha = Math.max(0, 1 - (now - p1.t) / 420);
        ctx.strokeStyle = `rgba(240, 109, 91, ${alpha * 0.78})`;
        ctx.lineWidth = 4 * alpha + 1;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.moveTo(p0.x, p0.y);
        ctx.lineTo(p1.x, p1.y);
        ctx.stroke();
      }
      if (pts.length > 0) {
        const head = pts[pts.length - 1];
        ctx.fillStyle = 'rgba(240, 109, 91, 0.96)';
        ctx.shadowColor = 'rgba(240, 109, 91, 0.9)';
        ctx.shadowBlur = 16;
        ctx.beginPath();
        ctx.arc(head.x, head.y, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.shadowBlur = 0;
      }
      rafId = requestAnimationFrame(draw);
    };
    rafId = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('resize', resize);
    };
  }, [laserOn]);

  const t = useCallback(
    (en: string, hi?: string) => (lang === 'hi' && hi ? hi : en),
    [lang],
  );

  // Only active and next slide are mounted
  const mountedIndices = useMemo(() => {
    const indices = [slideIdx];
    if (slideIdx + 1 < slides.length) indices.push(slideIdx + 1);
    return indices;
  }, [slideIdx, slides.length]);

  const progressPct = slides.length > 0 ? ((slideIdx + 1) / slides.length) * 100 : 0;

  return (
    <div
      ref={rootRef}
      className="pres-root"
      data-pres-theme={theme}
      style={{ position: 'fixed', inset: 0, zIndex: 9999 }}
      onMouseMove={(e) => {
        pokeControls();
        if (laserOn) {
          trailRef.current.push({ x: e.clientX, y: e.clientY, t: performance.now() });
        }
      }}
      onTouchStart={(e) => {
        pokeControls();
        const touch = e.touches[0];
        if (touch) touchStartRef.current = { x: touch.clientX, y: touch.clientY };
      }}
      onTouchEnd={(e) => {
        const start = touchStartRef.current;
        const touch = e.changedTouches[0];
        if (!start || !touch) return;
        const dx = touch.clientX - start.x;
        const dy = touch.clientY - start.y;
        if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.4) {
          if (dx < 0) goNext();
          else goPrev();
        }
        touchStartRef.current = null;
      }}
    >
      <div className="pres-grain" aria-hidden="true" />
      <AmbientBackdrop2D reducedMotion={reducedMotion} />

      {/* Screen reader live slide announcement */}
      <div
        aria-live="polite"
        aria-atomic="true"
        style={{
          position: 'absolute',
          width: 1,
          height: 1,
          overflow: 'hidden',
          clip: 'rect(0, 0, 0, 0)',
          whiteSpace: 'nowrap',
        }}
      >
        {current
          ? `Slide ${slideIdx + 1} of ${slides.length}: ${current.meta.title}, step ${clampedStep + 1} of ${maxSteps}`
          : ''}
      </div>

      {/* Laser pointer overlay */}
      {laserOn && (
        <canvas
          ref={laserCanvasRef}
          aria-hidden="true"
          style={{ position: 'fixed', inset: 0, pointerEvents: 'none', zIndex: 40 }}
        />
      )}

      {/* Top Bar Controls */}
      <header
        className="pres-no-print"
        style={{
          position: 'fixed',
          top: 10,
          left: 14,
          right: 14,
          zIndex: 30,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 10,
          opacity: controlsVisible ? 1 : 0,
          pointerEvents: controlsVisible ? 'auto' : 'none',
          transition: 'opacity 220ms ease',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <button
            type="button"
            onClick={onExit}
            aria-label="Exit presentation (Esc)"
            style={iconBtnStyle}
          >
            <X size={16} />
            <span className="hidden sm:inline">Exit</span>
          </button>
          <span
            className="pres-glass tabular-nums"
            style={{
              padding: '5px 11px',
              fontSize: '0.78rem',
              fontWeight: 600,
              borderRadius: 999,
            }}
          >
            {slideIdx + 1} / {slides.length}
            {maxSteps > 1 ? ` · ${clampedStep + 1}/${maxSteps}` : ''}
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={() => setReelOpen(true)}
            aria-label="Open animated highlight slideshow reel"
            title="Slideshow Highlight Reel"
            style={{
              ...iconBtnStyle,
              borderColor: 'var(--accent)',
              color: 'var(--accent)',
            }}
          >
            <Film size={15} />
            <span className="hidden sm:inline">Slideshow</span>
          </button>

          <ThemeToggle theme={theme} onToggle={(el) => handleToggleTheme(el)} />

          <button
            type="button"
            onClick={() => setLang((l) => (l === 'en' ? 'hi' : 'en'))}
            aria-label="Toggle language English or Hindi (T)"
            title="Language EN/HI (T)"
            style={iconBtnStyle}
          >
            <Languages size={15} />
            <span>{lang.toUpperCase()}</span>
          </button>

          {!reducedMotion && (
            <>
              <button
                type="button"
                onClick={() => setAutoPlay((v) => !v)}
                aria-label={autoPlay ? 'Pause auto-play (P)' : 'Start auto-play (P)'}
                title={autoPlay ? 'Pause auto-play (P)' : 'Auto-play (P)'}
                style={{
                  ...iconBtnStyle,
                  borderColor: autoPlay ? 'var(--accent)' : 'var(--border)',
                  color: autoPlay ? 'var(--accent)' : 'var(--text)',
                }}
              >
                {autoPlay ? <Pause size={15} /> : <Play size={15} />}
                <span className="hidden md:inline">{autoPlay ? 'Pause' : 'Auto'}</span>
              </button>
              <button
                type="button"
                onClick={replayDeck}
                aria-label="Replay from start"
                title="Replay from start"
                style={iconBtnStyle}
              >
                <RotateCcw size={15} />
              </button>
              <button
                type="button"
                onClick={() => setLoop((v) => !v)}
                aria-label="Toggle loop"
                title="Loop auto-play"
                style={{
                  ...iconBtnStyle,
                  borderColor: loop ? 'var(--accent)' : 'var(--border)',
                  color: loop ? 'var(--accent)' : 'var(--text)',
                }}
              >
                <Repeat size={15} />
              </button>
            </>
          )}

          <button
            type="button"
            onClick={() => setLaserOn((v) => !v)}
            aria-label="Toggle laser pointer (L)"
            title="Laser pointer (L)"
            style={{
              ...iconBtnStyle,
              borderColor: laserOn ? 'var(--bad)' : 'var(--border)',
              color: laserOn ? 'var(--bad)' : 'var(--text)',
            }}
          >
            <Pointer size={15} />
          </button>

          <button
            type="button"
            onClick={() => setNotesOpen((v) => !v)}
            aria-label="Toggle speaker notes (N)"
            title="Speaker notes (N)"
            style={{
              ...iconBtnStyle,
              borderColor: notesOpen ? 'var(--accent)' : 'var(--border)',
            }}
          >
            <MessageSquareText size={15} />
          </button>

          <button
            type="button"
            onClick={() => setOverviewOpen((v) => !v)}
            aria-label="Toggle slide overview (O)"
            title="Overview grid (O)"
            style={iconBtnStyle}
          >
            <Grid3x3 size={15} />
          </button>

          <button
            type="button"
            onClick={toggleFullscreen}
            aria-label="Toggle fullscreen (F)"
            title="Fullscreen (F)"
            style={iconBtnStyle}
          >
            <Expand size={15} />
          </button>

          <button
            type="button"
            onClick={() => setHelpOpen((v) => !v)}
            aria-label="Keyboard shortcuts (?)"
            title="Shortcuts (?)"
            style={iconBtnStyle}
          >
            <HelpCircle size={15} />
          </button>
        </div>
      </header>

      {/* Active + Preloaded Next Slide */}
      <main
        className="pres-screen-main"
        style={{
          position: 'relative',
          width: '100%',
          height: '100%',
          display: 'grid',
          placeItems: 'center',
        }}
      >
        {mountedIndices.map((idx) => {
          const item = slides[idx];
          if (!item) return null;
          const isActive = idx === slideIdx;
          const SlideComp = item.Component;
          return (
            <section
              key={item.id}
              aria-hidden={!isActive}
              style={{
                position: 'absolute',
                inset: 0,
                display: 'grid',
                placeItems: 'center',
                opacity: isActive ? 1 : 0,
                pointerEvents: isActive ? 'auto' : 'none',
                visibility: isActive ? 'visible' : 'hidden',
                transition: reducedMotion ? 'none' : 'opacity 280ms ease',
              }}
            >
              <Suspense
                fallback={
                  <div style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>
                    Loading slide…
                  </div>
                }
              >
                <SlideComp
                  active={isActive}
                  step={isActive ? clampedStep : 0}
                  mode={initialMode}
                  lang={lang}
                  theme={theme}
                  facts={FACTS}
                  reducedMotion={reducedMotion}
                  t={t}
                />
              </Suspense>
            </section>
          );
        })}
      </main>

      {/* Bottom Navigation & Progress Bar */}
      <nav
        className="pres-no-print"
        aria-label="Slide navigation"
        style={{
          position: 'fixed',
          bottom: 0,
          left: 0,
          right: 0,
          zIndex: 30,
          padding: '10px 18px 12px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          opacity: controlsVisible ? 1 : 0,
          pointerEvents: controlsVisible ? 'auto' : 'none',
          transition: 'opacity 220ms ease',
        }}
      >
        <button
          type="button"
          onClick={goPrev}
          disabled={slideIdx === 0 && clampedStep === 0}
          aria-label="Previous step or slide"
          style={{
            ...iconBtnStyle,
            opacity: slideIdx === 0 && clampedStep === 0 ? 0.35 : 1,
          }}
        >
          <ChevronLeft size={16} />
          <span className="hidden sm:inline">Prev</span>
        </button>

        <div
          style={{
            flex: 1,
            maxWidth: 480,
            height: 5,
            borderRadius: 999,
            background: 'var(--border)',
            overflow: 'hidden',
          }}
          role="progressbar"
          aria-valuenow={slideIdx + 1}
          aria-valuemin={1}
          aria-valuemax={slides.length}
          aria-label="Presentation progress"
        >
          <div
            style={{
              width: `${progressPct}%`,
              height: '100%',
              background: 'var(--accent)',
              transition: reducedMotion ? 'none' : 'width 280ms cubic-bezier(0.22, 1, 0.36, 1)',
            }}
          />
        </div>

        <button
          type="button"
          onClick={goNext}
          disabled={slideIdx === slides.length - 1 && clampedStep + 1 >= maxSteps && !loop}
          aria-label="Next step or slide"
          style={{
            ...iconBtnStyle,
            opacity: slideIdx === slides.length - 1 && clampedStep + 1 >= maxSteps && !loop ? 0.35 : 1,
          }}
        >
          <span className="hidden sm:inline">Next</span>
          <ChevronRight size={16} />
        </button>
      </nav>

      {/* Speaker Notes Drawer */}
      {notesOpen && current && (
        <aside
          className="pres-glass pres-no-print"
          aria-label="Speaker notes"
          style={{
            position: 'fixed',
            right: 16,
            bottom: 58,
            width: 'min(420px, calc(100vw - 32px))',
            maxHeight: '42vh',
            overflowY: 'auto',
            padding: 16,
            zIndex: 35,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
            <strong style={{ fontSize: '0.86rem', color: 'var(--accent)' }}>
              Notes — {current.meta.title}
            </strong>
            <button type="button" onClick={() => setNotesOpen(false)} aria-label="Close notes" style={iconBtnStyle}>
              <X size={14} />
            </button>
          </div>
          <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--text)', lineHeight: 1.55 }}>
            {current.meta.notes}
          </p>
        </aside>
      )}

      {/* Overview Grid */}
      {overviewOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Slide overview"
          className="pres-no-print"
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 50,
            background: 'color-mix(in srgb, var(--bg) 92%, transparent)',
            backdropFilter: 'blur(14px)',
            padding: 24,
            overflowY: 'auto',
          }}
        >
          <div style={{ maxWidth: 1120, margin: '0 auto' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18 }}>
              <h2 className="pres-display" style={{ margin: 0, fontSize: '1.35rem' }}>
                All Slides ({slides.length})
              </h2>
              <button type="button" onClick={() => setOverviewOpen(false)} aria-label="Close overview" style={iconBtnStyle}>
                <X size={16} /> Close
              </button>
            </div>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(210px, 1fr))',
                gap: 12,
              }}
            >
              {slides.map((s, idx) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => {
                    setSlideIdx(idx);
                    setStep(0);
                    setOverviewOpen(false);
                  }}
                  className="pres-glass"
                  style={{
                    textAlign: 'left',
                    padding: 14,
                    cursor: 'pointer',
                    borderColor: idx === slideIdx ? 'var(--accent)' : 'var(--border)',
                    background: idx === slideIdx ? 'var(--surface-strong)' : 'var(--surface)',
                    color: 'var(--text)',
                  }}
                >
                  <div className="tabular-nums" style={{ fontSize: '0.74rem', color: 'var(--accent)', fontWeight: 700 }}>
                    {String(idx + 1).padStart(2, '0')} · {s.id}
                  </div>
                  <div style={{ fontWeight: 600, fontSize: '0.92rem', marginTop: 4 }}>
                    {s.meta.title}
                  </div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--subtle)', marginTop: 6 }}>
                    {s.meta.steps} {s.meta.steps === 1 ? 'step' : 'steps'}
                  </div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Help Modal */}
      {helpOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Keyboard shortcuts"
          className="pres-no-print"
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 55,
            background: 'rgba(0, 0, 0, 0.55)',
            display: 'grid',
            placeItems: 'center',
            padding: 16,
          }}
          onClick={() => setHelpOpen(false)}
        >
          <div
            className="pres-glass"
            style={{ width: 'min(480px, 100%)', padding: 22 }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
              <h2 className="pres-display" style={{ margin: 0, fontSize: '1.15rem' }}>
                Presentation Controls
              </h2>
              <button type="button" onClick={() => setHelpOpen(false)} aria-label="Close help" style={iconBtnStyle}>
                <X size={15} />
              </button>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'auto 1fr', gap: '8px 16px', fontSize: '0.84rem' }}>
              <kbd style={kbdStyle}>→ / Space</kbd><span>Next step or slide</span>
              <kbd style={kbdStyle}>← / Shift+Space</kbd><span>Previous step or slide</span>
              <kbd style={kbdStyle}>Home / End</kbd><span>First or last slide</span>
              <kbd style={kbdStyle}>1–9</kbd><span>Jump to slide 1–9</span>
              <kbd style={kbdStyle}>D</kbd><span>Toggle light / dark theme</span>
              <kbd style={kbdStyle}>T</kbd><span>Toggle English / Hindi</span>
              <kbd style={kbdStyle}>P</kbd><span>Play / pause auto-play</span>
              <kbd style={kbdStyle}>N</kbd><span>Speaker notes</span>
              <kbd style={kbdStyle}>O</kbd><span>Overview grid</span>
              <kbd style={kbdStyle}>L</kbd><span>Laser pointer</span>
              <kbd style={kbdStyle}>F</kbd><span>Fullscreen</span>
              <kbd style={kbdStyle}>Esc</kbd><span>Close overlay or exit</span>
            </div>
          </div>
        </div>
      )}

      {/* Animated Highlight Reel Overlay */}
      {reelOpen && (
        <SlideshowReel onClose={() => setReelOpen(false)} reducedMotion={reducedMotion} />
      )}

      {/* Interactive Compare Farming Approaches Simulation Modal */}
      {compareOpen && (
        <Suspense fallback={null}>
          <CompareApproachesModal onClose={() => setCompareOpen(false)} reducedMotion={reducedMotion} />
        </Suspense>
      )}

      {/* Print-All-Slides Deck (1 slide = 1 16:9 landscape PDF page) */}
      {printMode && (
        <div className="pres-print-deck" aria-hidden="true">
          {slides.map((item) => {
            const SlideComp = item.Component;
            const finalStep = Math.max(0, (item.meta.steps || 1) - 1);
            return (
              <div key={`print-${item.id}`} className="pres-print-page">
                <SlideComp
                  active={true}
                  step={finalStep}
                  mode={initialMode}
                  lang={lang}
                  theme={theme}
                  facts={FACTS}
                  reducedMotion={true}
                  t={t}
                />
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

const iconBtnStyle: React.CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: 5,
  padding: '6px 10px',
  borderRadius: 999,
  border: '1px solid var(--border)',
  background: 'var(--surface-strong)',
  color: 'var(--text)',
  cursor: 'pointer',
  fontSize: '0.78rem',
  fontWeight: 600,
};

const kbdStyle: React.CSSProperties = {
  padding: '2px 8px',
  borderRadius: 6,
  border: '1px solid var(--border-strong)',
  background: 'var(--bg-elevated)',
  fontSize: '0.76rem',
  fontFamily: 'monospace',
  color: 'var(--accent)',
};
