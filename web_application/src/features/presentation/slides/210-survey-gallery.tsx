import { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { ChevronLeft, ChevronRight, Download, Expand, GitCompareArrows, Pause, Play, X } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Field Survey — Visual Evidence',
  steps: 1,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Final slide dedicated exclusively to actual photographs captured during the AgriVyaan field survey in Pratapgarh (3 full-field captures and 5 close-up/field inspection captures), with slow auto-sliding showcase and action buttons.',
};

interface SurveyPhoto {
  src: string;
  kind: 'Full-Field' | 'Close-Up';
  caption: string;
  alt: string;
}

const SURVEY_PHOTOS: SurveyPhoto[] = [
  {
    src: '/assets/survey/full_field1.jpeg',
    kind: 'Full-Field',
    caption: 'Full-Field Capture 1',
    alt: 'Full-field photograph 1 across the surveyed potato crop rows',
  },
  {
    src: '/assets/survey/full_field2.jpeg',
    kind: 'Full-Field',
    caption: 'Full-Field Capture 2',
    alt: 'Full-field photograph 2 along the edge of the surveyed potato plot',
  },
  {
    src: '/assets/survey/full_field3.jpeg',
    kind: 'Full-Field',
    caption: 'Full-Field Capture 3',
    alt: 'Full-field photograph 3 showing row spacing and canopy cover',
  },
  {
    src: '/assets/survey/1.jpeg',
    kind: 'Close-Up',
    caption: 'Close-Up Capture 1',
    alt: 'Close-up field survey photograph 1 of potato foliage',
  },
  {
    src: '/assets/survey/2.jpeg',
    kind: 'Close-Up',
    caption: 'Close-Up Capture 2',
    alt: 'Close-up field survey photograph 2 of potato foliage',
  },
  {
    src: '/assets/survey/3.jpeg',
    kind: 'Close-Up',
    caption: 'Close-Up Capture 3',
    alt: 'Close-up field survey photograph 3 of potato foliage',
  },
  {
    src: '/assets/survey/4.jpeg',
    kind: 'Close-Up',
    caption: 'Close-Up Capture 4',
    alt: 'Close-up field survey photograph 4 of potato foliage',
  },
  {
    src: '/assets/survey/5.jpeg',
    kind: 'Close-Up',
    caption: 'Close-Up Capture 5',
    alt: 'Close-up field survey photograph 5 of potato foliage',
  },
];

export default function SurveyGallerySlide({ active, reducedMotion }: SlideProps) {
  const [idx, setIdx] = useState(0);
  const [direction, setDirection] = useState(1);
  const [paused, setPaused] = useState(false);
  const [expanded, setExpanded] = useState<SurveyPhoto | null>(null);

  const current = SURVEY_PHOTOS[idx];

  // Slow automatic sliding across all 8 survey photos
  useEffect(() => {
    if (!active || reducedMotion || paused || expanded) return;
    const timer = window.setInterval(() => {
      setDirection(1);
      setIdx((prev) => (prev + 1) % SURVEY_PHOTOS.length);
    }, 3800);
    return () => window.clearInterval(timer);
  }, [active, reducedMotion, paused, expanded]);

  // Preload next photo for seamless sliding
  useEffect(() => {
    if (!active || typeof window === 'undefined') return;
    const nextPhoto = SURVEY_PHOTOS[(idx + 1) % SURVEY_PHOTOS.length];
    const img = new Image();
    img.src = nextPhoto.src;
  }, [active, idx]);

  const goTo = (nextIdx: number) => {
    setDirection(nextIdx >= idx ? 1 : -1);
    setIdx((nextIdx + SURVEY_PHOTOS.length) % SURVEY_PHOTOS.length);
  };

  const isFull = current.kind === 'Full-Field';

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 10 }}>
      {/* Header */}
      <div style={{ flexShrink: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
        <div>
          <span className="pres-pill">Authentic Field Evidence · Pratapgarh Potato Plot</span>
          <AnimatedHeadline
            text="Field Survey — Visual Evidence"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
          />
          <p style={{ margin: '2px 0 0', fontSize: '0.8rem', color: 'var(--muted)' }}>
            Actual photographs captured during the AgriVyaan field survey.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 6, fontSize: '0.68rem', fontWeight: 700 }}>
          <span style={{ padding: '3px 9px', borderRadius: 999, background: 'color-mix(in srgb, var(--accent) 14%, transparent)', color: 'var(--accent)', border: '1px solid var(--border)' }}>
            3 Full-Field
          </span>
          <span style={{ padding: '3px 9px', borderRadius: 999, background: 'color-mix(in srgb, var(--accent-cool) 14%, transparent)', color: 'var(--accent-cool)', border: '1px solid var(--border)' }}>
            5 Close-Ups
          </span>
        </div>
      </div>

      {/* Main Slow-Sliding Uncropped Showcase */}
      <div
        className="pres-glass"
        onMouseEnter={() => setPaused(true)}
        onMouseLeave={() => setPaused(false)}
        style={{
          flex: '1 1 0',
          minHeight: 0,
          padding: 10,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
        }}
      >
        <div
          style={{
            flex: '1 1 0',
            minHeight: 0,
            position: 'relative',
            borderRadius: 10,
            background: 'var(--bg)',
            overflow: 'hidden',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <AnimatePresence mode="wait" custom={direction}>
            <motion.div
              key={current.src}
              custom={direction}
              initial={reducedMotion ? { opacity: 0 } : { opacity: 0, x: direction > 0 ? 36 : -36 }}
              animate={{ opacity: 1, x: 0 }}
              exit={reducedMotion ? { opacity: 0 } : { opacity: 0, x: direction > 0 ? -36 : 36 }}
              transition={{ duration: reducedMotion ? 0.15 : 0.65, ease: MOTION.easeExpo }}
              onClick={() => setExpanded(current)}
              style={{
                position: 'absolute',
                inset: 0,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'zoom-in',
                padding: 6,
              }}
            >
              <img
                src={current.src}
                alt={current.alt}
                style={{
                  width: '100%',
                  height: '100%',
                  objectFit: 'contain',
                  display: 'block',
                }}
              />
            </motion.div>
          </AnimatePresence>

          {/* Floating Caption & Slide Controls */}
          <div
            style={{
              position: 'absolute',
              left: 10,
              bottom: 10,
              zIndex: 3,
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              padding: '5px 10px',
              borderRadius: 999,
              background: 'rgba(10, 20, 14, 0.78)',
              color: '#f2f7f1',
              backdropFilter: 'blur(8px)',
              fontSize: '0.72rem',
              fontWeight: 700,
            }}
          >
            <span>{current.caption}</span>
            <span
              style={{
                padding: '1px 7px',
                borderRadius: 999,
                fontSize: '0.62rem',
                background: isFull ? 'rgba(108, 212, 130, 0.25)' : 'rgba(77, 184, 201, 0.25)',
                color: isFull ? '#8ce89e' : '#7fd8e6',
              }}
            >
              {current.kind}
            </span>
            <span className="tabular-nums" style={{ opacity: 0.75 }}>
              {idx + 1} / {SURVEY_PHOTOS.length}
            </span>
          </div>

          <div
            className="pres-no-print"
            style={{
              position: 'absolute',
              right: 10,
              bottom: 10,
              zIndex: 3,
              display: 'flex',
              alignItems: 'center',
              gap: 5,
            }}
          >
            <button
              type="button"
              onClick={() => goTo(idx - 1)}
              aria-label="Previous survey photo"
              style={overlayBtnStyle}
            >
              <ChevronLeft size={14} />
            </button>
            <button
              type="button"
              onClick={() => setPaused((p) => !p)}
              aria-label={paused ? 'Resume slideshow' : 'Pause slideshow'}
              style={overlayBtnStyle}
            >
              {paused ? <Play size={13} /> : <Pause size={13} />}
            </button>
            <button
              type="button"
              onClick={() => goTo(idx + 1)}
              aria-label="Next survey photo"
              style={overlayBtnStyle}
            >
              <ChevronRight size={14} />
            </button>
            <button
              type="button"
              onClick={() => setExpanded(current)}
              aria-label="Expand survey photo"
              style={overlayBtnStyle}
            >
              <Expand size={13} />
            </button>
          </div>
        </div>

        {/* Thumbnail Strip (all 8 photos visible & clickable) */}
        <div
          style={{
            flexShrink: 0,
            display: 'grid',
            gridTemplateColumns: 'repeat(8, minmax(0, 1fr))',
            gap: 6,
            height: 62,
          }}
        >
          {SURVEY_PHOTOS.map((photo, i) => {
            const activeThumb = i === idx;
            return (
              <button
                key={photo.src}
                type="button"
                onClick={() => goTo(i)}
                aria-label={`View ${photo.caption}`}
                style={{
                  padding: 3,
                  borderRadius: 8,
                  background: 'var(--bg)',
                  border: activeThumb ? '2px solid var(--accent)' : '1px solid var(--border)',
                  cursor: 'pointer',
                  overflow: 'hidden',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  opacity: activeThumb ? 1 : 0.72,
                  transition: reducedMotion ? 'none' : 'opacity 180ms ease, border-color 180ms ease',
                }}
              >
                <img
                  src={photo.src}
                  alt={photo.alt}
                  loading="lazy"
                  style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
                />
              </button>
            );
          })}
        </div>
      </div>

      {/* Bottom Action Bar (Compare & Download PDF kept at last slide) */}
      <div
        className="pres-no-print"
        style={{
          flexShrink: 0,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: 10,
          flexWrap: 'wrap',
        }}
      >
        <div style={{ flex: 1, minWidth: 220 }}>
          <SourceFooter
            sources={meta.sources}
            extraNote="All photographs are uncropped originals from the AgriVyaan survey folder."
          />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('agrivyaan:open-compare'))}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '7px 14px',
              borderRadius: 999,
              border: '1px solid var(--warn)',
              background: 'color-mix(in srgb, var(--warn) 14%, var(--surface-solid))',
              color: 'var(--warn)',
              fontWeight: 700,
              fontSize: '0.78rem',
              cursor: 'pointer',
            }}
          >
            <GitCompareArrows size={15} /> Compare Farming Approaches
          </button>

          <button
            type="button"
            onClick={() => window.dispatchEvent(new CustomEvent('agrivyaan:download-pdf'))}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 6,
              padding: '7px 15px',
              borderRadius: 999,
              border: '1px solid var(--accent)',
              background: 'var(--accent)',
              color: 'var(--accent-contrast)',
              fontWeight: 700,
              fontSize: '0.78rem',
              cursor: 'pointer',
            }}
          >
            <Download size={15} /> Download Presentation PDF
          </button>
        </div>
      </div>

      {/* Lightbox Modal */}
      {expanded && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={expanded.caption}
          className="pres-no-print"
          onClick={() => setExpanded(null)}
          style={{
            position: 'fixed',
            inset: 0,
            zIndex: 80,
            background: 'rgba(5, 10, 7, 0.88)',
            backdropFilter: 'blur(10px)',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 20,
            gap: 10,
          }}
        >
          <div
            onClick={(e) => e.stopPropagation()}
            style={{
              maxWidth: '92vw',
              maxHeight: '82vh',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: 8,
            }}
          >
            <img
              src={expanded.src}
              alt={expanded.alt}
              style={{
                maxWidth: '90vw',
                maxHeight: '76vh',
                objectFit: 'contain',
                borderRadius: 10,
                background: '#0b140e',
                border: '1px solid rgba(255,255,255,0.2)',
              }}
            />
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, color: '#f2f7f1', fontSize: '0.84rem', fontWeight: 600 }}>
              <span>{expanded.caption} ({expanded.kind})</span>
              <button
                type="button"
                onClick={() => setExpanded(null)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: 4,
                  padding: '4px 10px',
                  borderRadius: 999,
                  border: '1px solid rgba(255,255,255,0.3)',
                  background: 'rgba(20, 35, 25, 0.85)',
                  color: '#ffffff',
                  cursor: 'pointer',
                  fontSize: '0.76rem',
                }}
              >
                <X size={13} /> Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

const overlayBtnStyle: React.CSSProperties = {
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  width: 28,
  height: 28,
  borderRadius: 999,
  border: '1px solid rgba(255,255,255,0.24)',
  background: 'rgba(10, 20, 14, 0.78)',
  color: '#ffffff',
  cursor: 'pointer',
  backdropFilter: 'blur(6px)',
};
