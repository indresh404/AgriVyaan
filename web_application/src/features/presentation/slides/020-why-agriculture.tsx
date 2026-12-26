import { useEffect, useRef, useState } from 'react';
import { ExternalLink, RotateCcw } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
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
    setProgress(0);
    const duration = 4200;
    let start: number | null = null;
    const tick = (now: number) => {
      if (start === null) start = now;
      const t = Math.max(0, Math.min(1, (now - start) / duration));
      // Smooth ease-out cubic while keeping continuous motion until the end
      const eased = Math.max(0, Math.min(1, 1 - Math.pow(1 - t, 2.2)));
      setProgress(eased);
      if (t < 1) {
        rafRef.current = requestAnimationFrame(tick);
      }
    };
    rafRef.current = requestAnimationFrame(tick);
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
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
  const W = 720;
  const H = 290;
  const pad = { l: 56, r: 28, t: 22, b: 42 };
  const plotW = W - pad.l - pad.r;
  const plotH = H - pad.t - pad.b;
  const minY = 90;
  const maxY = 175;
  const minX = 1990;
  const maxX = 2023;

  const xOf = (yr: number) => pad.l + ((yr - minX) / (maxX - minX)) * plotW;
  const yOf = (val: number) => pad.t + plotH - ((val - minY) / (maxY - minY)) * plotH;

  const buildPartialPath = (key: 'popIdx' | 'landIdx') => {
    const pts: string[] = [];
    for (let i = 0; i <= i0; i++) {
      const pt = POP_LAND_SERIES[i];
      pts.push(`${i === 0 ? 'M' : 'L'} ${xOf(pt.yearNum).toFixed(1)} ${yOf(pt[key]).toFixed(1)}`);
    }
    if (frac > 0 && i1 > i0) {
      const ix = p0.yearNum + (p1.yearNum - p0.yearNum) * frac;
      const iy = p0[key] + (p1[key] - p0[key]) * frac;
      pts.push(`L ${xOf(ix).toFixed(1)} ${yOf(iy).toFixed(1)}`);
    }
    return pts.join(' ');
  };

  const popPath = buildPartialPath('popIdx');
  const landPath = buildPartialPath('landIdx');
  const curX = xOf(p0.yearNum + (p1.yearNum - p0.yearNum) * frac);
  const curPopY = yOf(curPopIdx);
  const curLandY = yOf(curLandIdx);
  const baseLineY = yOf(minY);
  const startX = xOf(minX);
  const popAreaPath = `${popPath} L ${curX.toFixed(1)} ${baseLineY.toFixed(1)} L ${startX.toFixed(1)} ${baseLineY.toFixed(1)} Z`;
  const landAreaPath = `${landPath} L ${curX.toFixed(1)} ${baseLineY.toFixed(1)} L ${startX.toFixed(1)} ${baseLineY.toFixed(1)} Z`;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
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
              background: 'rgba(255,255,255,0.06)',
              border: '1px solid var(--border-strong)',
              color: 'var(--text)',
            }}
          >
            Year: {curYear}
          </span>
          <button
            type="button"
            onClick={() => setRunKey((k) => k + 1)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 4,
              fontSize: '0.75rem',
              fontWeight: 600,
              padding: '4px 10px',
              borderRadius: 999,
              background: 'rgba(108, 212, 130, 0.14)',
              border: '1px solid var(--border-strong)',
              color: 'var(--accent)',
              cursor: 'pointer',
            }}
          >
            <RotateCcw size={12} /> Replay
          </button>
        </div>
      </div>

      {/* Live Changing Value Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
        <div
          className="pres-glass"
          style={{
            padding: '10px 14px',
            borderColor: 'rgba(240, 109, 91, 0.45)',
            background: 'rgba(240, 109, 91, 0.08)',
          }}
        >
          <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Population (Red Line)
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.45rem', fontWeight: 800, color: 'var(--text)' }}>
            {curPop.toFixed(2)} Cr
          </div>
          <div className="tabular-nums" style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--bad)' }}>
            +{curPopPct.toFixed(1)}% since 1990 (Index {curPopIdx.toFixed(1)})
          </div>
        </div>

        <div
          className="pres-glass"
          style={{
            padding: '10px 14px',
            borderColor: 'rgba(108, 212, 130, 0.45)',
            background: 'rgba(108, 212, 130, 0.08)',
          }}
        >
          <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Net Area Sown (Green Line)
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.45rem', fontWeight: 800, color: 'var(--text)' }}>
            {curLand.toFixed(2)} M ha
          </div>
          <div className="tabular-nums" style={{ fontSize: '0.78rem', fontWeight: 700, color: curLandPct < 0 ? 'var(--warn)' : 'var(--ok)' }}>
            {curLandPct >= 0 ? '+' : ''}{curLandPct.toFixed(1)}% since 1990–91 (Index {curLandIdx.toFixed(1)})
          </div>
        </div>

        <div className="pres-glass" style={{ padding: '10px 14px' }}>
          <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.05em' }}>
            Land Pressure Gap
          </div>
          <div className="tabular-nums" style={{ fontSize: '1.45rem', fontWeight: 800, color: 'var(--warn)' }}>
            {(curPopIdx - curLandIdx).toFixed(1)} pts
          </div>
          <div style={{ fontSize: '0.72rem', color: 'var(--subtle)' }}>
            More food needed from relatively fixed land
          </div>
        </div>
      </div>

      {/* SVG Animated Chart */}
      <div className="pres-glass" style={{ padding: '10px 12px', flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
        <svg
          viewBox={`0 0 ${W} ${H}`}
          style={{ width: '100%', height: 'auto', maxHeight: 280, overflow: 'visible' }}
          role="img"
          aria-label="Animated indexed line chart comparing India's population (+66.3%) vs net area sown (-2.7%) from 1990 to 2023-24."
        >
          <defs>
            <linearGradient id="popAreaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--bad)" stopOpacity="0.28" />
              <stop offset="100%" stopColor="var(--bad)" stopOpacity="0.01" />
            </linearGradient>
            <linearGradient id="landAreaGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="var(--ok)" stopOpacity="0.22" />
              <stop offset="100%" stopColor="var(--ok)" stopOpacity="0.01" />
            </linearGradient>
          </defs>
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
                <line x1={xx} y1={pad.t} x2={xx} y2={H - pad.b} stroke="var(--chart-grid)" />
                <text x={xx} y={H - pad.b + 18} textAnchor="middle" fontSize="11" fill="var(--muted)" className="tabular-nums">
                  {pt.label}
                </text>
              </g>
            );
          })}

          {/* Axes */}
          <line x1={pad.l} y1={pad.t} x2={pad.l} y2={H - pad.b} stroke="var(--chart-axis)" strokeWidth={1.5} />
          <line x1={pad.l} y1={H - pad.b} x2={W - pad.r} y2={H - pad.b} stroke="var(--chart-axis)" strokeWidth={1.5} />

          {/* Moving vertical cursor line */}
          <line x1={curX} y1={pad.t} x2={curX} y2={H - pad.b} stroke="rgba(255,255,255,0.22)" strokeDasharray="3 3" />

          {/* Animated Area Fills & Paths */}
          <path d={popAreaPath} fill="url(#popAreaGrad)" />
          <path d={landAreaPath} fill="url(#landAreaGrad)" />
          <path d={landPath} fill="none" stroke="var(--ok)" strokeWidth={3.5} strokeLinecap="round" strokeLinejoin="round" />
          <path d={popPath} fill="none" stroke="var(--bad)" strokeWidth={3.8} strokeLinecap="round" strokeLinejoin="round" />

          {/* Completed point markers */}
          {POP_LAND_SERIES.map((pt, idx) => {
            if (idx > i0) return null;
            return (
              <g key={pt.label}>
                <circle cx={xOf(pt.yearNum)} cy={yOf(pt.popIdx)} r={3.8} fill="var(--bad)" />
                <circle cx={xOf(pt.yearNum)} cy={yOf(pt.landIdx)} r={3.8} fill="var(--ok)" />
              </g>
            );
          })}

          {/* Live moving head dots & labels */}
          <circle cx={curX} cy={curPopY} r={11} fill="var(--bad)" opacity={0.22} />
          <circle cx={curX} cy={curPopY} r={6} fill="var(--bad)" stroke="#fff" strokeWidth={2} />
          <text x={Math.min(curX + 10, W - 115)} y={curPopY - 10} fontSize="11.5" fontWeight="700" fill="var(--bad)" className="tabular-nums">
            Pop {curPopIdx.toFixed(1)} ({curPop.toFixed(1)} Cr)
          </text>

          <circle cx={curX} cy={curLandY} r={11} fill="var(--ok)" opacity={0.22} />
          <circle cx={curX} cy={curLandY} r={6} fill="var(--ok)" stroke="#fff" strokeWidth={2} />
          <text x={Math.min(curX + 10, W - 130)} y={curLandY + 18} fontSize="11.5" fontWeight="700" fill="var(--ok)" className="tabular-nums">
            Land {curLandIdx.toFixed(1)} ({curLand.toFixed(1)} M ha)
          </text>
        </svg>

        {/* Manual Scrubber */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginTop: 4 }}>
          <span style={{ fontSize: '0.72rem', color: 'var(--muted)', fontWeight: 600 }}>Scrub timeline:</span>
          <input
            type="range"
            min={0}
            max={1000}
            value={Math.round(progress * 1000)}
            onChange={(e) => {
              if (rafRef.current !== null) cancelAnimationFrame(rafRef.current);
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
  const [reveal, setReveal] = useState(reducedMotion ? 100 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setReveal(100);
      return;
    }
    setReveal(0);
    const start = performance.now();
    let raf = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 1600);
      setReveal(Math.round(t * 100));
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
    { label: 'Other workers', cr: '21.08 Cr', pct: 45.4, color: 'rgba(148, 163, 184, 0.45)', desc: 'Non-agricultural sectors' },
  ];

  let acc = 0;
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.05fr) minmax(0, 1.25fr)', gap: 14, flex: 1 }}>
        {/* Left: Donut Chart + Categories */}
        <div className="pres-glass" style={{ padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div style={{ fontSize: '0.94rem', fontWeight: 700 }}>India&apos;s Agricultural Workforce (Census 2011)</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
              Total workers: <b>48.19 Cr</b> · Agricultural workers: <b style={{ color: 'var(--ok)' }}>26.31 Cr (54.6%)</b>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 18, margin: '10px 0' }}>
            <svg width="160" height="160" viewBox="0 0 160 160" role="img" aria-label="Workforce distribution pie chart: 24.7% cultivators, 30.0% agricultural labourers, 45.4% other workers.">
              <g transform="rotate(-90 80 80)">
                {segs.map((s) => {
                  const len = (s.pct / 100) * C * (reveal / 100);
                  const offset = -(acc / 100) * C;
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
              <text x="80" y="75" textAnchor="middle" fontSize="20" fontWeight="800" fill="var(--ok)" className="tabular-nums">
                54.6%
              </text>
              <text x="80" y="94" textAnchor="middle" fontSize="10" fill="var(--muted)">
                Agri workforce
              </text>
            </svg>

            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1 }}>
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
        <div className="pres-glass" style={{ padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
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
              gap: 6,
              margin: '8px 0',
              alignItems: 'center',
              justifyItems: 'center',
            }}
            aria-label="100 worker human pictogram: 25 green cultivators, 30 red agricultural labourers, 45 muted other workers"
          >
            {Array.from({ length: 100 }, (_, i) => {
              const isAgri = i < 55;
              const isCultivator = i < 25;
              const visible = i < reveal;
              const iconColor = isCultivator
                ? 'var(--ok)'
                : isAgri
                ? 'var(--bad)'
                : 'rgba(148, 163, 184, 0.45)';
              return (
                <div
                  key={i}
                  title={isCultivator ? 'Cultivator (~25/100)' : isAgri ? 'Agricultural labourer (~30/100)' : 'Other worker (~45/100)'}
                  style={{
                    width: 24,
                    height: 24,
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    opacity: visible ? 1 : 0.12,
                    transform: visible ? 'translateY(0) scale(1)' : 'translateY(4px) scale(0.75)',
                    transition: reducedMotion ? 'none' : 'opacity 220ms ease, transform 240ms cubic-bezier(0.22, 1, 0.36, 1)',
                    color: iconColor,
                  }}
                >
                  <svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true">
                    <circle cx="12" cy="6.5" r="3.5" />
                    <path d="M5.5 20.5c0-3.6 2.9-6.5 6.5-6.5s6.5 2.9 6.5 6.5H5.5z" />
                  </svg>
                </div>
              );
            })}
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--muted)', flexWrap: 'wrap', gap: 8 }}>
            <span><b style={{ color: 'var(--ok)' }}>● 25</b> Cultivators · <b style={{ color: 'var(--bad)' }}>● 30</b> Agri Labourers · <b>45</b> Others</span>
            <span>55 of 100 <b>workers</b> (Census 2011)</span>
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
  const [fill, setFill] = useState(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setFill(1);
      return;
    }
    setFill(0);
    const id = requestAnimationFrame(() => setFill(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.5fr) minmax(0, 0.9fr)', gap: 14, flex: 1 }}>
        <div className="pres-glass" style={{ padding: 16, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div>
            <div style={{ fontSize: '0.94rem', fontWeight: 700 }}>Distribution of Operational Land Holdings in India</div>
            <div style={{ fontSize: '0.75rem', color: 'var(--muted)' }}>
              Agriculture Census 2015–16 · Total holdings: <b>14.65 Cr</b> · Average holding size: <b>1.08 ha</b>
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 12, margin: '10px 0' }}>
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
                <div style={{ height: 18, borderRadius: 999, background: 'rgba(255,255,255,0.06)', overflow: 'hidden', border: '1px solid var(--border)' }}>
                  <div
                    style={{
                      height: '100%',
                      width: `${fill * row.share}%`,
                      background: row.color,
                      borderRadius: 999,
                      transition: reducedMotion ? 'none' : `width 900ms cubic-bezier(0.22, 1, 0.36, 1) ${idx * 100}ms`,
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

        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(108, 212, 130, 0.45)', background: 'rgba(108, 212, 130, 0.08)', flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>
                Combined Small &amp; Marginal (&lt; 2 ha)
              </span>
              <EvidenceBadge kind="sourced" />
            </div>
            <div className="tabular-nums" style={{ fontSize: '2.7rem', fontWeight: 800, color: 'var(--ok)', lineHeight: 1.1, margin: '6px 0' }}>
              <CountUp value={86.07} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
            </div>
            <div style={{ fontSize: '0.80rem', color: 'var(--text)' }}>
              <b>~86 out of every 100</b> operational holdings in India are small or marginal (&lt; 2 hectares).
            </div>
          </div>

          <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(240, 109, 91, 0.35)', background: 'rgba(240, 109, 91, 0.06)' }}>
            <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase' }}>
              Other Holdings (≥ 2 ha)
            </div>
            <div className="tabular-nums" style={{ fontSize: '1.7rem', fontWeight: 800, color: 'var(--bad)' }}>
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
// 2.5 Football Pitch Analogy + Full-Screen Farm Visual
// ---------------------------------------------------------------------------
function PitchAnalogyStep({ active, reducedMotion }: { active: boolean; reducedMotion: boolean }) {
  const [anim, setAnim] = useState(reducedMotion ? 1 : 0);

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setAnim(1);
      return;
    }
    setAnim(0);
    const id = requestAnimationFrame(() => setAnim(1));
    return () => cancelAnimationFrame(id);
  }, [active, reducedMotion]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      <div
        className="pres-glass"
        style={{
          position: 'relative',
          overflow: 'hidden',
          borderRadius: 16,
          flex: 1,
          padding: 18,
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 1.35fr) minmax(0, 0.85fr)',
          gap: 16,
          alignItems: 'center',
        }}
      >
        {/* Full-bleed Whole Farm Background Image */}
        <img
          src="/assets/survey/hactare_farm.png"
          alt="Aerial view of an agricultural farm used to visualize one hectare vs a standard football pitch"
          style={{
            position: 'absolute',
            inset: 0,
            width: '100%',
            height: '100%',
            objectFit: 'cover',
            opacity: anim ? 0.42 : 0.12,
            transform: anim ? 'scale(1)' : 'scale(1.06)',
            transition: reducedMotion ? 'none' : 'transform 1200ms cubic-bezier(0.22, 1, 0.36, 1), opacity 800ms ease',
            pointerEvents: 'none',
          }}
        />
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background: 'linear-gradient(105deg, rgba(7, 17, 11, 0.86) 0%, rgba(7, 17, 11, 0.62) 55%, rgba(7, 17, 11, 0.82) 100%)',
            pointerEvents: 'none',
          }}
        />

        {/* Left: Football Pitch Scale Overlay */}
        <div style={{ position: 'relative', zIndex: 1, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div>
            <div style={{ fontSize: '1.0rem', fontWeight: 700, color: '#fff' }}>
              1 Hectare vs Football Pitch
            </div>
            <div style={{ fontSize: '0.78rem', color: 'rgba(226, 232, 240, 0.85)' }}>
              FIFA Pitch (105 m × 68 m) = <b>7,140 m²</b>
            </div>
          </div>

          <svg viewBox="0 0 340 165" style={{ width: '100%', height: 'auto', maxWidth: 480 }} role="img" aria-label="1 hectare equals 1.40 standard football pitches.">
            {/* 1 Hectare outer boundary */}
            <rect
              x="8"
              y="10"
              width={anim * 320}
              height="140"
              rx="10"
              fill="rgba(108, 212, 130, 0.16)"
              stroke="var(--ok)"
              strokeWidth="2.5"
              strokeDasharray="6 4"
              style={{ transition: reducedMotion ? 'none' : 'width 800ms ease' }}
            />
            <text x="18" y="30" fontSize="11.5" fontWeight="700" fill="var(--ok)">
              1 Hectare = 10,000 m² (2.47 acres)
            </text>

            {/* 1 Football Pitch (71.4% of 1 ha) */}
            <rect
              x="18"
              y="42"
              width={anim * 220}
              height="96"
              rx="5"
              fill="rgba(34, 197, 94, 0.34)"
              stroke="#fff"
              strokeWidth="1.6"
              style={{ transition: reducedMotion ? 'none' : 'width 950ms ease 150ms' }}
            />
            <line x1={18 + 110 * anim} y1="42" x2={18 + 110 * anim} y2="138" stroke="rgba(255,255,255,0.65)" strokeWidth="1.2" />
            <circle cx={18 + 110 * anim} cy="90" r="15" fill="none" stroke="rgba(255,255,255,0.65)" strokeWidth="1.2" />
            <text x="128" y="94" textAnchor="middle" fontSize="11" fontWeight="700" fill="#fff">
              1 Pitch (7,140 m²)
            </text>

            {/* Extra 0.40 pitch */}
            <rect
              x={244}
              y="42"
              width={anim * 74}
              height="96"
              rx="5"
              fill="rgba(240, 179, 66, 0.28)"
              stroke="var(--warn)"
              strokeWidth="1.6"
              strokeDasharray="4 3"
              style={{ transition: reducedMotion ? 'none' : 'width 950ms ease 300ms' }}
            />
            <text x="281" y="90" textAnchor="middle" fontSize="11" fontWeight="700" fill="var(--warn)">
              +0.40
            </text>
            <text x="281" y="105" textAnchor="middle" fontSize="9.5" fill="var(--warn)">
              pitch
            </text>
          </svg>
        </div>

        {/* Right: 3 Crisp Visual Stat Cards */}
        <div style={{ position: 'relative', zIndex: 1, display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ padding: '12px 16px', borderRadius: 12, background: 'rgba(10, 22, 14, 0.78)', border: '1px solid rgba(108, 212, 130, 0.45)', backdropFilter: 'blur(8px)' }}>
            <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--ok)', textTransform: 'uppercase' }}>1 Hectare</div>
            <div className="tabular-nums" style={{ fontSize: '1.65rem', fontWeight: 800, color: '#fff' }}>1.40 Pitches</div>
            <div style={{ fontSize: '0.74rem', color: 'rgba(226, 232, 240, 0.8)' }}>10,000 m² · 2.47 acres</div>
          </div>

          <div style={{ padding: '12px 16px', borderRadius: 12, background: 'rgba(10, 22, 14, 0.78)', border: '1px solid rgba(240, 179, 66, 0.5)', backdropFilter: 'blur(8px)' }}>
            <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--warn)', textTransform: 'uppercase' }}>Avg Indian Holding (2015–16)</div>
            <div className="tabular-nums" style={{ fontSize: '1.65rem', fontWeight: 800, color: '#fff' }}>1.08 ha = 1.51 Pitches</div>
          </div>

          <div style={{ padding: '12px 16px', borderRadius: 12, background: 'rgba(30, 12, 12, 0.78)', border: '1px solid rgba(240, 109, 91, 0.5)', backdropFilter: 'blur(8px)' }}>
            <div style={{ fontSize: '0.70rem', fontWeight: 700, color: 'var(--bad)', textTransform: 'uppercase' }}>Marginal Farmers (&lt; 1 ha)</div>
            <div className="tabular-nums" style={{ fontSize: '1.65rem', fontWeight: 800, color: 'var(--bad)' }}>68.45%</div>
            <div style={{ fontSize: '0.74rem', color: 'rgba(226, 232, 240, 0.8)' }}>Smaller than 1.40 football pitches</div>
          </div>
        </div>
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

export default function Slide020WhyAgriculture({ active, step, reducedMotion, t }: SlideProps) {
  const [localStep, setLocalStep] = useState<number>(step);

  useEffect(() => {
    setLocalStep(Math.max(0, Math.min(SUB_STEPS.length - 1, step)));
  }, [step]);

  const current = SUB_STEPS[localStep] || SUB_STEPS[0];

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', height: '100%' }}>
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
                  onClick={() => setLocalStep(idx)}
                  style={{
                    fontSize: '0.70rem',
                    fontWeight: 700,
                    padding: '4px 9px',
                    borderRadius: 999,
                    cursor: 'pointer',
                    border: `1px solid ${isCur ? 'var(--accent)' : 'var(--border)'}`,
                    background: isCur ? 'var(--accent)' : 'rgba(255,255,255,0.04)',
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
      <style>{`
        @keyframes slide2FadeUp {
          from { opacity: 0; transform: translateY(10px); }
          to { opacity: 1; transform: translateY(0); }
        }
        .slide2-stage-enter {
          animation: slide2FadeUp 420ms cubic-bezier(0.22, 1, 0.36, 1) both;
        }
      `}</style>
      <div
        key={localStep}
        className={reducedMotion ? undefined : 'slide2-stage-enter'}
        style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', margin: '10px 0' }}
      >
        {localStep === 0 && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14, height: '100%', justifyContent: 'space-between' }}>
            <div className="pres-glass" style={{ padding: '14px 18px', borderLeft: '4px solid var(--accent)' }}>
              <p style={{ fontSize: '1.05rem', lineHeight: 1.45, margin: 0, color: 'var(--text)' }}>
                Foundation of India&apos;s <b>food security</b>, <b>rural livelihoods</b>, and <b>employment</b> — under rising population pressure.
              </p>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 14, flex: 1 }}>
              <div className="pres-glass" style={{ padding: 18, borderColor: 'rgba(240, 109, 91, 0.45)', background: 'rgba(240, 109, 91, 0.07)', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--bad)' }}>POPULATION (2023)</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div className="tabular-nums" style={{ fontSize: '2.5rem', fontWeight: 800, color: 'var(--bad)' }}>
                  <CountUp value={143.81} decimals={2} suffix=" Cr" active={active} reducedMotion={reducedMotion} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                  World Bank (SP.POP.TOTL) · Year: 2023
                </div>
              </div>

              <div className="pres-glass" style={{ padding: 18, borderColor: 'rgba(108, 212, 130, 0.45)', background: 'rgba(108, 212, 130, 0.07)', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ok)' }}>AGRICULTURAL WORKERS (2011)</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div className="tabular-nums" style={{ fontSize: '2.5rem', fontWeight: 800, color: 'var(--ok)' }}>
                  <CountUp value={26.31} decimals={2} suffix=" Cr" active={active} reducedMotion={reducedMotion} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                  Census of India · Year: 2011 (54.6% of workforce)
                </div>
              </div>

              <div className="pres-glass" style={{ padding: 18, borderColor: 'rgba(108, 212, 130, 0.45)', background: 'rgba(108, 212, 130, 0.07)', display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ok)' }}>SMALL &amp; MARGINAL HOLDINGS</span>
                  <EvidenceBadge kind="sourced" />
                </div>
                <div className="tabular-nums" style={{ fontSize: '2.5rem', fontWeight: 800, color: 'var(--ok)' }}>
                  <CountUp value={86.08} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
                  Agriculture Census · Year: 2015–16 (&lt; 2 ha)
                </div>
              </div>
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
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14, height: '100%', justifyContent: 'space-between' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', gap: 12 }}>
              <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(240, 109, 91, 0.45)', background: 'rgba(240, 109, 91, 0.08)' }}>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--bad)' }}>POPULATION GROWTH</div>
                <div className="tabular-nums" style={{ fontSize: '2.1rem', fontWeight: 800, color: 'var(--bad)', margin: '4px 0' }}>
                  +66.3%
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>1990–2023 (World Bank)</div>
              </div>

              <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(240, 179, 66, 0.45)', background: 'rgba(240, 179, 66, 0.07)' }}>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--warn)' }}>NET AREA SOWN</div>
                <div className="tabular-nums" style={{ fontSize: '2.1rem', fontWeight: 800, color: 'var(--warn)', margin: '4px 0' }}>
                  −2.7%
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>1990–91 to 2023–24 (GoI LUS)</div>
              </div>

              <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(108, 212, 130, 0.45)', background: 'rgba(108, 212, 130, 0.08)' }}>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--ok)' }}>AGRI WORKERS</div>
                <div className="tabular-nums" style={{ fontSize: '2.1rem', fontWeight: 800, color: 'var(--ok)', margin: '4px 0' }}>
                  26.31 Cr
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>~55/100 workers (Census 2011)</div>
              </div>

              <div className="pres-glass" style={{ padding: 16, borderColor: 'rgba(108, 212, 130, 0.45)', background: 'rgba(108, 212, 130, 0.08)' }}>
                <div style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--ok)' }}>SMALL &amp; MARGINAL</div>
                <div className="tabular-nums" style={{ fontSize: '2.1rem', fontWeight: 800, color: 'var(--ok)', margin: '4px 0' }}>
                  ~86%
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>Holdings &lt; 2 ha (2015–16)</div>
              </div>
            </div>

            <div className="pres-glass" style={{ padding: 18, borderLeft: '4px solid var(--ok)', flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 10 }}>
              <div style={{ fontSize: '0.96rem', fontWeight: 700, color: 'var(--ok)' }}>
                Why Agriculture?
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: 10, fontSize: '0.88rem', color: 'var(--text)' }}>
                <div>• Growing population (+66.3%) → rising food demand</div>
                <div>• Stagnant land (−2.7%) → higher efficiency needed</div>
                <div>• 26.31 Cr agri workers → 55 of 100 workers</div>
                <div>• ~86% small &amp; marginal (&lt; 2 ha) → primary focus</div>
              </div>
            </div>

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
