import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  Expand,
  Pause,
  Play,
  Repeat,
  RotateCcw,
  Share2,
  Volume2,
  VolumeX,
  X,
} from 'lucide-react';
import './theme/fonts.css';
import './theme/tokens.css';
import { FACTS } from './facts';
import { getRegisteredSlides } from './registry';
import { prefersReducedMotion } from './theme/motion';

interface SlideshowPlayerProps {
  onExit: () => void;
}

export const SlideshowPlayer: React.FC<SlideshowPlayerProps> = ({ onExit }) => {
  const isFastCut = typeof window !== 'undefined' && window.location.search.includes('fast');
  const slides = useMemo(() => {
    const all = getRegisteredSlides().filter((s) => (s.meta.adSeconds || 0) > 0);
    return isFastCut ? all.filter((s) => s.meta.ad === 'short') : all;
  }, [isFastCut]);

  const [idx, setIdx] = useState<number>(0);
  const [step, setStep] = useState<number>(0);
  const [playing, setPlaying] = useState<boolean>(() => !prefersReducedMotion());
  const [loop, setLoop] = useState<boolean>(false);
  const [musicOn, setMusicOn] = useState<boolean>(false);
  const [copied, setCopied] = useState<boolean>(false);
  const [controlsVisible, setControlsVisible] = useState<boolean>(true);
  const [reducedMotion] = useState<boolean>(prefersReducedMotion);

  const rootRef = useRef<HTMLDivElement>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const hideTimerRef = useRef<number | null>(null);

  const current = slides[idx];
  const stepsCount = Math.max(1, current?.meta.steps || 1);
  const slideDurationMs = Math.max(4000, (current?.meta.adSeconds || 10) * 1000);
  const stepIntervalMs = slideDurationMs / stepsCount;

  // Pause when tab hidden
  useEffect(() => {
    const onVis = () => {
      if (document.hidden) setPlaying(false);
    };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, []);

  // Auto-advance steps and slides
  useEffect(() => {
    if (!playing || !current) return;
    const timer = window.setTimeout(() => {
      if (step + 1 < stepsCount) {
        setStep((s) => s + 1);
      } else if (idx + 1 < slides.length) {
        setIdx((i) => i + 1);
        setStep(0);
      } else if (loop) {
        setIdx(0);
        setStep(0);
      } else {
        setPlaying(false);
      }
    }, stepIntervalMs);
    return () => window.clearTimeout(timer);
  }, [playing, current, step, stepsCount, idx, slides.length, loop, stepIntervalMs]);

  const toggleMusic = useCallback(() => {
    if (!audioRef.current) {
      const a = new Audio('/presentation/audio/ambient.mp3');
      a.loop = true;
      a.volume = 0.25;
      audioRef.current = a;
    }
    if (musicOn) {
      audioRef.current.pause();
      setMusicOn(false);
    } else {
      audioRef.current.play().then(() => setMusicOn(true)).catch(() => setMusicOn(false));
    }
  }, [musicOn]);

  useEffect(() => {
    return () => {
      audioRef.current?.pause();
    };
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === ' ') { e.preventDefault(); setPlaying((p) => !p); }
      else if (e.key === 'ArrowRight') { setPlaying(false); setIdx((i) => Math.min(slides.length - 1, i + 1)); setStep(0); }
      else if (e.key === 'ArrowLeft') { setPlaying(false); setIdx((i) => Math.max(0, i - 1)); setStep(0); }
      else if (e.key === 'f' || e.key === 'F') {
        const el = rootRef.current || document.documentElement;
        if (!document.fullscreenElement) el.requestFullscreen?.().catch(() => {});
        else document.exitFullscreen?.().catch(() => {});
      } else if (e.key === 'Escape') {
        onExit();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [slides.length, onExit]);

  const poke = () => {
    setControlsVisible(true);
    if (hideTimerRef.current) window.clearTimeout(hideTimerRef.current);
    hideTimerRef.current = window.setTimeout(() => setControlsVisible(false), 2000);
  };

  const ActiveSlide = current?.Component;
  const progress = ((idx + (step + 1) / stepsCount) / Math.max(1, slides.length)) * 100;

  return (
    <div ref={rootRef} className="pres-root fixed inset-0 z-50 flex flex-col" onPointerMove={poke}>
      <div className="h-1 w-full bg-white/10 shrink-0">
        <div className="h-full bg-gradient-to-r from-[#4ab86b] to-[#f2b84b] transition-all duration-500" style={{ width: `${progress}%` }} />
      </div>

      {/* Active slide stage */}
      <div className="flex-1 flex items-center justify-center overflow-hidden">
        {ActiveSlide && (
          <div key={current.id} className="pres-stage-frame pres-slide-enter">
            <ActiveSlide
              active={true}
              step={99}
              mode="ad"
              lang="en"
              facts={FACTS}
              reducedMotion={reducedMotion}
              t={(en) => en}
            />
          </div>
        )}
      </div>

      <div
        className={`pres-controls-bar fixed bottom-4 left-1/2 -translate-x-1/2 flex items-center gap-2 px-3 py-2 rounded-full pres-glass transition-opacity duration-300 ${
          controlsVisible ? 'opacity-100' : 'opacity-0 pointer-events-none'
        }`}
      >
        <button type="button" onClick={() => { setPlaying(false); setIdx((i) => Math.max(0, i - 1)); setStep(0); }} aria-label="Previous slide" className="p-1.5 rounded-full hover:bg-white/10">
          <ChevronLeft className="w-4 h-4" />
        </button>
        <button type="button" onClick={() => setPlaying((p) => !p)} aria-label={playing ? 'Pause' : 'Play'} className="p-1.5 rounded-full bg-[var(--pres-accent)] text-[#08120c]">
          {playing ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4" />}
        </button>
        <button type="button" onClick={() => { setPlaying(false); setIdx((i) => Math.min(slides.length - 1, i + 1)); setStep(0); }} aria-label="Next slide" className="p-1.5 rounded-full hover:bg-white/10">
          <ChevronRight className="w-4 h-4" />
        </button>
        <button type="button" onClick={() => { setIdx(0); setStep(0); setPlaying(true); }} title="Replay" className="p-1.5 rounded-full hover:bg-white/10">
          <RotateCcw className="w-4 h-4" />
        </button>
        <button type="button" onClick={() => setLoop((l) => !l)} title="Loop" className={`p-1.5 rounded-full ${loop ? 'bg-white/20 text-[var(--pres-accent)]' : 'hover:bg-white/10'}`}>
          <Repeat className="w-4 h-4" />
        </button>
        <button type="button" onClick={toggleMusic} title="Optional ambient audio" className={`p-1.5 rounded-full ${musicOn ? 'bg-white/20 text-[var(--pres-accent)]' : 'hover:bg-white/10'}`}>
          {musicOn ? <Volume2 className="w-4 h-4" /> : <VolumeX className="w-4 h-4" />}
        </button>
        <button
          type="button"
          onClick={() => {
            navigator.clipboard?.writeText(window.location.href).catch(() => {});
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}
          title="Copy share link"
          className="p-1.5 rounded-full hover:bg-white/10 text-xs flex items-center gap-1"
        >
          <Share2 className="w-4 h-4" />
          {copied && <span>Copied</span>}
        </button>
        <button
          type="button"
          onClick={() => {
            const el = rootRef.current || document.documentElement;
            if (!document.fullscreenElement) el.requestFullscreen?.().catch(() => {});
            else document.exitFullscreen?.().catch(() => {});
          }}
          title="Fullscreen"
          className="p-1.5 rounded-full hover:bg-white/10"
        >
          <Expand className="w-4 h-4" />
        </button>
        <button type="button" onClick={onExit} title="Exit slideshow" className="p-1.5 rounded-full hover:bg-white/10 text-[var(--pres-text-muted)]">
          <X className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
