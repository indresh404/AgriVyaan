import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'What We Did Not Find Elsewhere',
  steps: 1,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Capability comparison across existing categories (Drone tools, Soil sensors, Weather apps, Photo apps) vs AgriVyaan, paired with the Smallholder-first model radar chart.',
};

type CellMark = '✓' | '✕' | '◐' | '—';

interface ComparisonRow {
  capability: string;
  drone: CellMark;
  soil: CellMark;
  weather: CellMark;
  photo: CellMark;
  agrivyaan: CellMark;
}

const ROWS: ComparisonRow[] = [
  { capability: 'Whole-crop coverage', drone: '✓', soil: '✕', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Soil data integration', drone: '✕', soil: '✓', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Weather & ET₀ balance', drone: '◐', soil: '✓', weather: '✓', photo: '◐', agrivyaan: '✓' },
  { capability: 'History & weak-spot memory', drone: '◐', soil: '◐', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Person verification', drone: '◐', soil: '✕', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Farmer language & voice', drone: '✕', soil: '◐', weather: '◐', photo: '✓', agrivyaan: '✓' },
  { capability: 'Offline-capable report', drone: '◐', soil: '✕', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Walk-through action plan', drone: '✕', soil: '✕', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Follow-up check', drone: '—', soil: '◐', weather: '✕', photo: '✕', agrivyaan: '✓' },
  { capability: 'Smallholder DaaS pricing', drone: '✕', soil: '✕', weather: '✓', photo: '✓', agrivyaan: '✓' },
];

const RADAR_AXES = [
  { label: ['Affordable', 'DaaS pricing'], val: 0.92 },
  { label: ['Human', 'verification'], val: 0.95 },
  { label: ['Offline', 'accessibility'], val: 0.94 },
  { label: ['Integrated crop', 'intelligence'], val: 0.92 },
  { label: ['Follow-up', 'monitoring'], val: 0.88 },
];

function markStyle(m: CellMark) {
  if (m === '✓') return { color: '#65D995', fontWeight: 800 };
  if (m === '◐') return { color: '#f0b342', fontWeight: 700 };
  if (m === '✕') return { color: '#7a8f82', fontWeight: 600 };
  return { color: '#5f7367', fontWeight: 600 };
}

export default function WhatWeDidNotFindElsewhereSlide({ active, reducedMotion }: SlideProps) {
  const cx = 150;
  const cy = 128;
  const maxR = 68;
  const n = RADAR_AXES.length;

  const pointAt = (idx: number, ratio: number) => {
    const angle = -Math.PI / 2 + (idx * 2 * Math.PI) / n;
    return [cx + Math.cos(angle) * maxR * ratio, cy + Math.sin(angle) * maxR * ratio] as const;
  };

  const polyPoints = (ratio: number) =>
    RADAR_AXES.map((_, i) => pointAt(i, ratio).map((v) => v.toFixed(1)).join(',')).join(' ');

  const dataPoints = RADAR_AXES.map((ax, i) => pointAt(i, ax.val).map((v) => v.toFixed(1)).join(',')).join(' ');

  return (
    <div
      className="pres-stage-frame"
      style={{
        display: 'flex',
        flexDirection: 'column',
        height: '100%',
        gap: 10,
        background: 'radial-gradient(circle at 80% 18%, rgba(101, 217, 149, 0.10), transparent 52%), #061710',
        color: '#f4faf6',
        borderRadius: 14,
        position: 'relative',
        overflow: 'hidden',
      }}
    >
      {/* Faint abstract topographic contour lines */}
      <svg
        aria-hidden="true"
        viewBox="0 0 1200 680"
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.08, pointerEvents: 'none' }}
      >
        <path d="M-40 160 Q 260 90, 560 180 T 1240 140" fill="none" stroke="#65D995" strokeWidth="1.2" />
        <path d="M-40 280 Q 320 210, 660 300 T 1240 260" fill="none" stroke="#65D995" strokeWidth="1.2" />
        <path d="M-40 420 Q 300 350, 640 440 T 1240 390" fill="none" stroke="#65D995" strokeWidth="1.2" />
        <path d="M-40 550 Q 360 480, 700 570 T 1240 520" fill="none" stroke="#65D995" strokeWidth="1.2" />
      </svg>

      {/* Header */}
      <div style={{ position: 'relative', zIndex: 1 }}>
        <span
          style={{
            display: 'inline-block',
            fontSize: '0.68rem',
            fontWeight: 700,
            letterSpacing: '0.08em',
            padding: '3px 10px',
            borderRadius: 999,
            background: 'rgba(101, 217, 149, 0.12)',
            color: '#65D995',
            border: '1px solid rgba(101, 217, 149, 0.35)',
          }}
        >
          CAPABILITY COMPARISON
        </span>
        <h2
          style={{
            margin: '4px 0 0',
            fontSize: 'clamp(1.45rem, 2.5vw, 2.2rem)',
            fontWeight: 800,
            letterSpacing: '-0.02em',
            color: '#ffffff',
          }}
        >
          What we did{' '}
          <span
            style={{
              color: '#65D995',
              borderBottom: '3px solid #f0b342',
              paddingBottom: 1,
            }}
          >
            NOT
          </span>{' '}
          find elsewhere
        </h2>
      </div>

      {/* Main Content: 78% Table + 22% Radar Panel */}
      <div
        style={{
          position: 'relative',
          zIndex: 1,
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 78fr) minmax(0, 24fr)',
          gap: 14,
          alignItems: 'stretch',
        }}
      >
        {/* Left: Comparison Table */}
        <div
          style={{
            background: 'rgba(10, 31, 21, 0.88)',
            border: '1px solid rgba(101, 217, 149, 0.22)',
            borderRadius: 14,
            padding: '10px 14px',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            minHeight: 0,
          }}
        >
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.76rem', tableLayout: 'fixed' }}>
            <thead>
              <tr style={{ borderBottom: '1px solid rgba(101, 217, 149, 0.28)', color: '#a7c4b3', textAlign: 'center' }}>
                <th style={{ textAlign: 'left', padding: '5px 8px', width: '31%', fontWeight: 700 }}>Capability</th>
                <th style={{ padding: '5px 4px', fontWeight: 600 }}>Drone tools</th>
                <th style={{ padding: '5px 4px', fontWeight: 600 }}>Soil sensors</th>
                <th style={{ padding: '5px 4px', fontWeight: 600 }}>Weather apps</th>
                <th style={{ padding: '5px 4px', fontWeight: 600 }}>Photo apps</th>
                <th
                  style={{
                    padding: '5px 6px',
                    fontWeight: 800,
                    color: '#65D995',
                    background: 'rgba(101, 217, 149, 0.12)',
                    borderTopLeftRadius: 8,
                    borderTopRightRadius: 8,
                    borderTop: '1px solid rgba(101, 217, 149, 0.45)',
                    borderLeft: '1px solid rgba(101, 217, 149, 0.35)',
                    borderRight: '1px solid rgba(101, 217, 149, 0.35)',
                  }}
                >
                  AgriVyaan
                </th>
              </tr>
            </thead>
            <tbody>
              {ROWS.map((row, idx) => (
                <tr
                  key={row.capability}
                  style={{
                    borderBottom: idx === ROWS.length - 1 ? 'none' : '1px solid rgba(101, 217, 149, 0.10)',
                    opacity: active ? 1 : 0,
                    transition: reducedMotion ? 'none' : `opacity 260ms ease ${idx * 35}ms`,
                  }}
                >
                  <td style={{ padding: '5.5px 8px', fontWeight: 600, color: '#eaf5ee' }}>{row.capability}</td>
                  <td style={{ textAlign: 'center', fontSize: '0.86rem', ...markStyle(row.drone) }}>{row.drone}</td>
                  <td style={{ textAlign: 'center', fontSize: '0.86rem', ...markStyle(row.soil) }}>{row.soil}</td>
                  <td style={{ textAlign: 'center', fontSize: '0.86rem', ...markStyle(row.weather) }}>{row.weather}</td>
                  <td style={{ textAlign: 'center', fontSize: '0.86rem', ...markStyle(row.photo) }}>{row.photo}</td>
                  <td
                    style={{
                      textAlign: 'center',
                      fontSize: '0.92rem',
                      ...markStyle(row.agrivyaan),
                      background: 'rgba(101, 217, 149, 0.10)',
                      borderLeft: '1px solid rgba(101, 217, 149, 0.35)',
                      borderRight: '1px solid rgba(101, 217, 149, 0.35)',
                      borderBottom: idx === ROWS.length - 1 ? '1px solid rgba(101, 217, 149, 0.45)' : undefined,
                      borderBottomLeftRadius: idx === ROWS.length - 1 ? 8 : 0,
                      borderBottomRightRadius: idx === ROWS.length - 1 ? 8 : 0,
                    }}
                  >
                    {row.agrivyaan}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div style={{ display: 'flex', gap: 16, fontSize: '0.7rem', color: '#a7c4b3', paddingTop: 6, borderTop: '1px solid rgba(101, 217, 149, 0.14)' }}>
            <span><b style={{ color: '#65D995' }}>✓</b> Available</span>
            <span><b style={{ color: '#7a8f82' }}>✕</b> Not available</span>
            <span><b style={{ color: '#f0b342' }}>◐</b> Partial / limited</span>
          </div>
        </div>

        {/* Right: Smallholder-first model radar chart */}
        <div
          style={{
            background: 'rgba(10, 31, 21, 0.88)',
            border: '1px solid rgba(101, 217, 149, 0.22)',
            borderRadius: 14,
            padding: '12px 10px',
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'space-between',
            minHeight: 0,
          }}
        >
          <div style={{ fontSize: '0.84rem', fontWeight: 700, color: '#ffffff', textAlign: 'center' }}>
            Smallholder-first model
          </div>

          <svg viewBox="0 0 300 256" style={{ width: '100%', maxHeight: '100%', overflow: 'visible' }} role="img" aria-label="Smallholder-first model radar chart">
            {[0.33, 0.66, 1.0].map((r) => (
              <polygon key={r} points={polyPoints(r)} fill="none" stroke="rgba(101, 217, 149, 0.18)" strokeWidth="1" />
            ))}
            {RADAR_AXES.map((_, i) => {
              const [px, py] = pointAt(i, 1.0);
              return <line key={i} x1={cx} y1={cy} x2={px} y2={py} stroke="rgba(101, 217, 149, 0.18)" strokeWidth="1" />;
            })}
            <polygon
              points={dataPoints}
              fill="rgba(101, 217, 149, 0.24)"
              stroke="#65D995"
              strokeWidth="2.2"
              style={{
                transition: reducedMotion ? 'none' : 'all 420ms ease',
              }}
            />
            {RADAR_AXES.map((ax, i) => {
              const [px, py] = pointAt(i, ax.val);
              const [lx, ly] = pointAt(i, 1.32);
              const anchor = Math.abs(lx - cx) < 12 ? 'middle' : lx > cx ? 'start' : 'end';
              return (
                <g key={ax.label.join(' ')}>
                  <circle cx={px} cy={py} r="3.5" fill="#65D995" />
                  <text x={lx} y={ly - 4} textAnchor={anchor} fontSize="9.8" fontWeight="600" fill="#d7ebe0">
                    {ax.label.map((line, li) => (
                      <tspan key={line} x={lx} dy={li === 0 ? 0 : 11}>
                        {line}
                      </tspan>
                    ))}
                  </text>
                </g>
              );
            })}
          </svg>

          <div style={{ fontSize: '0.68rem', color: '#9ab8a8', textAlign: 'center', lineHeight: 1.35 }}>
            Built for 1–2 ha farms with offline reports &amp; human review.
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Capability comparison across public product specs (verified 2026)."
      />
    </div>
  );
}
