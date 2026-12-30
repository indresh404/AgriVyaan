import { useEffect, useState } from 'react';
import { Code2, ExternalLink, FileText, Film, GitCompareArrows, Globe, Layers } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import sdgData from '../content/sdg.json';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'From Field Data to Smarter Decisions — Summary & Conclusion',
  steps: 1,
  adSeconds: 20,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'We don\'t just detect problems. We help farmers know where to look, what to verify, and where to act. AgriVyaan: Detect -> Verify -> Act.',
};

const WORKFLOW_STEPS = [
  { num: '01', title: 'DETECT', desc: 'Aerial patterns' },
  { num: '02', title: 'VERIFY', desc: 'Close-ups & person' },
  { num: '03', title: 'UNDERSTAND', desc: 'Soil, weather, history' },
  { num: '04', title: 'PRIORITISE', desc: 'Rank inspection' },
  { num: '05', title: 'ACT', desc: 'Guided decision' },
] as const;

const SLIDESHOW_IMAGES = [
  { src: '/presentation/survey/full_crop-1280.webp', caption: 'Whole-crop aerial survey' },
  { src: '/presentation/survey/stage1_after-640.webp', caption: 'Stage 1 weak-area AOIs' },
  { src: '/presentation/survey/stage1_exg_heat-640.webp', caption: 'ExG vegetation heatmap' },
  { src: '/presentation/assets/stage1_zone_heatmap.webp', caption: '6×6 zone triage grid' },
  { src: '/presentation/survey/closeup_1-640.webp', caption: 'Close-up 1 inspection' },
  { src: '/presentation/survey/closeup_2-640.webp', caption: 'Close-up 2 inspection' },
  { src: '/presentation/survey/closeup_3-640.webp', caption: 'Close-up 3 inspection' },
];

const PROJECT_LINKS = [
  { label: 'GitHub Repo', url: 'https://github.com/indresh404/AgriVyaan', Icon: Code2 },
  { label: 'System Architecture', url: 'https://app.eraser.io/workspace/FQgFgOph6NLvyP2EZMXd', Icon: Layers },
  { label: 'Live Prototype', url: 'https://agri-vyaan.vercel.app/about', Icon: Globe },
  { label: 'Explanation Video', url: 'https://www.youtube.com/watch?v=at0Fu8fcm9g', Icon: Film },
  { label: 'Tech Reports', url: 'https://drive.google.com/drive/u/3/folders/14dY3xK73vRKuKdXNM2naxPbPctHVnJ3L', Icon: FileText },
];

export default function ClosingSummarySlide({ active, reducedMotion }: SlideProps) {
  const [imgIdx, setImgIdx] = useState(0);

  useEffect(() => {
    if (!active || reducedMotion) return;
    const timer = window.setInterval(() => {
      setImgIdx((i) => (i + 1) % SLIDESHOW_IMAGES.length);
    }, 2800);
    return () => window.clearInterval(timer);
  }, [active, reducedMotion]);

  const currentImg = SLIDESHOW_IMAGES[imgIdx];
  const sdgsWithImages = sdgData.goals.filter((g): g is typeof g & { image: string } => Boolean((g as { image?: string }).image));

  return (
    <div
      className="pres-stage-frame"
      style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 10, position: 'relative', overflow: 'hidden' }}
    >
      {/* Subtle background image slideshow */}
      <div aria-hidden="true" style={{ position: 'absolute', inset: 0, zIndex: 0, pointerEvents: 'none', opacity: 0.09 }}>
        <img
          src={currentImg.src}
          alt=""
          style={{ width: '100%', height: '100%', objectFit: 'cover', filter: 'blur(3px)', transition: reducedMotion ? 'none' : 'opacity 600ms ease' }}
        />
      </div>

      {/* Header */}
      <div style={{ position: 'relative', zIndex: 1, flexShrink: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <span className="pres-pill">SUMMARY &amp; CONCLUSION · DETECT → VERIFY → ACT</span>
          <AnimatedHeadline
            text="From Field Data to Smarter Decisions"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
          />
        </div>
        <div style={{ fontSize: '0.76rem', color: 'var(--muted)', maxWidth: 460, textAlign: 'right' }}>
          <strong style={{ color: 'var(--ok)' }}>We don&rsquo;t just detect problems.</strong> We help farmers know where to look, what to verify, and where to act.
        </div>
      </div>

      {/* Main Grid: Left Workflow + SDGs + Links | Right Big Video + Big Image Slideshow */}
      <div
        style={{
          position: 'relative',
          zIndex: 1,
          flex: '1 1 0',
          minHeight: 0,
          minWidth: 0,
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 0.96fr) minmax(0, 1.04fr)',
          gap: 14,
        }}
      >
        {/* Left column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 9, minHeight: 0 }}>
          {/* 5-step summary strip */}
          <div className="pres-glass" style={{ padding: 10 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, minmax(0, 1fr))', gap: 6 }}>
              {WORKFLOW_STEPS.map((st) => (
                <div key={st.num} style={{ padding: '6px 5px', borderRadius: 8, background: 'var(--bg)', border: '1px solid var(--border)', textAlign: 'center' }}>
                  <div style={{ fontSize: '0.66rem', fontWeight: 800, color: 'var(--ok)' }}>{st.num}. {st.title}</div>
                  <div style={{ fontSize: '0.62rem', color: 'var(--muted)', marginTop: 2 }}>{st.desc}</div>
                </div>
              ))}
            </div>
            <div style={{ fontSize: '0.69rem', color: 'var(--muted)', marginTop: 7 }}>
              <b>Honest limits:</b> 1 crop &amp; 1 measured flight; local identities self-declared; battery plan (4.5 min) is an unmeasured ESTIMATE; model hint not validated on this survey.
            </div>
          </div>

          {/* SDG Goals with official SDG images */}
          <div className="pres-glass" style={{ padding: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <strong style={{ fontSize: '0.8rem' }}>UN SDG Alignment</strong>
              <span style={{ fontSize: '0.66rem', color: 'var(--muted)' }}>{sdgData.tag}</span>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, minmax(0, 1fr))', gap: 8 }}>
              {sdgsWithImages.map((g) => (
                <div key={g.number} title={g.how} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 3 }}>
                  <img
                    src={g.image}
                    alt={`SDG ${g.number}: ${g.title}`}
                    style={{ width: 54, height: 54, objectFit: 'cover', borderRadius: 8, border: `1.5px solid ${g.color}` }}
                  />
                  <span style={{ fontSize: '0.62rem', fontWeight: 700, color: 'var(--muted)', textAlign: 'center', lineHeight: 1.15 }}>
                    SDG {g.number}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Project Links */}
          <div className="pres-glass" style={{ padding: 10, flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <strong style={{ fontSize: '0.8rem', marginBottom: 6 }}>Project Links &amp; Resources</strong>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 6 }}>
              {PROJECT_LINKS.map(({ label, url, Icon }) => (
                <a
                  key={label}
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: 6,
                    padding: '6px 9px',
                    borderRadius: 8,
                    background: 'var(--bg)',
                    border: '1px solid var(--border)',
                    color: 'var(--text)',
                    textDecoration: 'none',
                    fontSize: '0.72rem',
                    fontWeight: 700,
                  }}
                >
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                    <Icon size={13} style={{ color: 'var(--accent)' }} />
                    {label}
                  </span>
                  <ExternalLink size={11} style={{ color: 'var(--muted)' }} />
                </a>
              ))}
              <button
                type="button"
                className="pres-no-print"
                onClick={() => window.dispatchEvent(new CustomEvent('agrivyaan:open-compare'))}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 6,
                  padding: '6px 9px',
                  borderRadius: 8,
                  background: 'color-mix(in srgb, var(--warn) 14%, var(--bg))',
                  border: '1px solid var(--warn)',
                  color: 'var(--warn)',
                  fontSize: '0.72rem',
                  fontWeight: 800,
                  cursor: 'pointer',
                }}
              >
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
                  <GitCompareArrows size={13} />
                  Compare Approaches
                </span>
                <ExternalLink size={11} />
              </button>
            </div>
          </div>
        </div>

        {/* Right column: Big Drone Video + Big Image Slideshow */}
        <div style={{ display: 'grid', gridTemplateRows: 'minmax(0, 1.05fr) minmax(0, 1.15fr)', gap: 10, minHeight: 0 }}>
          <div className="pres-glass" style={{ padding: 10, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 5 }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--ok)' }}>Field Drone Capture</span>
              <span style={{ fontSize: '0.68rem', color: 'var(--muted)' }}>drone.mp4</span>
            </div>
            <video
              src="/assets/app/drone.mp4"
              autoPlay
              loop
              muted
              playsInline
              controls
              style={{ width: '100%', flex: 1, minHeight: 0, objectFit: 'cover', borderRadius: 10, background: '#000' }}
            />
          </div>

          <div className="pres-glass" style={{ padding: 10, display: 'flex', flexDirection: 'column', minHeight: 0 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 5 }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--accent-cool)' }}>{currentImg.caption}</span>
              <span style={{ fontSize: '0.7rem', color: 'var(--muted)' }}>{imgIdx + 1} / {SLIDESHOW_IMAGES.length}</span>
            </div>
            <div style={{ flex: 1, minHeight: 0, position: 'relative', borderRadius: 10, overflow: 'hidden', background: '#07110b' }}>
              <img
                key={currentImg.src}
                src={currentImg.src}
                alt={currentImg.caption}
                style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover', transition: reducedMotion ? 'none' : 'opacity 350ms ease' }}
              />
            </div>
            <div style={{ display: 'flex', justifyContent: 'center', gap: 5, marginTop: 6, flexShrink: 0 }}>
              {SLIDESHOW_IMAGES.map((im, i) => (
                <button
                  key={im.src}
                  type="button"
                  aria-label={`Show ${im.caption}`}
                  onClick={() => setImgIdx(i)}
                  style={{
                    width: i === imgIdx ? 16 : 6,
                    height: 6,
                    borderRadius: 999,
                    border: 'none',
                    cursor: 'pointer',
                    background: i === imgIdx ? 'var(--ok)' : 'var(--border-strong)',
                    transition: 'width 200ms ease',
                  }}
                />
              ))}
            </div>
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="AgriVyaan · Detect → Verify → Act"
      />
    </div>
  );
}
