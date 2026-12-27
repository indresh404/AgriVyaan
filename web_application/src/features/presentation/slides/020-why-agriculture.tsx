import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react';
import { motion } from 'motion/react';
import { ExternalLink, RotateCcw } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { MOTION } from '../theme/motion';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Why Agriculture?',
  steps: 6,
  adSeconds: 18,
  ad: 'full',
  sources: [
    'agri_workforce_share',
    'census_2015_small_marginal_share',
    'census_2015_total_holdings',
    'census_2015_avg_holding',
  ],
  notes:
    'Slide 2 (2.1–2.6): Why agriculture in India — food security, population (+66.3%) vs stagnant net area sown (-2.7%), 26.31 Cr agricultural workers (55/100 workers, Census 2011), 86.08% small & marginal holdings (Agri Census 2015-16), and football pitch land-size analogy.',
};

// ---------------------------------------------------------------------------
// Solid-colour card system + shared motion helpers (no gradient card boxes)
// ---------------------------------------------------------------------------
const SOLID_CARD: CSSProperties = {
  background: 'var(--surface-solid)',
  border: '1px solid var(--border)',
  borderRadius: 'var(--pres-radius)',
  boxShadow: 'var(--shadow-sm)',
};

/** Flat, solid tinted card surface — colour-mix resolves to a single solid colour. */
function tintCard(color: string, pct = 9): CSSProperties {
  return {
    ...SOLID_CARD,
    background: `color-mix(in srgb, ${color} ${pct}%, var(--surface-solid))`,
    borderColor: `color-mix(in srgb, ${color} 40%, var(--border))`,
  };
}

const EASE_OUT = MOTION.easeOut;

function Reveal({
  children,
  active,
  reducedMotion,
  delay = 0,
  style,
  className,
}: {
  children: ReactNode;
  active: boolean;
  reducedMotion: boolean;
  delay?: number;
  style?: CSSProperties;
  className?: string;
}) {
  return (
    <motion.div
      className={className}
      style={style}
      initial={reducedMotion ? false : { opacity: 0, y: 16 }}
      animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 16 }}
      transition={{ duration: reducedMotion ? 0 : 0.55, delay: reducedMotion ? 0 : delay, ease: EASE_OUT }}
    >
      {children}
    </motion.div>
  );
}

const SLIDE2_CSS = `
  @keyframes slide2FadeUp {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .slide2-stage-enter {
    animation: slide2FadeUp 420ms cubic-bezier(0.22, 1, 0.36, 1) both;
  }
  @keyframes s2March {
    to { stroke-dashoffset: -24; }
  }
  .s2-march {
    animation: s2March 2.2s linear infinite;
  }
  .s2-nav-btn {
    transition: background 180ms ease, color 180ms ease, border-color 180ms ease, transform 180ms ease;
  }
  .s2-nav-btn:not([aria-selected="true"]):hover {
    transform: translateY(-1px);
    border-color: var(--accent);
    color: var(--accent);
  }
  .s2-replay {
    transition: background 180ms ease, transform 180ms ease;
  }
  .s2-replay:hover {
    transform: translateY(-1px);
    background: color-mix(in srgb, var(--accent) 24%, transparent);
  }
  @media (prefers-reduced-motion: reduce) {
    .slide2-stage-enter, .s2-march { animation: none !important; }
    .s2-nav-btn:hover, .s2-replay:hover { transform: none !important; }
  }
`;

interface SourceTag {
  label: string;
  url: string;
  year?: string;
}

function SourceTagBar({ tags, note }: { tags: SourceTag[]; note?: string }) {
  return (
    <div
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 6,
        marginTop: 8,
        paddingTop: 8,
        borderTop: '1px solid var(--border)',
      }}
    >
      <span style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--subtle)' }}>
        Sources:
      </span>
      {tags.map((tag) => (
        <a
          key={tag.label}
          href={tag.url}
          target="_blank"
          rel="noopener noreferrer"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: 4,
            fontSize: '0.69rem',
            fontWeight: 600,
            padding: '2px 8px',
            borderRadius: 999,
            background: 'rgba(108, 212, 130, 0.10)',
            border: '1px solid var(--border)',
            color: 'var(--accent)',
            textDecoration: 'none',
          }}
        >
          <span>{tag.label}{tag.year ? ` (${tag.year})` : ''}</span>
          <ExternalLink size={10} />
        </a>
      ))}
      {note && (
        <span style={{ fontSize: '0.68rem', color: 'var(--subtle)', marginLeft: 'auto' }}>
          {note}
        </span>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2.1 Decorative 2D graphics
// ---------------------------------------------------------------------------
function PopulationBarsGraphic({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const bars = [36, 50, 66, 84, 102];
  return (
    <svg viewBox="0 0 200 120" style={{ width: '100%', height: '100%', maxHeight: 190 }} aria-hidden="true">
      <line x1="14" y1="108" x2="186" y2="108" stroke="var(--border-strong)" strokeWidth="1.5" />
      {bars.map((h, i) => (
        <motion.rect
          key={i}
          x={22 + i * 32}
          y={108 - h}
          width="20"
          height={h}
          rx="4"
          fill="var(--bad)"
          fillOpacity={0.32 + i * 0.14}
          style={{ transformBox: 'fill-box', transformOrigin: 'center bottom' }}
          initial={reducedMotion ? false : { scaleY: 0 }}
          animate={active ? { scaleY: 1 } : { scaleY: 0 }}
          transition={{ duration: reducedMotion ? 0 : 0.6, delay: reducedMotion ? 0 : 0.12 + i * 0.09, ease: EASE_OUT }}
        />
      ))}
      <motion.path
        d="M 30 58 C 62 50, 78 40, 100 30 S 140 18, 172 12"
        fill="none"
        stroke="var(--bad)"
        strokeWidth="2.5"
        strokeLinecap="round"
        initial={reducedMotion ? false : { pathLength: 0 }}
        animate={active ? { pathLength: 1 } : { pathLength: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.9, delay: reducedMotion ? 0 : 0.5, ease: EASE_OUT }}
      />
      <motion.path
        d="M 163 5 L 172 12 L 163 19"
        fill="none"
        stroke="var(--bad)"
        strokeWidth="2.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={reducedMotion ? false : { opacity: 0 }}
        animate={active ? { opacity: 1 } : { opacity: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.3, delay: reducedMotion ? 0 : 1.2 }}
      />
    </svg>
  );
}

function SproutGraphic({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  return (
    <svg viewBox="0 0 200 120" style={{ width: '100%', height: '100%', maxHeight: 190 }} aria-hidden="true">
      <motion.circle
        cx="158"
        cy="34"
        r="11"
        fill="var(--warn)"
        fillOpacity={0.22}
        stroke="var(--warn)"
        strokeWidth="2"
        initial={reducedMotion ? false : { scale: 0, opacity: 0 }}
        animate={active ? { scale: 1, opacity: 1 } : { scale: 0, opacity: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.5, delay: reducedMotion ? 0 : 0.1, ease: EASE_OUT }}
        style={{ transformBox: 'fill-box', transformOrigin: 'center' }}
      />
      <motion.path
        d="M 24 103 H 176"
        fill="none"
        stroke="var(--border-strong)"
        strokeWidth="2.5"
        strokeLinecap="round"
        initial={reducedMotion ? false : { pathLength: 0 }}
        animate={active ? { pathLength: 1 } : { pathLength: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.7, delay: reducedMotion ? 0 : 0.05, ease: EASE_OUT }}
      />
      <motion.path
        d="M 100 102 C 100 80, 97 62, 100 40"
        fill="none"
        stroke="var(--ok)"
        strokeWidth="4"
        strokeLinecap="round"
        initial={reducedMotion ? false : { pathLength: 0 }}
        animate={active ? { pathLength: 1 } : { pathLength: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.75, delay: reducedMotion ? 0 : 0.15, ease: EASE_OUT }}
      />
      <motion.path
        d="M 100 68 C 84 66, 70 56, 67 39 C 86 39, 98 50, 100 68 Z"
        fill="var(--ok)"
        fillOpacity={0.85}
        style={{ transformBox: 'fill-box', transformOrigin: 'right bottom' }}
        initial={reducedMotion ? false : { scale: 0 }}
        animate={active ? { scale: 1 } : { scale: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.5, delay: reducedMotion ? 0 : 0.55, ease: EASE_OUT }}
      />
      <motion.path
        d="M 100 68 C 116 66, 130 56, 133 39 C 114 39, 102 50, 100 68 Z"
        fill="var(--ok)"
        fillOpacity={0.7}
        style={{ transformBox: 'fill-box', transformOrigin: 'left bottom' }}
        initial={reducedMotion ? false : { scale: 0 }}
        animate={active ? { scale: 1 } : { scale: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.5, delay: reducedMotion ? 0 : 0.68, ease: EASE_OUT }}
      />
    </svg>
  );
}

function HoldingGridGraphic({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  return (
    <svg viewBox="0 0 200 120" style={{ width: '100%', height: '100%', maxHeight: 190 }} aria-hidden="true">
      {Array.from({ length: 100 }, (_, i) => {
        const col = i % 10;
        const row = Math.floor(i / 10);
        const filled = i < 86;
        return (
          <motion.rect
            key={i}
            x={16.5 + col * 17}
            y={12 + row * 10}
            width="14"
            height="7"
            rx="2"
            fill={filled ? 'var(--ok)' : 'none'}
            stroke={filled ? 'none' : 'var(--border-strong)'}
            strokeWidth="1"
            initial={reducedMotion ? false : { opacity: 0, scale: 0.4 }}
            animate={active ? { opacity: filled ? 1 : 0.55, scale: 1 } : { opacity: 0, scale: 0.4 }}
            transition={{ duration: reducedMotion ? 0 : 0.3, delay: reducedMotion ? 0 : i * 0.011, ease: EASE_OUT }}
            style={{ transformBox: 'fill-box', transformOrigin: 'center' }}
          />
        );
      })}
    </svg>
  );
}

function MiniTrend({
  color,
  down = false,
  active,
  reducedMotion,
}: {
  color: string;
  down?: boolean;
  active: boolean;
  reducedMotion: boolean;
}) {
  const line = down ? 'M 6 12 L 20 14 L 34 15 L 58 22' : 'M 6 28 L 20 24 L 34 17 L 58 7';
  const head = down ? 'M 49 20 L 58 22 L 56 13' : 'M 49 8 L 58 7 L 57 16';
  return (
    <svg viewBox="0 0 64 36" style={{ width: 58, height: 32, flexShrink: 0 }} aria-hidden="true">
      <motion.path
        d={line}
        fill="none"
        stroke={color}
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={reducedMotion ? false : { pathLength: 0 }}
        animate={active ? { pathLength: 1 } : { pathLength: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.8, delay: reducedMotion ? 0 : 0.2, ease: EASE_OUT }}
      />
      <motion.path
        d={head}
        fill="none"
        stroke={color}
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={reducedMotion ? false : { opacity: 0 }}
        animate={active ? { opacity: 1 } : { opacity: 0 }}
        transition={{ duration: reducedMotion ? 0 : 0.25, delay: reducedMotion ? 0 : 0.9 }}
      />
    </svg>
  );
}

function MiniWorkerBars({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const heights = [32, 32, 32, 32, 32, 18, 11, 11, 11, 11];
  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', gap: 3, height: 32, flexShrink: 0 }} aria-hidden="true">
      {heights.map((h, i) => (
        <motion.span
          key={i}
          initial={reducedMotion ? false : { opacity: 0, scaleY: 0.2 }}
          animate={active ? { opacity: i < 5 ? 1 : i === 5 ? 0.6 : 0.4, scaleY: 1 } : { opacity: 0, scaleY: 0.2 }}
          transition={{ duration: reducedMotion ? 0 : 0.32, delay: reducedMotion ? 0 : i * 0.05, ease: EASE_OUT }}
          style={{
            display: 'block',
            width: 5,
            height: h,
            borderRadius: 2,
            transformOrigin: 'center bottom',
            background: i < 6 ? 'var(--ok)' : 'var(--border-strong)',
          }}
        />
      ))}
    </div>
  );
}

function MiniProgress({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  return (
    <div style={{ width: 58, height: 32, display: 'flex', alignItems: 'center', flexShrink: 0 }} aria-hidden="true">
      <div
        style={{
          position: 'relative',
          width: 58,
          height: 10,
          borderRadius: 999,
          background: 'var(--bg-elevated)',
          border: '1px solid var(--border)',
          overflow: 'hidden',
        }}
      >
        <motion.div
          initial={reducedMotion ? false : { width: '0%' }}
          animate={active ? { width: '86%' } : { width: '0%' }}
          transition={{ duration: reducedMotion ? 0 : 0.95, delay: reducedMotion ? 0 : 0.2, ease: EASE_OUT }}
          style={{ height: '100%', background: 'var(--ok)', borderRadius: 999 }}
        />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2.2 Data: Population vs Net Area Sown (1990–2023-24)
// ---------------------------------------------------------------------------
const POP_LAND_SERIES = [
  { label: '1990–91', yearNum: 1990, popCr: 86.50, netHaM: 142.87 },
  { label: '2000–01', yearNum: 2000, popCr: 105.79, netHaM: 141.34 },
  { label: '2010–11', yearNum: 2010, popCr: 124.35, netHaM: 141.37 },
  { label: '2020–21', yearNum: 2020, popCr: 140.26, netHaM: 141.54 },
  { label: '2021–22', yearNum: 2021, popCr: 141.42, netHaM: 141.01 },
  { label: '2022–23', yearNum: 2022, popCr: 142.54, netHaM: 140.71 },
  { label: '2023–24', yearNum: 2023, popCr: 143.81, netHaM: 138.99 },
].map((d) => ({
  ...d,
  popIdx: (d.popCr / 86.50) * 100,
  landIdx: (d.netHaM / 142.87) * 100,
}));

function AnimatedPopulationLandChart({
  active,
  reducedMotion,
}: {
  active: boolean;
  reducedMotion: boolean;
}) {
  const [progress, setProgress] = useState(reducedMotion ? 1 : 0);
  const [runKey, setRunKey] = useState(0);
  const rafRef = useRef<number | null>(null);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setProgress(1);
      return;
    }
    if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
    setProgress(0);
    const duration = 4200;
    let start: number | null = null;
    const tick = (now: number) => {
      if (start === null) start = now;
      const t = Math.max(0, Math.min(1, (now - start) / duration));
      // Smooth ease-in-out over the full timeline, then settle gently at 2023-24
      const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
      setProgress(eased);
      if (t < 1) {
        rafRef.current = requestAnimationFrame(tick);
      } else {
        rafRef.current = null;
      }
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [active, reducedMotion, runKey]);

  // Interpolate current values along the 7-point curve (always clamped to valid bounds)
  const safeProgress = Math.max(0, Math.min(1, Number.isFinite(progress) ? progress : 0));
  const n = POP_LAND_SERIES.length;
  const exactIdx = safeProgress * (n - 1);
  const i0 = Math.max(0, Math.min(n - 1, Math.floor(exactIdx)));
  const i1 = Math.max(0, Math.min(n - 1, i0 + 1));
  const frac = Math.max(0, Math.min(1, exactIdx - i0));
  const p0 = POP_LAND_SERIES[i0];
  const p1 = POP_LAND_SERIES[i1];

  const curYear = Math.round(p0.yearNum + (p1.yearNum - p0.yearNum) * frac);
  const curPop = p0.popCr + (p1.popCr - p0.popCr) * frac;
  const curLand = p0.netHaM + (p1.netHaM - p0.netHaM) * frac;
  const curPopIdx = p0.popIdx + (p1.popIdx - p0.popIdx) * frac;
  const curLandIdx = p0.landIdx + (p1.landIdx - p0.landIdx) * frac;
  const curPopPct = curPopIdx - 100;
  const curLandPct = curLandIdx - 100;

  // SVG coordinates
  const W = 960;
  const H = 256;
  const pad = { l: 58, r: 34, t: 20, b: 38 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;
  const minY = 90;
  const maxY = 175;
  const minX = 1990;
  const maxX = 2023;

  const xOf = (yr: number) => pad.l + ((yr - minX) / (maxX - minX)) * plotW;
  const yOf = (val: number) => pad.t + plotH - ((val - minY) / (maxY - minY)) * plotH;

  const curX = xOf(p0.yearNum + (p1.yearNum - p0.yearNum) * frac);
  const curPopY = yOf(curPopIdx);
  const curLandY = yOf(curLandIdx);
  const baseLineY = H - pad.b;

  const ptsFor = (key: 'popIdx' | 'landIdx') => {
    const pts: { x: number; y: number }[] = [];
    for (let i = 0; i <= i0; i++) {
      pts.push({ x: xOf(POP_LAND_SERIES[i].yearNum), y: yOf(POP_LAND_SERIES[i][key]) });
    }
    if (frac > 0 && i1 !== i0) {
      const ix = p0.yearNum + (p1.yearNum - p0.yearNum) * frac;
      const iy = p0[key] + (p1[key] - p0[key]) * frac;
      pts.push({ x: xOf(ix), y: yOf(iy) });
    }
    return pts;
  };
  const toLine = (pts: { x: number; y: number }[]) =>
    pts.map((pt, idx) => `${idx === 0 ? 'M' : 'L'} ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`).join(' ');
  const toArea = (pts: { x: number; y: number }[]) =>
    pts.length === 0
      ? ''
      : `${toLine(pts)} L ${pts[pts.length - 1].x.toFixed(1)} ${baseLineY.toFixed(1)} L ${pts[0].x.toFixed(1)} ${baseLineY.toFixed(1)} Z`;

  const popPts = ptsFor('popIdx');
  const landPts = ptsFor('landIdx');
  const popPath = toLine(popPts);
  const landPath = toLine(landPts);
  const popAreaPath = toArea(popPts);
  const landAreaPath = toArea(landPts);
  const gapPath =
    popPts.length > 1 && landPts.length > 1
      ? `${toLine(popPts)} ${[...landPts].reverse().map((pt) => `L ${pt.x.toFixed(1)} ${pt.y.toFixed(1)}`).join(' ')} Z`
      : '';

  const labelOnLeft = curX > W - pad.r - 170;
  const popLabelX = curX + (labelOnLeft ? -10 : 10);
  const landLabelX = curX + (labelOnLeft ? -10 : 10);
  const popAnchor = labelOnLeft ? 'end' : 'start';
  const landLabelAbove = curLandY + 18 > baseLineY - 2;
  const landLabelY = curLandY + (landLabelAbove ? -10 : 18);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%', minHeight: 0 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <div style={{ fontSize: '0.96rem', fontWeight: 700, color: 'var(--text)' }}>
            India&apos;s Population vs Net Area Sown (Index: 1990 / 1990–91 = 100)
          </div>
          <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
            Live animated trajectory · 1990–91 to 2023–24
          </div>
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <span
            className="tabular-nums"
            style={{
              fontSize: '0.82rem',
              fontWeight: 700,
              padding: '4px 10px',
              borderRadius: 999,
              background: 'var(--bg-elevated)',
              border: '1px solid var(--border-strong)',
              color: 'var(--text)',
            }}
          >
            Year: {curYear}
          </span>
          <button
            type="button"
            className="s2-replay"
            onClick={() => setRunKey((k) => k + 1)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              fontSize: '0.75rem',
              fontWeight: 600,
              padding: '4px 10px',
              borderRadius: 999,
              background: 'color-mix(in srgb, var(--accent) 14%, var(--surface-solid))',
              border: '1px solid var(--border-strong)',
              color: 'var(--accent)',
              cursor: 'pointer',
            }}
          >
            <RotateCcw size={12} /> Replay
          </button>
        </div>
      </div>

      {/* Live Changing Value Cards — solid colour surfaces */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
        <div style={{ ...tintCard('var(--bad)', 10), padding: '9px 13px' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Population (Red Line)
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--text)', lineHeight: 1.2 }}>
            {curPop.toFixed(2)} Cr
          </div>
          <div className="tabular-nums" style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--bad)' }}>
            +{curPopPct.toFixed(1)}% since 1990 (Index {curPopIdx.toFixed(1)})
          </div>
        </div>

        <div style={{ ...tintCard('var(--ok)', 10), padding: '9px 13px' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Net Area Sown (Green Line)
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--text)', lineHeight: 1.2 }}>
            {curLand.toFixed(2)} M ha
          </div>
          <div className="tabular-nums" style={{ fontSize: '0.76rem', fontWeight: 700, color: curLandPct < 0 ? 'var(--warn)' : 'var(--ok)' }}>
            {curLandPct >= 0 ? '+' : ''}{curLandPct.toFixed(1)}% since 1990–91 (Index {curLandIdx.toFixed(1)})
          </div>
        </div>

        <div style={{ ...tintCard('var(--warn)', 8), padding: '9px 13px' }}>
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Land Pressure Gap
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.4rem', fontWeight: 800, color: 'var(--warn)', lineHeight: 1.2 }}>
            {(curPopIdx - curLandIdx).toFixed(1)} pts
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--subtle)' }}>
            More food needed from relatively fixed land
          </div>
        </div>
      </div>

      {/* SVG Animated Chart */}
      <div style={{ ...SOLID_CARD, padding: '10px 12px', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
        <div style={{ flex: 1, minHeight: 0 }}>
          <svg
            viewBox={`0 0 ${W} ${H}`}
            preserveAspectRatio="xMidYMid meet"
            style={{ width: '100%', height: '100%', display: 'block', overflow: 'visible' }}
            role="img"
            aria-label="Animated indexed line chart comparing India's population (+66.3%) vs net area sown (-2.7%) from 1990 to 2023-24."
          >
            {/* Horizontal gridlines */}
            {[100, 120, 140, 160].map((val) => {
              const yy = yOf(val);
              return (
                <g key={val}>
                  <line x1={pad.l} y1={yy} x2={W - pad.r} y2={yy} stroke="var(--chart-grid)" strokeDasharray={val === 100 ? '4 4' : undefined} />
                  <text x={pad.l - 8} y={yy + 4} textAnchor="end" fontSize="11" fill="var(--subtle)" className="tabular-nums">
                    {val}
                  </text>
                </g>
              );
            })}

            {/* X-axis ticks */}
            {POP_LAND_SERIES.filter((_, idx) => idx !== 4 && idx !== 5).map((pt) => {
              const xx = xOf(pt.yearNum);
              return (
                <g key={pt.label}>
                  <line x1={xx} y1={pad.t} x2={xx} y2={baseLineY} stroke="var(--chart-grid)" />
                  <text x={xx} y={baseLineY + 18} textAnchor="middle" fontSize="11" fill="var(--muted)" className="tabular-nums">
                    {pt.label}
                  </text>
                </g>
              );
            })}

            {/* Axes */}
            <line x1={pad.l} y1={pad.t} x2={pad.l} y2={baseLineY} stroke="var(--chart-axis)" strokeWidth={1.5} />
            <line x1={pad.l} y1={baseLineY} x2={W - pad.r} y2={baseLineY} stroke="var(--chart-axis)" strokeWidth={1.5} />

            {/* Solid-colour area fills (no gradients) */}
            <path d={popAreaPath} fill="var(--bad)" fillOpacity={0.13} />
            <path d={landAreaPath} fill="var(--ok)" fillOpacity={0.12} />
            {gapPath && <path d={gapPath} fill="var(--warn)" fillOpacity={0.14} />}

            {/* Moving vertical cursor line */}
            <line x1={curX} y1={pad.t} x2={curX} y2={baseLineY} stroke="var(--border-strong)" strokeDasharray="3 3" />

            {/* Animated Paths */}
            <path d={landPath} fill="none" stroke="var(--ok)" strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
            <path d={popPath} fill="none" stroke="var(--bad)" strokeWidth={3.8} strokeLinecap="round" strokeLinejoin="round" />

            {/* Completed point markers */}
            {POP_LAND_SERIES.map((pt, idx) => {
              if (idx > i0) return null;
              return (
                <g key={pt.label}>
                  <circle cx={xOf(pt.yearNum)} cy={yOf(pt.popIdx)} r={3.6} fill="var(--bad)" />
                  <circle cx={xOf(pt.yearNum)} cy={yOf(pt.landIdx)} r={3.6} fill="var(--ok)" />
                </g>
              );
            })}

            {/* Live moving head dots & labels */}
            <motion.circle
              cx={curX}
              cy={curPopY}
              fill="var(--bad)"
              initial={false}
              animate={reducedMotion ? { r: 10, opacity: 0.2 } : { r: [8, 18], opacity: [0.36, 0] }}
              transition={reducedMotion ? { duration: 0 } : { duration: 1.6, repeat: Infinity, ease: 'easeOut' }}
            />
            <circle cx={curX} cy={curPopY} r={6} fill="var(--bad)" stroke="var(--surface-solid)" strokeWidth={2} />
            <text x={popLabelX} y={curPopY - 10} textAnchor={popAnchor} fontSize="11.5" fontWeight="700" fill="var(--bad)" className="tabular-nums">
              Pop {curPopIdx.toFixed(1)} ({curPop.toFixed(1)} Cr)
            </text>

            <motion.circle
              cx={curX}
              cy={curLandY}
              fill="var(--ok)"
              initial={false}
              animate={reducedMotion ? { r: 10, opacity: 0.2 } : { r: [8, 18], opacity: [0.36, 0] }}
              transition={reducedMotion ? { duration: 0 } : { duration: 1.6, repeat: Infinity, ease: 'easeOut', delay: 0.4 }}
            />
            <circle cx={curX} cy={curLandY} r={6} fill="var(--ok)" stroke="var(--surface-solid)" strokeWidth={2} />
            <text x={landLabelX} y={landLabelY} textAnchor={popAnchor} fontSize="11.5" fontWeight="700" fill="var(--ok)" className="tabular-nums">
              Land {curLandIdx.toFixed(1)} ({curLand.toFixed(1)} M ha)
            </text>
          </svg>
        </div>

        {/* Manual Scrubber */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <span style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 600 }}>Scrub timeline:</span>
          <input
            type="range"
            min={0}
            max={1000}
            value={Math.round(safeProgress * 1000)}
            onChange={(e) => {
              if (rafRef.current !== null) {
                cancelAnimationFrame(rafRef.current);
                rafRef.current = null;
              }
              setProgress(Number(e.target.value) / 1000);
            }}
            aria-label="Scrub population vs net area sown timeline"
            style={{ flex: 1, accentColor: 'var(--accent)' }}
          />
          <span style={{ fontSize: '0.72rem', color: 'var(--subtle)' }}>
            Net area sown = physical land cultivated at least once/year (counted once).
          </span>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'World Bank – India Population (SP.POP.TOTL)', url: 'https://data.worldbank.org/indicator/SP.POP.TOTL?locations=IN', year: '1990–2023' },
          { label: 'GoI Land Use Statistics 2023–24', url: 'https://desagri.gov.in/wp-content/uploads/2025/07/LUS-2023-24-to-be-printed-Uploaded.pdf#page=22', year: '2023–24' },
          { label: 'GoI Land Use Statistics 2024–25 (Fig 15)', url: 'https://desagri.gov.in/wp-content/uploads/2026/06/LUS-2024-25.pdf#page=86', year: '2024–25' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2.3 Workforce Pie + 100-Worker Pictogram
// ---------------------------------------------------------------------------
function WorkforceStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [sweep, setSweep] = useState(reducedMotion ? 100 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setSweep(100);
      return;
    }
    setSweep(0);
    const start = performance.now();
    const duration = 1900;
    let raf = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setSweep(eased * 100);
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [active, reducedMotion]);

  // Donut segments: Cultivators 24.7%, Agri Labourers 30.0%, Other 45.4%
  const R = 64;
  const C = 2 * Math.PI * R;
  const segs = [
    { label: 'Cultivators', cr: '11.88 Cr', pct: 24.7, color: 'var(--ok)', desc: 'Cultivating owned or tenanted land' },
    { label: 'Agricultural labourers', cr: '14.43 Cr', pct: 30.0, color: 'var(--bad)', desc: 'Working on others’ land for wages' },
    { label: 'Other workers', cr: '21.08 Cr', pct: 45.4, color: 'var(--muted)', desc: 'Non-agricultural sectors' },
  ];
  const shownPct = Math.min(sweep, 54.6);
  let acc = 0;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%', minHeight: 0 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.05fr) minmax(0, 1.25fr)', gap: 14, flex: 1, minHeight: 0 }}>
        {/* Left: Donut Chart + Categories */}
        <div style={{ ...SOLID_CARD, padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 8, minHeight: 0 }}>
          <div>
            <div style={{ fontSize: '0.94rem', fontWeight: 700 }}>India&apos;s Agricultural Workforce (Census 2011)</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
              Total workers: <b>48.19 Cr</b> · Agricultural workers: <b style={{ color: 'var(--ok)' }}>26.31 Cr (54.6%)</b>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 18, margin: '6px 0' }}>
            <svg width="158" height="158" viewBox="0 0 160 160" style={{ flexShrink: 0 }} role="img" aria-label="Workforce distribution pie chart: 24.7% cultivators, 30.0% agricultural labourers, 45.4% other workers.">
              <circle cx="80" cy="80" r={R} fill="none" stroke="var(--border)" strokeWidth="24" opacity={0.55} />
              <g transform="rotate(-90 80 80)">
                {segs.map((s) => {
                  const start = acc;
                  const visible = Math.max(0, Math.min(s.pct, sweep - start));
                  const len = (visible / 100) * C;
                  const offset = -(start / 100) * C;
                  acc += s.pct;
                  return (
                    <circle
                      key={s.label}
                      cx="80"
                      cy="80"
                      r={R}
                      fill="none"
                      stroke={s.color}
                      strokeWidth="24"
                      strokeDasharray={`${len} ${C}`}
                      strokeDashoffset={offset}
                    />
                  );
                })}
              </g>
              <text x="80" y="76" textAnchor="middle" fontSize="21" fontWeight="800" fill="var(--ok)" className="tabular-nums">
                {shownPct.toFixed(1)}%
              </text>
              <text x="80" y="95" textAnchor="middle" fontSize="10" fill="var(--muted)">
                Agri workforce
              </text>
            </svg>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1, minWidth: 0 }}>
              {segs.map((s) => (
                <div key={s.label} style={{ display: 'flex', alignItems: 'flex-start', gap: 8 }}>
                  <span style={{ width: 10, height: 10, borderRadius: 3, background: s.color, marginTop: 4, flexShrink: 0 }} />
                  <div>
                    <div style={{ fontSize: '0.80rem', fontWeight: 700 }}>
                      {s.label}: <span className="tabular-nums">{s.cr}</span> ({s.pct}%)
                    </div>
                    <div style={{ fontSize: '0.70rem', color: 'var(--subtle)' }}>{s.desc}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
            Percentages are rounded. Cultivators + agricultural labourers = <b>26.31 Cr</b> out of <b>48.19 Cr</b> total workers (Census 2011).
          </div>
        </div>

        {/* Right: 100-Worker Pictogram */}
        <div style={{ ...SOLID_CARD, padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 8, minHeight: 0 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', flexWrap: 'wrap', gap: 8 }}>
            <div>
              <div style={{ fontSize: '0.94rem', fontWeight: 700 }}>Every 100 Workers Analogy (Census 2011)</div>
              <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
                <b style={{ color: 'var(--ok)' }}>55 out of every 100 workers</b> were engaged in agriculture
              </div>
            </div>
            <EvidenceBadge kind="sourced" />
          </div>

          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(10, minmax(0, 1fr))',
              gap: 5,
              margin: '6px 0',
              alignItems: 'center',
              justifyItems: 'center',
            }}
            role="img"
            aria-label="100 worker human pictogram: 25 green cultivators, 30 red agricultural labourers, 45 muted other workers"
          >
            {Array.from({ length: 100 }, (_, i) => {
              const isCultivator = i < 25;
              const isAgri = i < 55;
              const iconColor = isCultivator ? 'var(--ok)' : isAgri ? 'var(--bad)' : 'var(--muted)';
              const targetOpacity = isAgri ? 1 : 0.45;
              return (
                <motion.div
                  key={i}
                  title={isCultivator ? 'Cultivator (~25/100)' : isAgri ? 'Agricultural labourer (~30/100)' : 'Other worker (~45/100)'}
                  initial={reducedMotion ? false : { opacity: 0, scale: 0.4, y: 6 }}
                  animate={active ? { opacity: targetOpacity, scale: 1, y: 0 } : { opacity: 0, scale: 0.4, y: 6 }}
                  transition={{ duration: reducedMotion ? 0 : 0.34, delay: reducedMotion ? 0 : i * 0.013, ease: EASE_OUT }}
                  style={{
                    width: 22,
                    height: 22,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    color: iconColor,
                  }}
                >
                  <svg viewBox="0 0 24 24" width="19" height="19" fill="currentColor" aria-hidden="true">
                    <circle cx="12" cy="6.5" r="3.5" />
                    <path d="M5.5 20.5c0-3.6 2.9-6.5 6.5-6.5s6.5 2.9 6.5 6.5H5.5z" />
                  </svg>
                </motion.div>
              );
            })}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--muted)', flexWrap: 'wrap', gap: 8 }}>
            <span><b style={{ color: 'var(--ok)' }}>● 25</b> Cultivators · <b style={{ color: 'var(--bad)' }}>● 30</b> Agri Labourers · <b>45</b> Others</span>
            <span>
              <b className="tabular-nums" style={{ color: 'var(--text)' }}>{Math.min(55, Math.round(sweep * 0.55))}</b> of 100 <b>workers</b> (Census 2011)
            </span>
          </div>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'GoI PIB – Employment in Agriculture', url: 'https://www.pib.gov.in/newsite/PrintRelease.aspx?lang=2&reg=48&relid=116285', year: 'Census 2011' },
          { label: 'Agricultural Statistics at a Glance 2017 (Table 2.3a)', url: 'https://desagri.gov.in/wp-content/uploads/2021/04/Agricultural-Statistics-at-a-Glance-2017.pdf#page=45', year: '2017' },
          { label: 'Labour Bureau – Census 2011 Workforce', url: 'https://labourbureau.gov.in/uploads/pdf/ILS_202223_Final.pdf#page=18', year: 'Census 2011' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2.4 Operational Holdings Horizontal Bar Chart
// ---------------------------------------------------------------------------
const HOLDINGS_DATA = [
  { cat: 'Marginal', size: 'Below 1 ha', holdingsCr: 10.03, share: 68.45, color: 'var(--ok)', highlight: true },
  { cat: 'Small', size: '1–2 ha', holdingsCr: 2.58, share: 17.62, color: 'var(--ok)', highlight: true },
  { cat: 'Semi-medium', size: '2–4 ha', holdingsCr: 1.40, share: 9.55, color: 'var(--warn)', highlight: false },
  { cat: 'Medium', size: '4–10 ha', holdingsCr: 0.56, share: 3.80, color: 'var(--bad)', highlight: false },
  { cat: 'Large', size: '10 ha & above', holdingsCr: 0.084, share: 0.57, color: 'var(--bad)', highlight: false },
];

function HoldingsStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%', minHeight: 0 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.5fr) minmax(0, 0.9fr)', gap: 14, flex: 1, minHeight: 0 }}>
        <div style={{ ...SOLID_CARD, padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 8, minHeight: 0 }}>
          <div>
            <div style={{ fontSize: '0.94rem', fontWeight: 700 }}>Distribution of Operational Land Holdings in India</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
              Agriculture Census 2015–16 · Total holdings: <b>14.65 Cr</b> · Average holding size: <b>1.08 ha</b>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, margin: '8px 0' }}>
            {HOLDINGS_DATA.map((row, idx) => (
              <div key={row.cat}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.80rem', marginBottom: 4 }}>
                  <span>
                    <b style={{ color: row.highlight ? 'var(--ok)' : 'var(--text)' }}>{row.cat}</b>{' '}
                    <span style={{ color: 'var(--subtle)' }}>({row.size})</span>
                  </span>
                  <span className="tabular-nums" style={{ fontWeight: 700, color: row.color }}>
                    {row.holdingsCr} Cr · {row.share}%
                  </span>
                </div>
                <div style={{ height: 18, borderRadius: 999, background: 'var(--bg-elevated)', overflow: 'hidden', border: '1px solid var(--border)' }}>
                  <motion.div
                    initial={reducedMotion ? false : { width: '0%' }}
                    animate={active ? { width: `${row.share}%` } : { width: '0%' }}
                    transition={{ duration: reducedMotion ? 0 : 0.95, delay: reducedMotion ? 0 : 0.12 + idx * 0.09, ease: EASE_OUT }}
                    style={{
                      height: '100%',
                      background: row.color,
                      borderRadius: 999,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>

          <div style={{ fontSize: '0.72rem', color: 'var(--subtle)' }}>
            Note: Operational holdings are not necessarily identical to individual farmers or landowners.
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 12, minHeight: 0 }}>
          <div style={{ ...tintCard('var(--ok)', 9), padding: 16, flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 6 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
              <span style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>
                Combined Small &amp; Marginal (&lt; 2 ha)
              </span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, margin: '2px 0' }}>
              <svg width="78" height="78" viewBox="0 0 84 84" style={{ flexShrink: 0 }} aria-hidden="true">
                <circle cx="42" cy="42" r="34" fill="none" stroke="var(--border)" strokeWidth="8" />
                <g transform="rotate(-90 42 42)">
                  <motion.circle
                    cx="42"
                    cy="42"
                    r="34"
                    fill="none"
                    stroke="var(--ok)"
                    strokeWidth="8"
                    strokeLinecap="round"
                    initial={reducedMotion ? false : { pathLength: 0 }}
                    animate={active ? { pathLength: 0.8607 } : { pathLength: 0 }}
                    transition={{ duration: reducedMotion ? 0 : 1.05, delay: reducedMotion ? 0 : 0.15, ease: EASE_OUT }}
                  />
                </g>
                <text x="42" y="46" textAnchor="middle" fontSize="13" fontWeight="800" fill="var(--ok)" className="tabular-nums">
                  86%
                </text>
              </svg>
              <div className="tabular-nums" style={{ fontSize: '2.25rem', fontWeight: 800, color: 'var(--ok)', lineHeight: 1.05 }}>
                <CountUp value={86.07} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
              </div>
            </div>
            <div style={{ fontSize: '0.80rem', color: 'var(--text)' }}>
              <b>~86 out of every 100</b> operational holdings in India are small or marginal (&lt; 2 hectares).
            </div>
          </div>

          <div style={{ ...tintCard('var(--bad)', 8), padding: 14 }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase' }}>
              Other Holdings (≥ 2 ha)
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.6rem', fontWeight: 800, color: 'var(--bad)', lineHeight: 1.15 }}>
              13.93%
            </div>
            <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
              Semi-medium (9.55%) + Medium (3.80%) + Large (0.57%)
            </div>
          </div>
        </div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'Agriculture Census 2015–16 (GoI)', url: 'https://hortharyana.gov.in/images/docs/statisticalData/AgriCensus2015-16.pdf#page=7', year: '2015–16' },
          { label: 'NABARD Land Holding Pattern', url: 'https://www.nabard.org/auth/writereaddata/tender/pub_3110250458161868.pdf#page=12', year: '2015–16' },
          { label: 'Agricultural Statistics at a Glance 2022', url: 'https://desagri.gov.in/wp-content/uploads/2023/05/Agricultural-Statistics-at-a-Glance-2022.pdf#page=18', year: '2022' },
        ]}
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2.5 Football Pitch Analogy + Visible Farm Field Photo
// ---------------------------------------------------------------------------
function PitchAnalogyStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const drawPath = (delay: number, duration = 0.55) => ({
    initial: reducedMotion ? false : { pathLength: 0 },
    animate: active ? { pathLength: 1 } : { pathLength: 0 },
    transition: { duration: reducedMotion ? 0 : duration, delay: reducedMotion ? 0 : delay, ease: EASE_OUT },
  });

  const cardEnter = (delay: number) => ({
    initial: reducedMotion ? false : { opacity: 0, y: 14 },
    animate: active ? { opacity: 1, y: 0 } : { opacity: 0, y: 14 },
    transition: { duration: reducedMotion ? 0 : 0.55, delay: reducedMotion ? 0 : delay, ease: EASE_OUT },
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12, height: '100%', minHeight: 0 }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.1fr) minmax(0, 1fr)', gap: 12, flex: 1, minHeight: 0 }}>
        {/* Farm field photo — clearly visible, no dark gradient scrim */}
        <motion.div
          {...cardEnter(0)}
          style={{ ...SOLID_CARD, overflow: 'hidden', display: 'flex', flexDirection: 'column', minHeight: 0 }}
        >
          <div style={{ position: 'relative', flex: 1, minHeight: 0, overflow: 'hidden', background: 'var(--bg-elevated)' }}>
            <motion.img
              src="/assets/survey/hactare_farm.png"
              alt="Aerial photograph of a farm field used as the visual reference for one hectare of farmland"
              initial={reducedMotion ? false : { scale: 1.08 }}
              animate={active ? { scale: 1 } : { scale: 1.08 }}
              transition={{ duration: reducedMotion ? 0 : 1.4, ease: EASE_OUT }}
              style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
            />
            <div
              style={{
                position: 'absolute',
                top: 10,
                left: 10,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                padding: '4px 10px',
                borderRadius: 999,
                background: 'var(--surface-solid)',
                border: '1px solid var(--border-strong)',
                fontSize: '0.70rem',
                fontWeight: 700,
                color: 'var(--text)',
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <span style={{ width: 7, height: 7, borderRadius: 999, background: 'var(--ok)' }} />
              Reference farm field · 1 ha
            </div>
          </div>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: 8,
              padding: '8px 12px',
              borderTop: '1px solid var(--border)',
              background: 'var(--surface-solid)',
              fontSize: '0.72rem',
              color: 'var(--muted)',
            }}
          >
            <span>
              <b style={{ color: 'var(--text)' }}>Farm field reference</b> — 1 hectare = 10,000 m²
            </span>
            <span style={{ whiteSpace: 'nowrap' }}>2.47 acres</span>
          </div>
        </motion.div>

        {/* 2D animated area comparison graphic */}
        <motion.div
          {...cardEnter(0.1)}
          style={{ ...SOLID_CARD, padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 4, minHeight: 0 }}
        >
          <div>
            <div style={{ fontSize: '0.92rem', fontWeight: 700, color: 'var(--text)' }}>1 Hectare vs Football Pitch</div>
            <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>
              FIFA pitch 105 m × 68 m = <b>7,140 m²</b> · area comparison
            </div>
          </div>

          <svg
            viewBox="0 0 420 200"
            preserveAspectRatio="xMidYMid meet"
            style={{ width: '100%', flex: 1, minHeight: 0 }}
            role="img"
            aria-label="Area comparison diagram: one hectare (10,000 square metres) equals about 1.40 standard football pitches of 7,140 square metres each."
          >
            {/* Hectare outer boundary */}
            <motion.rect
              x="10"
              y="26"
              width="400"
              height="164"
              rx="12"
              fill="var(--ok)"
              fillOpacity={0.07}
              stroke="var(--ok)"
              strokeWidth="2"
              strokeDasharray="7 5"
              className="s2-march"
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={active ? { opacity: 1 } : { opacity: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.45, ease: EASE_OUT }}
            />
            <motion.text
              x="20"
              y="18"
              fontSize="11"
              fontWeight="700"
              fill="var(--ok)"
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={active ? { opacity: 1 } : { opacity: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.4, delay: reducedMotion ? 0 : 0.15 }}
            >
              1 HECTARE = 10,000 m² (2.47 acres)
            </motion.text>

            {/* Full football pitch block (solid fills) */}
            <motion.rect
              x="63"
              y="46"
              width="204"
              height="132"
              rx="5"
              fill="var(--ok)"
              fillOpacity={0.3}
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={active ? { opacity: 1 } : { opacity: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.45, delay: reducedMotion ? 0 : 0.25 }}
            />
            <motion.rect
              x="63"
              y="46"
              width="204"
              height="132"
              rx="5"
              fill="none"
              stroke="var(--ok)"
              strokeWidth="2.2"
              {...drawPath(0.2, 0.8)}
            />

            {/* Pitch markings (smooth 2D line draw) */}
            <motion.line x1="165" y1="46" x2="165" y2="178" stroke="rgba(255,255,255,0.82)" strokeWidth="1.4" {...drawPath(0.55, 0.5)} />
            <motion.circle cx="165" cy="112" r="20" fill="none" stroke="rgba(255,255,255,0.82)" strokeWidth="1.4" {...drawPath(0.6, 0.55)} />
            <motion.circle
              cx="165"
              cy="112"
              r="2"
              fill="rgba(255,255,255,0.9)"
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={active ? { opacity: 1 } : { opacity: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.3, delay: reducedMotion ? 0 : 0.75 }}
            />
            <motion.rect x="63" y="81" width="26" height="62" fill="none" stroke="rgba(255,255,255,0.82)" strokeWidth="1.4" {...drawPath(0.65, 0.5)} />
            <motion.rect x="241" y="81" width="26" height="62" fill="none" stroke="rgba(255,255,255,0.82)" strokeWidth="1.4" {...drawPath(0.7, 0.5)} />
            <motion.rect x="63" y="97" width="10" height="30" fill="none" stroke="rgba(255,255,255,0.82)" strokeWidth="1.4" {...drawPath(0.75, 0.4)} />
            <motion.rect x="257" y="97" width="10" height="30" fill="none" stroke="rgba(255,255,255,0.82)" strokeWidth="1.4" {...drawPath(0.78, 0.4)} />

            <motion.text
              x="165"
              y="67"
              textAnchor="middle"
              fontSize="10.5"
              fontWeight="800"
              fill="#ffffff"
              initial={reducedMotion ? false : { opacity: 0 }}
              animate={active ? { opacity: 1 } : { opacity: 0 }}
              transition={{ duration: reducedMotion ? 0 : 0.35, delay: reducedMotion ? 0 : 0.8 }}
            >
              1 PITCH · 7,140 m²
            </motion.text>

            {/* Extra 0.40 pitch block */}
            <motion.g
              initial={reducedMotion ? false : { opacity: 0, x: -14 }}
              animate={active ? { opacity: 1, x: 0 } : { opacity: 0, x: -14 }}
              transition={{ duration: reducedMotion ? 0 : 0.55, delay: reducedMotion ? 0 : 0.95, ease: EASE_OUT }}
            >
              <rect
                x="275"
                y="46"
                width="82"
                height="132"
                rx="5"
                fill="var(--warn)"
                fillOpacity={0.26}
                stroke="var(--warn)"
                strokeWidth="2"
                strokeDasharray="6 4"
              />
              <text x="316" y="108" textAnchor="middle" fontSize="13" fontWeight="800" fill="var(--warn)">
                +0.40
              </text>
              <text x="316" y="123" textAnchor="middle" fontSize="9.5" fill="var(--warn)">
                pitch
              </text>
            </motion.g>
          </svg>
        </motion.div>
      </div>

      {/* Solid colour stat cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12 }}>
        <motion.div
          {...cardEnter(0.18)}
          style={{ ...tintCard('var(--ok)', 10), padding: '10px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
        >
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            1 Hectare
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text)', lineHeight: 1.15 }}>
            <CountUp value={1.4} decimals={2} suffix=" Pitches" active={active} reducedMotion={reducedMotion} />
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>10,000 m² · 2.47 acres</div>
        </motion.div>

        <motion.div
          {...cardEnter(0.24)}
          style={{ ...tintCard('var(--warn)', 10), padding: '10px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
        >
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--warn)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Avg Indian Holding (2015–16)
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--text)', lineHeight: 1.15 }}>
            <CountUp value={1.08} decimals={2} suffix=" ha" active={active} reducedMotion={reducedMotion} />
            <span style={{ color: 'var(--muted)', fontWeight: 700, fontSize: '0.95rem' }}> = 1.51 pitches</span>
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Average operational holding size</div>
        </motion.div>

        <motion.div
          {...cardEnter(0.3)}
          style={{ ...tintCard('var(--bad)', 10), padding: '10px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
        >
          <div style={{ fontSize: '0.68rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Marginal Farmers (&lt; 1 ha)
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.5rem', fontWeight: 800, color: 'var(--bad)', lineHeight: 1.15 }}>
            <CountUp value={68.45} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Smaller than 1.40 football pitches</div>
        </motion.div>
      </div>

      <SourceTagBar
        tags={[
          { label: 'Agriculture Census 2015–16 (Avg 1.08 ha)', url: 'https://hortharyana.gov.in/images/docs/statisticalData/AgriCensus2015-16.pdf#page=7', year: '2015–16' },
        ]}
        note="1 ha = 10,000 m² = 1.40 FIFA pitches (105m × 68m)"
      />
    </div>
  );
}

// ---------------------------------------------------------------------------
// Main Slide 2 Component (2.1 – 2.6)
// ---------------------------------------------------------------------------
const SUB_STEPS = [
  { id: '2.1', title: 'Why agriculture in India?' },
  { id: '2.2', title: 'Population vs limited land' },
  { id: '2.3', title: 'Agricultural workforce' },
  { id: '2.4', title: 'Farm holding distribution' },
  { id: '2.5', title: 'Marginal farm size analogy' },
  { id: '2.6', title: 'Why we chose agriculture' },
];

const SUMMARY_BULLETS = [
  { lead: 'Growing population (+66.3%)', rest: 'Rising food demand', color: 'var(--bad)' },
  { lead: 'Stagnant land (−2.7%)', rest: 'Higher efficiency needed', color: 'var(--warn)' },
  { lead: '26.31 Cr agri workers', rest: '55 of 100 workers', color: 'var(--ok)' },
  { lead: '~86% small & marginal (< 2 ha)', rest: 'Primary focus', color: 'var(--ok)' },
];

export default function Slide020WhyAgriculture({ active, step, reducedMotion, t }: SlideProps) {
  const [localStep, setLocalStep] = useState<number>(step);

  useEffect(() => {
    setLocalStep(Math.max(0, Math.min(SUB_STEPS.length - 1, step)));
  }, [step]);

  const current = SUB_STEPS[localStep] || SUB_STEPS[0];

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', minHeight: 0 }}>
      {/* Header + 2.1–2.6 Sub-navigation */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <span className="pres-pill">
            {t(`Slide 2 · ${current.id} — Why Agriculture?`, `स्लाइड 2 · ${current.id} — कृषि ही क्यों?`)}
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5 }} role="tablist" aria-label="Slide 2 sub-sections">
            {SUB_STEPS.map((s, idx) => {
              const isCur = idx === localStep;
              return (
                <button
                  key={s.id}
                  type="button"
                  role="tab"
                  aria-selected={isCur}
                  className="s2-nav-btn"
                  onClick={() => setLocalStep(idx)}
                  style={{
                    fontSize: '0.70rem',
                    fontWeight: 700,
                    padding: '4px 9px',
                    borderRadius: 999,
                    cursor: 'pointer',
                    border: `1px solid ${isCur ? 'var(--accent)' : 'var(--border)'}`,
                    background: isCur ? 'var(--accent)' : 'var(--bg-elevated)',
                    color: isCur ? 'var(--accent-contrast)' : 'var(--muted)',
                  }}
                >
                  {s.id}
                </button>
              );
            })}
          </div>
        </div>

        <AnimatedHeadline
          text={current.title}
          highlightWord={localStep === 1 ? 'limited' : localStep === 5 ? 'agriculture' : undefined}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 6 }}
        />
      </div>

      {/* Main Content Area by Sub-step */}
      <style>{SLIDE2_CSS}</style>
      <div
        key={localStep}
        className={reducedMotion ? undefined : 'slide2-stage-enter'}
        style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', margin: '10px 0' }}
      >
        {localStep === 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, height: '100%', minHeight: 0 }}>
            <Reveal
              active={active}
              reducedMotion={reducedMotion}
              style={{ ...SOLID_CARD, padding: '12px 16px', borderLeft: '4px solid var(--accent)' }}
            >
              <p style={{ fontSize: '1.02rem', lineHeight: 1.45, margin: 0, color: 'var(--text)' }}>
                Foundation of India&apos;s <b>food security</b>, <b>rural livelihoods</b>, and <b>employment</b> — under rising population pressure.
              </p>
            </Reveal>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 12, flex: 1, minHeight: 0 }}>
              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.08}
                style={{ ...tintCard('var(--bad)', 8), padding: 16, display: 'flex', flexDirection: 'column', gap: 8, minHeight: 0 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--bad)', letterSpacing: '0.03em' }}>POPULATION (2023)</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ flex: 1, minHeight: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4px 0' }}>
                  <PopulationBarsGraphic active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: 'clamp(2rem, 3.1vw, 2.85rem)', fontWeight: 800, color: 'var(--bad)', lineHeight: 1.1 }}>
                  <CountUp value={143.81} decimals={2} suffix=" Cr" active={active} reducedMotion={reducedMotion} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                  World Bank (SP.POP.TOTL) · Year: 2023
                </div>
              </Reveal>

              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.15}
                style={{ ...tintCard('var(--ok)', 8), padding: 16, display: 'flex', flexDirection: 'column', gap: 8, minHeight: 0 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--ok)', letterSpacing: '0.03em' }}>AGRICULTURAL WORKERS (2011)</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ flex: 1, minHeight: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4px 0' }}>
                  <SproutGraphic active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: 'clamp(2rem, 3.1vw, 2.85rem)', fontWeight: 800, color: 'var(--ok)', lineHeight: 1.1 }}>
                  <CountUp value={26.31} decimals={2} suffix=" Cr" active={active} reducedMotion={reducedMotion} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                  Census of India · Year: 2011 (54.6% of workforce)
                </div>
              </Reveal>

              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.22}
                style={{ ...tintCard('var(--ok)', 8), padding: 16, display: 'flex', flexDirection: 'column', gap: 8, minHeight: 0 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <span style={{ fontSize: '0.76rem', fontWeight: 700, color: 'var(--ok)', letterSpacing: '0.03em' }}>SMALL &amp; MARGINAL HOLDINGS</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div style={{ flex: 1, minHeight: 0, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '4px 0' }}>
                  <HoldingGridGraphic active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: 'clamp(2rem, 3.1vw, 2.85rem)', fontWeight: 800, color: 'var(--ok)', lineHeight: 1.1 }}>
                  <CountUp value={86.08} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                  Agriculture Census · Year: 2015–16 (&lt; 2 ha)
                </div>
              </Reveal>
            </div>

            <SourceTagBar
              tags={[
                { label: 'World Bank Population', url: 'https://data.worldbank.org/indicator/SP.POP.TOTL?locations=IN', year: '2023' },
                { label: 'Census of India Workforce', url: 'https://labourbureau.gov.in/uploads/pdf/ILS_202223_Final.pdf#page=18', year: '2011' },
                { label: 'Agriculture Census', url: 'https://hortharyana.gov.in/images/docs/statisticalData/AgriCensus2015-16.pdf#page=7', year: '2015–16' },
              ]}
              note="Figures refer to different official survey years as labelled."
            />
          </div>
        )}

        {localStep === 1 && <AnimatedPopulationLandChart active={active} reducedMotion={reducedMotion} />}
        {localStep === 2 && <WorkforceStep active={active} reducedMotion={reducedMotion} />}
        {localStep === 3 && <HoldingsStep active={active} reducedMotion={reducedMotion} />}
        {localStep === 4 && <PitchAnalogyStep active={active} reducedMotion={reducedMotion} />}

        {localStep === 5 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, height: '100%', minHeight: 0 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 12 }}>
              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.05}
                style={{ ...tintCard('var(--bad)', 9), padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--bad)', letterSpacing: '0.03em' }}>POPULATION GROWTH</div>
                  <MiniTrend color="var(--bad)" active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: '1.9rem', fontWeight: 800, color: 'var(--bad)', lineHeight: 1.1 }}>
                  +66.3%
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>1990–2023 (World Bank)</div>
              </Reveal>

              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.11}
                style={{ ...tintCard('var(--warn)', 9), padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--warn)', letterSpacing: '0.03em' }}>NET AREA SOWN</div>
                  <MiniTrend color="var(--warn)" down active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: '1.9rem', fontWeight: 800, color: 'var(--warn)', lineHeight: 1.1 }}>
                  −2.7%
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>1990–91 to 2023–24 (GoI LUS)</div>
              </Reveal>

              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.17}
                style={{ ...tintCard('var(--ok)', 9), padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--ok)', letterSpacing: '0.03em' }}>AGRI WORKERS</div>
                  <MiniWorkerBars active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: '1.9rem', fontWeight: 800, color: 'var(--ok)', lineHeight: 1.1 }}>
                  26.31 Cr
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>~55/100 workers (Census 2011)</div>
              </Reveal>

              <Reveal
                active={active}
                reducedMotion={reducedMotion}
                delay={0.23}
                style={{ ...tintCard('var(--ok)', 9), padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 2 }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                  <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--ok)', letterSpacing: '0.03em' }}>SMALL &amp; MARGINAL</div>
                  <MiniProgress active={active} reducedMotion={reducedMotion} />
                </div>
                <div className="tabular-nums" style={{ fontSize: '1.9rem', fontWeight: 800, color: 'var(--ok)', lineHeight: 1.1 }}>
                  ~86%
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--muted)' }}>Holdings &lt; 2 ha (2015–16)</div>
              </Reveal>
            </div>

            <Reveal
              active={active}
              reducedMotion={reducedMotion}
              delay={0.2}
              style={{ ...SOLID_CARD, padding: '14px 18px', borderLeft: '4px solid var(--ok)', flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 12 }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <span style={{ fontSize: '0.96rem', fontWeight: 700, color: 'var(--ok)' }}>
                  Why Agriculture?
                </span>
                <span style={{ flex: 1, height: 1, background: 'var(--border)' }} />
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 10, flex: 1, minHeight: 0 }}>
                {SUMMARY_BULLETS.map((b, i) => (
                  <motion.div
                    key={b.lead}
                    initial={reducedMotion ? false : { opacity: 0, y: 12 }}
                    animate={active ? { opacity: 1, y: 0 } : { opacity: 0, y: 12 }}
                    transition={{ duration: reducedMotion ? 0 : 0.5, delay: reducedMotion ? 0 : 0.32 + i * 0.1, ease: EASE_OUT }}
                    style={{
                      background: `color-mix(in srgb, ${b.color} 8%, var(--surface-solid))`,
                      border: `1px solid color-mix(in srgb, ${b.color} 32%, var(--border))`,
                      borderRadius: 12,
                      padding: '12px 14px',
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'center',
                      gap: 6,
                      minHeight: 0,
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <span
                        style={{
                          width: 22,
                          height: 22,
                          borderRadius: 999,
                          background: b.color,
                          color: 'var(--surface-solid)',
                          display: 'inline-flex',
                          alignItems: 'center',
                          justifyContent: 'center',
                          fontSize: '0.68rem',
                          fontWeight: 800,
                          flexShrink: 0,
                        }}
                      >
                        {i + 1}
                      </span>
                      <svg width="34" height="12" viewBox="0 0 34 12" aria-hidden="true">
                        <motion.path
                          d="M 1 6 H 26 M 21 1.5 L 27 6 L 21 10.5"
                          fill="none"
                          stroke={b.color}
                          strokeWidth="2.2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          initial={reducedMotion ? false : { pathLength: 0 }}
                          animate={active ? { pathLength: 1 } : { pathLength: 0 }}
                          transition={{ duration: reducedMotion ? 0 : 0.5, delay: reducedMotion ? 0 : 0.55 + i * 0.1, ease: EASE_OUT }}
                        />
                      </svg>
                    </div>
                    <div style={{ fontSize: '0.86rem', fontWeight: 700, color: 'var(--text)', lineHeight: 1.25 }}>
                      {b.lead}
                    </div>
                    <div style={{ fontSize: '0.78rem', color: 'var(--muted)', lineHeight: 1.3 }}>
                      {b.rest}
                    </div>
                  </motion.div>
                ))}
              </div>
            </Reveal>

            <SourceTagBar
              tags={[
                { label: 'World Bank (SP.POP.TOTL)', url: 'https://data.worldbank.org/indicator/SP.POP.TOTL?locations=IN', year: '2023' },
                { label: 'GoI Land Use Statistics', url: 'https://desagri.gov.in/wp-content/uploads/2026/06/LUS-2024-25.pdf#page=86', year: '2024–25' },
                { label: 'Census of India', url: 'https://labourbureau.gov.in/uploads/pdf/ILS_202223_Final.pdf#page=18', year: '2011' },
                { label: 'Agriculture Census', url: 'https://hortharyana.gov.in/images/docs/statisticalData/AgriCensus2015-16.pdf#page=7', year: '2015–16' },
              ]}
            />
          </div>
        )}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Slide 2 (2.1–2.6): Historical census & land-use figures; survey years labelled per chart."
      />
    </div>
  );
}
