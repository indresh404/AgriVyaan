import React, { useEffect, useMemo, useRef } from 'react';
import { scaleBand, scaleLinear } from 'd3-scale';
import { arc as d3Arc, line as d3Line, pie as d3Pie, curveMonotoneX } from 'd3-shape';
import { animate } from 'animejs';
import { EvidenceBadge, type EvidenceKind } from '../EvidenceBadge';
import { MOTION } from '../../theme/motion';

export interface LineSeries {
  id: string;
  label: string;
  color: string;
  unit: string;
  points: { x: number; y: number }[];
}

interface LineRaceProps {
  title: string;
  xLabel: string;
  yLabel: string;
  series: LineSeries[];
  scrubberX?: number;
  active: boolean;
  reducedMotion: boolean;
  evidence: EvidenceKind;
  altText: string;
}

export const LineRace: React.FC<LineRaceProps> = ({
  title,
  xLabel,
  yLabel,
  series,
  scrubberX,
  active,
  reducedMotion,
  evidence,
  altText,
}) => {
  const width = 560;
  const height = 260;
  const margin = { top: 18, right: 24, bottom: 38, left: 52 };
  const innerW = width - margin.left - margin.right;
  const innerH = height - margin.top - margin.bottom;

  const pathRefs = useRef<(SVGPathElement | null)[]>([]);

  const { xScale, yScale, paths, xTicks, yTicks } = useMemo(() => {
    const allX = series.flatMap((s) => s.points.map((p) => p.x));
    const allY = series.flatMap((s) => s.points.map((p) => p.y));
    const minX = Math.min(...allX);
    const maxX = Math.max(...allX);
    const minY = Math.min(0, ...allY);
    const maxY = Math.max(...allY) * 1.08;

    const xs = scaleLinear().domain([minX, maxX]).range([0, innerW]);
    const ys = scaleLinear().domain([minY, maxY]).range([innerH, 0]).nice();

    const lineGen = d3Line<{ x: number; y: number }>()
      .x((d) => xs(d.x))
      .y((d) => ys(d.y))
      .curve(curveMonotoneX);

    const built = series.map((s) => ({
      ...s,
      d: lineGen(s.points) || '',
    }));

    return {
      xScale: xs,
      yScale: ys,
      paths: built,
      xTicks: xs.ticks(5),
      yTicks: ys.ticks(4),
    };
  }, [series, innerW, innerH]);

  useEffect(() => {
    if (!active || reducedMotion) return;
    pathRefs.current.forEach((el, idx) => {
      if (!el) return;
      const len = el.getTotalLength();
      el.style.strokeDasharray = `${len}`;
      el.style.strokeDashoffset = `${len}`;
      animate(el, {
        strokeDashoffset: [len, 0],
        duration: MOTION.durationChartMs,
        delay: idx * 120,
        ease: MOTION.animeEaseExpo,
      });
    });
  }, [active, reducedMotion, paths]);

  const scrubPx = scrubberX !== undefined ? xScale(scrubberX) : null;

  return (
    <figure style={{ margin: 0, width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, gap: 8, flexWrap: 'wrap' }}>
        <figcaption style={{ fontWeight: 700, fontSize: '0.94rem' }}>{title}</figcaption>
        <EvidenceBadge kind={evidence} />
      </div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={altText}
        style={{ width: '100%', height: 'auto', display: 'block', overflow: 'visible' }}
      >
        <g transform={`translate(${margin.left}, ${margin.top})`}>
          {yTicks.map((t) => (
            <g key={`y-${t}`} transform={`translate(0, ${yScale(t)})`}>
              <line x1={0} x2={innerW} stroke="var(--chart-grid)" strokeDasharray="3 3" />
              <text
                x={-8}
                dy="0.32em"
                textAnchor="end"
                fill="var(--muted)"
                fontSize={10}
                className="tabular-nums"
              >
                {t}
              </text>
            </g>
          ))}
          {xTicks.map((t) => (
            <g key={`x-${t}`} transform={`translate(${xScale(t)}, ${innerH})`}>
              <line y2={5} stroke="var(--chart-axis)" />
              <text
                y={18}
                textAnchor="middle"
                fill="var(--muted)"
                fontSize={10}
                className="tabular-nums"
              >
                {t}
              </text>
            </g>
          ))}
          <line x1={0} y1={innerH} x2={innerW} y2={innerH} stroke="var(--chart-axis)" />
          <line x1={0} y1={0} x2={0} y2={innerH} stroke="var(--chart-axis)" />

          {paths.map((s, idx) => (
            <g key={s.id}>
              <path
                ref={(el) => {
                  pathRefs.current[idx] = el;
                }}
                d={s.d}
                fill="none"
                stroke={s.color}
                strokeWidth={2.8}
                strokeLinecap="round"
              />
              {s.points.map((pt, pi) => (
                <circle
                  key={`${s.id}-${pi}`}
                  cx={xScale(pt.x)}
                  cy={yScale(pt.y)}
                  r={3.5}
                  fill={s.color}
                  tabIndex={0}
                  aria-label={`${s.label} in ${pt.x}: ${pt.y} ${s.unit}`}
                />
              ))}
            </g>
          ))}

          {scrubPx !== null && (
            <line
              x1={scrubPx}
              y1={0}
              x2={scrubPx}
              y2={innerH}
              stroke="var(--accent-warm)"
              strokeWidth={1.8}
              strokeDasharray="4 3"
            />
          )}

          <text x={innerW / 2} y={innerH + 34} textAnchor="middle" fill="var(--subtle)" fontSize={10}>
            {xLabel}
          </text>
          <text
            transform="rotate(-90)"
            x={-innerH / 2}
            y={-38}
            textAnchor="middle"
            fill="var(--subtle)"
            fontSize={10}
          >
            {yLabel}
          </text>
        </g>
      </svg>
      <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap', marginTop: 6, fontSize: '0.76rem', color: 'var(--muted)' }}>
        {series.map((s) => (
          <span key={s.id} style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 10, height: 3, borderRadius: 2, background: s.color }} />
            <span>{s.label}</span>
          </span>
        ))}
      </div>
    </figure>
  );
};

export interface BarItem {
  label: string;
  value: number;
  unit: string;
  color?: string;
  tag?: string;
}

interface BarRaceProps {
  title: string;
  xLabel: string;
  items: BarItem[];
  maxVal?: number;
  active: boolean;
  reducedMotion: boolean;
  evidence: EvidenceKind;
  altText: string;
}

export const BarRace: React.FC<BarRaceProps> = ({
  title,
  xLabel,
  items,
  maxVal,
  active,
  reducedMotion,
  evidence,
  altText,
}) => {
  const width = 460;
  const height = Math.max(150, items.length * 46 + 34);
  const margin = { top: 8, right: 64, bottom: 28, left: 150 };
  const innerW = width - margin.left - margin.right;
  const innerH = height - margin.top - margin.bottom;

  const yScale = useMemo(
    () =>
      scaleBand<string>()
        .domain(items.map((d) => d.label))
        .range([0, innerH])
        .padding(0.28),
    [items, innerH],
  );

  const xMax = maxVal ?? Math.max(...items.map((d) => d.value), 1) * 1.12;
  const xScale = useMemo(() => scaleLinear().domain([0, xMax]).range([0, innerW]), [xMax, innerW]);

  return (
    <figure style={{ margin: 0, width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, gap: 8 }}>
        <figcaption style={{ fontWeight: 700, fontSize: '0.92rem' }}>{title}</figcaption>
        <EvidenceBadge kind={evidence} />
      </div>
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={altText} style={{ width: '100%', height: 'auto' }}>
        <g transform={`translate(${margin.left}, ${margin.top})`}>
          {items.map((d, idx) => {
            const y = yScale(d.label) || 0;
            const h = yScale.bandwidth();
            const targetW = xScale(d.value);
            return (
              <g key={d.label} transform={`translate(0, ${y})`} tabIndex={0} aria-label={`${d.label}: ${d.value} ${d.unit}`}>
                <text x={-8} y={h / 2} dy="0.35em" textAnchor="end" fill="var(--text)" fontSize={11}>
                  {d.label}
                </text>
                <rect x={0} y={0} width={innerW} height={h} rx={5} fill="var(--chart-grid)" />
                <rect
                  x={0}
                  y={0}
                  width={active ? targetW : 0}
                  height={h}
                  rx={5}
                  fill={d.color || 'var(--chart-1)'}
                  style={{
                    transition: reducedMotion ? 'none' : `width 620ms cubic-bezier(0.16, 1, 0.3, 1) ${idx * 80}ms`,
                  }}
                />
                <text
                  x={targetW + 6}
                  y={h / 2}
                  dy="0.35em"
                  fill="var(--text)"
                  fontSize={11}
                  fontWeight={700}
                  className="tabular-nums"
                >
                  {d.value} {d.unit}
                </text>
              </g>
            );
          })}
          <text x={innerW / 2} y={innerH + 22} textAnchor="middle" fill="var(--subtle)" fontSize={10}>
            {xLabel}
          </text>
        </g>
      </svg>
    </figure>
  );
};

export interface DonutSlice {
  label: string;
  value: number;
  color: string;
}

interface DonutProps {
  title: string;
  centerValue: string;
  centerLabel: string;
  slices: DonutSlice[];
  active: boolean;
  reducedMotion: boolean;
  evidence: EvidenceKind;
  altText: string;
}

export const Donut: React.FC<DonutProps> = ({
  title,
  centerValue,
  centerLabel,
  slices,
  active,
  reducedMotion,
  evidence,
  altText,
}) => {
  const size = 188;
  const r = size / 2 - 8;
  const arcs = useMemo(() => {
    const pieGen = d3Pie<DonutSlice>().value((d) => d.value).sort(null);
    const arcGen = d3Arc<ReturnType<typeof pieGen>[number]>().innerRadius(r * 0.62).outerRadius(r);
    return pieGen(slices).map((p) => ({
      d: arcGen(p) || '',
      data: p.data,
    }));
  }, [slices, r]);

  return (
    <figure style={{ margin: 0, width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8, gap: 8 }}>
        <figcaption style={{ fontWeight: 700, fontSize: '0.92rem' }}>{title}</figcaption>
        <EvidenceBadge kind={evidence} />
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16, flexWrap: 'wrap' }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} role="img" aria-label={altText}>
          <g transform={`translate(${size / 2}, ${size / 2})`}>
            {arcs.map((a, idx) => (
              <path
                key={a.data.label}
                d={a.d}
                fill={a.data.color}
                tabIndex={0}
                aria-label={`${a.data.label}: ${a.data.value}%`}
                style={{
                  opacity: active ? 1 : 0,
                  transform: active ? 'scale(1)' : 'scale(0.88)',
                  transition: reducedMotion
                    ? 'none'
                    : `opacity 450ms ease ${idx * 70}ms, transform 520ms cubic-bezier(0.16,1,0.3,1) ${idx * 70}ms`,
                }}
              />
            ))}
            <text textAnchor="middle" dy="-0.1em" fill="var(--text)" fontSize={20} fontWeight={700} className="tabular-nums">
              {centerValue}
            </text>
            <text textAnchor="middle" dy="1.3em" fill="var(--subtle)" fontSize={10}>
              {centerLabel}
            </text>
          </g>
        </svg>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: '0.8rem' }}>
          {slices.map((s) => (
            <div key={s.label} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
              <span style={{ width: 10, height: 10, borderRadius: 3, background: s.color }} />
              <span style={{ color: 'var(--muted)' }}>{s.label}</span>
              <strong className="tabular-nums" style={{ marginLeft: 'auto' }}>{s.value}%</strong>
            </div>
          ))}
        </div>
      </div>
    </figure>
  );
};

export interface RadarAxis {
  label: string;
  agrivyaan: number;
  baseline: number;
}

interface RadarProps {
  title: string;
  axes: RadarAxis[];
  active: boolean;
  reducedMotion: boolean;
  evidence: EvidenceKind;
  altText: string;
}

export const Radar: React.FC<RadarProps> = ({
  title,
  axes,
  active,
  reducedMotion,
  evidence,
  altText,
}) => {
  const size = 270;
  const cx = size / 2;
  const cy = size / 2;
  const maxR = 86;

  const toPoly = (vals: number[]) =>
    vals
      .map((v, i) => {
        const angle = (Math.PI * 2 * i) / vals.length - Math.PI / 2;
        const r = (v / 100) * maxR;
        return `${cx + Math.cos(angle) * r},${cy + Math.sin(angle) * r}`;
      })
      .join(' ');

  return (
    <figure style={{ margin: 0, width: '100%' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6, gap: 8 }}>
        <figcaption style={{ fontWeight: 700, fontSize: '0.9rem' }}>{title}</figcaption>
        <EvidenceBadge kind={evidence} />
      </div>
      <svg viewBox={`0 0 ${size} ${size}`} role="img" aria-label={altText} style={{ width: '100%', maxWidth: 270, height: 'auto' }}>
        {[25, 50, 75, 100].map((lvl) => (
          <circle
            key={lvl}
            cx={cx}
            cy={cy}
            r={(lvl / 100) * maxR}
            fill="none"
            stroke="var(--chart-grid)"
          />
        ))}
        {axes.map((ax, i) => {
          const angle = (Math.PI * 2 * i) / axes.length - Math.PI / 2;
          const x2 = cx + Math.cos(angle) * maxR;
          const y2 = cy + Math.sin(angle) * maxR;
          const lx = cx + Math.cos(angle) * (maxR + 18);
          const ly = cy + Math.sin(angle) * (maxR + 18);
          return (
            <g key={ax.label} tabIndex={0} aria-label={`${ax.label}: AgriVyaan ${ax.agrivyaan}%, typical tool ${ax.baseline}%`}>
              <line x1={cx} y1={cy} x2={x2} y2={y2} stroke="var(--chart-grid)" />
              <text
                x={lx}
                y={ly}
                textAnchor="middle"
                dominantBaseline="middle"
                fill="var(--muted)"
                fontSize={9.5}
              >
                {ax.label}
              </text>
            </g>
          );
        })}
        <polygon
          points={toPoly(axes.map((a) => (active ? a.baseline : 0)))}
          fill="color-mix(in srgb, var(--warn) 18%, transparent)"
          stroke="var(--warn)"
          strokeWidth={1.6}
          style={{ transition: reducedMotion ? 'none' : 'all 550ms ease' }}
        />
        <polygon
          points={toPoly(axes.map((a) => (active ? a.agrivyaan : 0)))}
          fill="color-mix(in srgb, var(--accent) 24%, transparent)"
          stroke="var(--accent)"
          strokeWidth={2.2}
          style={{ transition: reducedMotion ? 'none' : 'all 650ms cubic-bezier(0.16,1,0.3,1)' }}
        />
      </svg>
    </figure>
  );
};

export const Sparkline: React.FC<{ values: number[]; color?: string; label: string }> = ({
  values,
  color = 'var(--accent)',
  label,
}) => {
  const w = 110;
  const h = 32;
  const xs = scaleLinear().domain([0, Math.max(1, values.length - 1)]).range([2, w - 2]);
  const ys = scaleLinear()
    .domain([Math.min(...values), Math.max(...values)])
    .range([h - 4, 4]);
  const d = d3Line<number>()
    .x((_, i) => xs(i))
    .y((v) => ys(v))
    .curve(curveMonotoneX)(values) || '';
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} role="img" aria-label={label}>
      <path d={d} fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" />
    </svg>
  );
};
