import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Expand,
  Grid3x3,
  HelpCircle,
  Languages,
  MessageSquareText,
  Pointer,
  X,
} from 'lucide-react';
import './theme/fonts.css';
import './theme/tokens.css';
import { FACTS } from './facts';
import { getRegisteredSlides } from './registry';
import { prefersReducedMotion } from './theme/motion';
import type { PresentationLang } from './types';

interface PresentationShellProps {
  onExit: () => void;
}

export const PresentationShell: React.FC<PresentationShellProps> = ({ onExit }) => {
  const slides = useMemo(() => getRegisteredSlides(), []);
  const [slideIdx, setSlideIdx] = useState<number>(() => {
    const h = window.location.hash.replace('#', '');
    const n = parseInt(h.split('.')[0] || '1', 10);
    if (!Number.isNaN(n) && n >= 1 && n <= slides.length) return n - 1;
    return 0;
  });
  const [step, setStep] = useState<number>(() => {
    const h = window.location.hash.replace('#', '');
    const s = parseInt(h.split('.')[1] || '0', 10);
    return Number.isNaN(s) ? 0 : Math.max(0, s);
  });
  const [lang, setLang] = useState<PresentationLang>('en');
  const [notesOpen, setNotesOpen] = useState<boolean>(false);
  const [overviewOpen, setOverviewOpen] = useState<boolean>(false);
  const [helpOpen, setHelpOpen] = useState<boolean>(false);
  const [laserOn, setLaserOn] = useState<boolean>(false);
  const [controlsVisible, setControlsVisible] = useState<boolean>(true);
  const [reducedMotion, setReducedMotion] = useState<boolean>(prefersReducedMotion);

  const rootRef = useRef<HTMLDivElement>(null);
  const laserCanvasRef = useRef<HTMLCanvasElement>(null);
  const trailRef = useRef<{ x: number; y: number; t: number }[]>([]);
  const hideTimerRef = useRef<number | null>(null);
  const touchStartRef = useRef<{ x: number; y: number } | null>(null);

  const current = slides[slideIdx];
  const maxSteps = Math.max(1, current?.meta.steps || 1);

  useEffect(() => {
    if (!window.matchMedia) return;
    const mq = window.matchMedia('(prefers-reduced-motion: reduce)');
    const onChange = () => setReducedMotion(mq.matches);
    mq.addEventListener?.('change', onChange);
    return () => mq.removeEventListener?.('change', onChange);
  }, []);

  useEffect(() => {
    window.history.replaceState(null, '', `#${slideIdx + 1}${step > 0 ? `.${step}` : ''}`);
  }, [slideIdx, step]);

  const goNext = useCallback(() => {
    if (step + 1 < maxSteps) {
      setStep((s) => s + 1);
    } else if (slideIdx + 1 < slides.length) {
      setSlideIdx((i) => i + 1);
      setStep(0);
    }
  }, [step, maxSteps, slideIdx, slides.length]);

  const goPrev = useCallback(() => {
    if (step > 0) {
      setStep((s) => s - 1);
    } else if (slideIdx > 0) {
      const prevSteps = Math.max(1, slides[slideIdx - 1]?.meta.steps || 1);
      setSlideIdx((i) => i - 1);
      setStep(prevSteps - 1);
    }
  }, [step, slideIdx, slides]);

  const toggleFullscreen = useCallback(() => {
    const el = rootRef.current || document.documentElement;
    if (!document.fullscreenElement) {
      el.requestFullscreen?.().catch(() => {});
    } else {
      document.exitFullscreen?.().catch(() => {});
    }
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return;
      if (e.key === 'ArrowRight' || e.key === 'PageDown') { e.preventDefault(); goNext(); }
      else if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); goPrev(); }
      else if (e.key === ' ') { e.preventDefault(); if (e.shiftKey) goPrev(); else goNext(); }
      else if (e.key === 'Home') { e.preventDefault(); setSlideIdx(0); setStep(0); }
      else if (e.key === 'End') { e.preventDefault(); setSlideIdx(slides.length - 1); setStep(0); }
      else if (e.key === 'f' || e.key === 'F') { e.preventDefault(); toggleFullscreen(); }
      else if (e.key === 'n' || e.key === 'N') { e.preventDefault(); setNotesOpen((v) => !v); }
      else if (e.key === 'o' || e.key === 'O') { e.preventDefault(); setOverviewOpen((v) => !v); }
      else if (e.key === 'l' || e.key === 'L') { e.preventDefault(); setLaserOn((v) => !v); }
      else if (e.key === 't' || e.key === 'T') { e.preventDefault(); setLang((l) => (l === 'en' ? 'hi' : 'en')); }
      else if (e.key === '?') { e.preventDefault(); setHelpOpen((v) => !v); }
      else if (e.key === 'Escape') {
        if (overviewOpen) setOverviewOpen(false);
        else if (helpOpen) setHelpOpen(false);
        else if (notesOpen) setNotesOpen(false);
        else if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {});
        else onExit();
      } else if (/^[1-9]$/.test(e.key)) {
        const idx = parseInt(e.key, 10) - 1;
        if (idx < slides.length) { setSlideIdx(idx); setStep(0); }
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [goNext, goPrev, slides.length, toggleFullscreen, overviewOpen, helpOpen, notesOpen, onExit]);

  // Auto-hide controls after 2 s idle
  const pokeControls = useCallback(() => {
    setControlsVisible(true);
    if (hideTimerRef.current) window.clearTimeout(hideTimerRef.current);
    hideTimerRef.current = window.setTimeout(() => setControlsVisible(false), 2000);
  }, []);

  // Laser pointer canvas trail
  useEffect(() => {
    const canvas = laserCanvasRef.current;
    if (!laserOn || !canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    let raf = 0;
    const draw = () => {
      if (canvas.width !== window.innerWidth || canvas.height !== window.innerHeight) {
        canvas.width = window.innerWidth;
        canvas.height = window.innerHeight;
      }
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const now = performance.now();
      trailRef.current = trailRef.current.filter((p) => now - p.t < 420);
      const pts = trailRef.current;
      for (let i = 1; i < pts.length; i++) {
        const alpha = 1 - (now - pts[i].t) / 420;
        ctx.beginPath();
        ctx.moveTo(pts[i - 1].x, pts[i - 1].y);
        ctx.lineTo(pts[i].x, pts[i].y);
        ctx.strokeStyle = `rgba(240, 109, 91, ${alpha * 0.85})`;
        ctx.lineWidth = 4 * alpha;
        ctx.lineCap = 'round';
        ctx.stroke();
      }
      if (pts.length > 0) {
        const last = pts[pts.length - 1];
        ctx.beginPath();
        ctx.arc(last.x, last.y, 6, 0, Math.PI * 2);
        ctx.fillStyle = '#ff6b57';
        ctx.fill();
      }
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(raf);
  }, [laserOn]);

  const t = useCallback((en: string, hi?: string) => (lang === 'hi' && hi ? hi : en), [lang]);
  const progressPct = ((slideIdx + 1) / Math.max(1, slides.length)) * 100;
  const ActiveSlide = current?.Component;
  const NextSlide = slides[slideIdx + 1]?.Component;

  return (
    <div
      ref={rootRef}
      className="pres-root fixed inset-0 z-50 flex flex-col"
      onPointerMove={(e) => {
        pokeControls();
        if (laserOn) {
          trailRef.current.push({ x: e.clientX, y: e.clientY, t: performance.now() });
        }
      }}
      onTouchStart={(e) => {
        const touch = e.touches[0];
        if (touch) touchStartRef.current = { x: touch.clientX, y: touch.clientY };
      }}
      onTouchEnd={(e) => {
        const start = touchStartRef.current;
        const end = e.changedTouches[0];
        if (!start || !end) return;
        const dx = end.clientX - start.x;
        if (Math.abs(dx) > 50) {
          if (dx < 0) goNext();
          else goPrev();
        }
        touchStartRef.current = null;
      }}
    >
      <div className="sr-only" aria-live="polite">
        {current ? `Slide ${slideIdx + 1} of ${slides.length}: ${current.meta.title}, step ${step + 1} of ${maxSteps}` : ''}
      </div>

      {/* Top progress bar */}
      <div className="h-1 w-full bg-white/10 shrink-0">
        <div
          className="h-full bg-gradient-to-r from-[#4ab86b] to-[#f2b84b] transition-all duration-300"
          style={{ width: `${progressPct}%` }}
        />
      </div>

      {/* Active slide stage */}
      <div className="flex-1 flex items-center justify-center overflow-hidden relative">
        {ActiveSlide && (
          <div className="pres-stage-frame">
            <ActiveSlide
              active={true}
              step={step}
              mode="present"
              lang={lang}
              facts={FACTS}
              reducedMotion={reducedMotion}
              t={t}
            />
          </div>
        )}

        {/* Preload next slide offscreen */}
        {NextSlide && (
          <div className="hidden" aria-hidden="true">
            <NextSlide active={false} step={0} mode="present" lang={lang} facts={FACTS} reducedMotion={true} t={t} />
          </div>
        )}
      </div>

      {/* Auto-hiding bottom controls */}
      <div
        className={`pres-controls-bar fixed bottom-4 left-1/2 -translate-x-1/2 flex items-center gap-2 px-3 py-2 rounded-full pres-glass transition-opacity duration-300 ${
          controlsVisible ? 'opacity-100' : 'opacity-0 pointer-events-none'
        }`}
      >
        <button type="button" onClick={goPrev} disabled={slideIdx === 0 && step === 0} aria-label="Previous" className="p-1.5 rounded-full hover:bg-white/10 disabled:opacity-30">
          <ChevronLeft className="w-4 h-4" />
        </button>
        <span className="text-xs font-semibold tabular-nums px-2 text-[var(--pres-text-muted)]">
          {slideIdx + 1} / {slides.length}
        </span>
        <button type="button" onClick={goNext} disabled={slideIdx === slides.length - 1 && step >= maxSteps - 1} aria-label="Next" className="p-1.5 rounded-full hover:bg-white/10 disabled:opacity-30">
          <ChevronRight className="w-4 h-4" />
        </button>
        <span className="w-px h-4 bg-white/15" />
        <button type="button" onClick={() => setLang((l) => (l === 'en' ? 'hi' : 'en'))} title="Toggle English / Hindi (T)" className="p-1.5 rounded-full hover:bg-white/10 text-xs font-semibold flex items-center gap-1">
          <Languages className="w-4 h-4" />
          <span>{lang.toUpperCase()}</span>
        </button>
        <button type="button" onClick={() => setLaserOn((v) => !v)} title="Laser pointer (L)" className={`p-1.5 rounded-full ${laserOn ? 'bg-red-500/30 text-red-300' : 'hover:bg-white/10'}`}>
          <Pointer className="w-4 h-4" />
        </button>
        <button type="button" onClick={() => setNotesOpen((v) => !v)} title="Speaker notes (N)" className={`p-1.5 rounded-full ${notesOpen ? 'bg-white/20' : 'hover:bg-white/10'}`}>
          <MessageSquareText className="w-4 h-4" />
        </button>
        <button type="button" onClick={() => setOverviewOpen(true)} title="Slide overview (O)" className="p-1.5 rounded-full hover:bg-white/10">
          <Grid3x3 className="w-4 h-4" />
        </button>
        <button type="button" onClick={toggleFullscreen} title="Fullscreen (F)" className="p-1.5 rounded-full hover:bg-white/10">
          <Expand className="w-4 h-4" />
        </button>
        <button type="button" onClick={() => setHelpOpen((v) => !v)} title="Keyboard help (?)" className="p-1.5 rounded-full hover:bg-white/10">
          <HelpCircle className="w-4 h-4" />
        </button>
        <button type="button" onClick={onExit} title="Exit presentation (Esc)" className="p-1.5 rounded-full hover:bg-white/10 text-[var(--pres-text-muted)]">
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Speaker notes drawer */}
      {notesOpen && current && (
        <aside className="pres-notes-drawer fixed right-4 bottom-20 w-80 max-w-[90vw] p-4 pres-glass text-xs z-50">
          <div className="flex justify-between items-center mb-2">
            <strong className="text-[var(--pres-accent)]">Speaker notes</strong>
            <button type="button" onClick={() => setNotesOpen(false)} aria-label="Close notes"><X className="w-3.5 h-3.5" /></button>
          </div>
          <p className="text-[var(--pres-text-muted)] m-0 leading-relaxed">{current.meta.notes}</p>
        </aside>
      )}

      {/* Overview grid */}
      {overviewOpen && (
        <div className="fixed inset-0 bg-black/85 backdrop-blur-md z-50 p-6 overflow-y-auto">
          <div className="max-w-5xl mx-auto">
            <div className="flex justify-between items-center mb-4">
              <h2 className="text-lg font-bold m-0">Slide overview</h2>
              <button type="button" onClick={() => setOverviewOpen(false)} className="px-3 py-1 rounded-lg bg-white/10 text-xs">Close (Esc)</button>
            </div>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {slides.map((s, idx) => (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => { setSlideIdx(idx); setStep(0); setOverviewOpen(false); }}
                  className={`text-left p-3 rounded-xl border transition-colors ${
                    idx === slideIdx ? 'border-[var(--pres-accent)] bg-white/15' : 'border-[var(--pres-border)] bg-white/5 hover:bg-white/10'
                  }`}
                >
                  <div className="text-[11px] text-[var(--pres-accent)] font-semibold mb-1">Slide {idx + 1}</div>
                  <div className="text-sm font-bold text-white">{s.meta.title}</div>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Help modal */}
      {helpOpen && (
        <div className="fixed inset-0 bg-black/75 z-50 flex items-center justify-center p-4" onClick={() => setHelpOpen(false)}>
          <div className="pres-glass p-5 max-w-md w-full text-xs space-y-2" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-sm font-bold m-0 text-[var(--pres-accent)]">Presentation shortcuts</h3>
            <p className="m-0 text-[var(--pres-text-muted)]">Right / Space / PageDown: Next step or slide</p>
            <p className="m-0 text-[var(--pres-text-muted)]">Left / Shift+Space / PageUp: Previous</p>
            <p className="m-0 text-[var(--pres-text-muted)]">1–9: Jump to slide · Home / End: First / Last</p>
            <p className="m-0 text-[var(--pres-text-muted)]">F: Fullscreen · O: Overview · N: Speaker notes · L: Laser · T: EN/HI · Esc: Exit</p>
          </div>
        </div>
      )}

      {laserOn && <canvas ref={laserCanvasRef} className="pres-laser-canvas fixed inset-0 pointer-events-none z-50" />}
    </div>
  );
};
