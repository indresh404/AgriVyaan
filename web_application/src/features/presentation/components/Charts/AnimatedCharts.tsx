import React, { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { MOTION } from '../../theme/motion';

export type EvidenceTag = 'Sourced' | 'Estimate' | 'Design target';

export interface BarDatum {
  label: string;
  value: number;
  unit?: string;
  color?: string;
  detail?: string;
}

interface BarChartProps {
  title: string;
  xLabel: string;
  evidence: EvidenceTag;
  sourceNote?: string;
  data: BarDatum[];
  maxVal?: number;
  active: boolean;
  reducedMotion?: boolean;
}

export const AnimatedBarChart: React.FC<BarChartProps> = ({
  title,
  xLabel,
  evidence,
  sourceNote,
  data,
  maxVal,
  active,
  reducedMotion = false,
}) => {
  const rootRef = useRef<HTMLDivElement>(null);
  const [focusedIdx, setFocusedIdx] = useState<number | null>(null);
  const max = maxVal || Math.max(1, ...data.map((d) => d.value)) * 1.12;

  useEffect(() => {
    const el = rootRef.current;
    if (!el || !active) return;
    const bars = el.querySelectorAll('.av-bar-fill');
    if (reducedMotion) {
      gsap.set(bars, { scaleX: 1 });
      return;
    }
    const ctx = gsap.context(() => {
      gsap.fromTo(
        bars,
        { scaleX: 0 },
        {
          scaleX: 1,
          duration: MOTION.durationChart,
          ease: MOTION.easeExpo,
          stagger: 0.08,
          transformOrigin: 'left center',
        }
      );
    }, el);
    return () => ctx.revert();
  }, [active, reducedMotion, data]);

  const tagClass =
    evidence === 'Sourced'
      ? 'pres-pill'
      : evidence === 'Estimate'
      ? 'pres-pill warm'
      : 'pres-pill info';

  return (
    <div ref={rootRef} className="pres-glass p-4 flex flex-col gap-3" role="region" aria-label={title}>
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h4 className="font-semibold text-sm text-[var(--pres-text)] m-0">{title}</h4>
        <span className={tagClass}>{evidence}</span>
      </div>

      <div className="flex flex-col gap-2.5">
        {data.map((d, idx) => {
          const pct = Math.max(2, Math.min(100, (d.value / max) * 100));
          return (
            <div
              key={d.label}
              tabIndex={0}
              onFocus={() => setFocusedIdx(idx)}
              onBlur={() => setFocusedIdx(null)}
              onMouseEnter={() => setFocusedIdx(idx)}
              onMouseLeave={() => setFocusedIdx(null)}
              aria-label={`${d.label}: ${d.value}${d.unit ? ' ' + d.unit : ''}`}
              className="outline-none focus-visible:ring-2 focus-visible:ring-[var(--pres-accent)] rounded-md p-1 transition-colors"
            >
              <div className="flex justify-between text-xs mb-1">
                <span className="text-[var(--pres-text-muted)]">{d.label}</span>
                <span className="font-semibold tabular-nums text-[var(--pres-text)]">
                  {d.value}
                  {d.unit ? ` ${d.unit}` : ''}
                </span>
              </div>
              <div className="h-3 rounded-full bg-white/10 overflow-hidden">
                <div
                  className="av-bar-fill h-full rounded-full will-change-transform"
                  style={{
                    width: `${pct}%`,
                    background: d.color || 'linear-gradient(90deg, #4ab86b, #74d987)',
                  }}
                />
              </div>
              {focusedIdx === idx && d.detail && (
                <div className="text-[11px] text-[var(--pres-accent-warm)] mt-1">{d.detail}</div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex justify-between items-center text-[11px] text-[var(--pres-text-subtle)] pt-1 border-t border-[var(--pres-border)]">
        <span>Axis: {xLabel}</span>
        {sourceNote && <span>{sourceNote}</span>}
      </div>
    </div>
  );
};

interface DonutSegment {
  label: string;
  value: number;
  color: string;
}

interface DonutChartProps {
  title: string;
  centerValue: string;
  centerSub: string;
  evidence: EvidenceTag;
  segments: DonutSegment[];
  active: boolean;
  reducedMotion?: boolean;
}

export const AnimatedDonutChart: React.FC<DonutChartProps> = ({
  title,
  centerValue,
  centerSub,
  evidence,
  segments,
  active,
  reducedMotion = false,
}) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const total = Math.max(1e-6, segments.reduce((acc, s) => acc + s.value, 0));
  const r = 48;
  const circ = 2 * Math.PI * r;

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg || !active) return;
    const arcs = svg.querySelectorAll('.av-donut-arc');
    if (reducedMotion) {
      gsap.set(arcs, { opacity: 1 });
      return;
    }
    const ctx = gsap.context(() => {
      gsap.fromTo(
        arcs,
        { strokeDashoffset: circ, opacity: 0.2 },
        {
          strokeDashoffset: (_i, el) => Number((el as SVGElement).dataset.targetOffset || 0),
          opacity: 1,
          duration: MOTION.durationChart,
          ease: MOTION.easeExpo,
          stagger: 0.1,
        }
      );
    }, svg);
    return () => ctx.revert();
  }, [active, reducedMotion, circ, segments]);

  let acc = 0;
  const tagClass = evidence === 'Sourced' ? 'pres-pill' : evidence === 'Estimate' ? 'pres-pill warm' : 'pres-pill info';

  return (
    <div className="pres-glass p-4 flex flex-col gap-3" role="region" aria-label={title}>
      <div className="flex items-center justify-between gap-2">
        <h4 className="font-semibold text-sm text-[var(--pres-text)] m-0">{title}</h4>
        <span className={tagClass}>{evidence}</span>
      </div>
      <div className="flex items-center gap-4">
        <div className="relative w-32 h-32 shrink-0">
          <svg ref={svgRef} viewBox="0 0 120 120" className="w-full h-full -rotate-90" role="img" aria-label={`${title}: ${centerValue} ${centerSub}`}>
            <circle cx="60" cy="60" r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="14" />
            {segments.map((s) => {
              const frac = s.value / total;
              const dash = frac * circ;
              const offset = circ - dash;
              const rot = (acc / total) * 360;
              acc += s.value;
              return (
                <circle
                  key={s.label}
                  className="av-donut-arc"
                  cx="60"
                  cy="60"
                  r={r}
                  fill="none"
                  stroke={s.color}
                  strokeWidth="14"
                  strokeDasharray={`${dash} ${circ}`}
                  data-target-offset={0}
                  strokeDashoffset={offset}
                  transform={`rotate(${rot} 60 60)`}
                />
              );
            })}
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center pointer-events-none">
            <span className="text-lg font-bold tabular-nums text-[var(--pres-text)]">{centerValue}</span>
            <span className="text-[10px] text-[var(--pres-text-muted)] leading-tight px-2">{centerSub}</span>
          </div>
        </div>
        <ul className="flex flex-col gap-1.5 text-xs m-0 p-0 list-none">
          {segments.map((s) => (
            <li key={s.label} className="flex items-center gap-2 text-[var(--pres-text-muted)]">
              <span className="w-2.5 h-2.5 rounded-sm shrink-0" style={{ background: s.color }} />
              <span>{s.label}:</span>
              <strong className="tabular-nums text-[var(--pres-text)]">{s.value}%</strong>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
};

interface LineSeries {
  label: string;
  color: string;
  points: { x: string; y: number }[];
}

interface LineChartProps {
  title: string;
  xLabel: string;
  yLabel: string;
  evidence: EvidenceTag;
  series: LineSeries[];
  active: boolean;
  reducedMotion?: boolean;
}

export const AnimatedLineChart: React.FC<LineChartProps> = ({
  title,
  xLabel,
  yLabel,
  evidence,
  series,
  active,
  reducedMotion = false,
}) => {
  const svgRef = useRef<SVGSVGElement>(null);
  const allY = series.flatMap((s) => s.points.map((p) => p.y));
  const minY = Math.min(0, ...allY);
  const maxY = Math.max(10, ...allY) * 1.1;
  const xLabels = series[0]?.points.map((p) => p.x) || [];

  const W = 360;
  const H = 160;
  const padL = 36;
  const padR = 14;
  const padT = 14;
  const padB = 28;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;

  const toX = (idx: number, len: number) =>
    padL + (len <= 1 ? plotW / 2 : (idx / (len - 1)) * plotW);
  const toY = (val: number) =>
    padT + plotH - ((val - minY) / (maxY - minY || 1)) * plotH;

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg || !active) return;
    const paths = svg.querySelectorAll('.av-line-path');
    if (reducedMotion) {
      paths.forEach((p) => {
        (p as SVGPathElement).style.strokeDashoffset = '0';
      });
      return;
    }
    const ctx = gsap.context(() => {
      paths.forEach((p) => {
        const pathEl = p as SVGPathElement;
        const len = pathEl.getTotalLength ? pathEl.getTotalLength() : 400;
        gsap.fromTo(
          pathEl,
          { strokeDasharray: len, strokeDashoffset: len },
          { strokeDashoffset: 0, duration: MOTION.durationChart, ease: MOTION.easeOut }
        );
      });
    }, svg);
    return () => ctx.revert();
  }, [active, reducedMotion, series]);

  const tagClass = evidence === 'Sourced' ? 'pres-pill' : evidence === 'Estimate' ? 'pres-pill warm' : 'pres-pill info';

  return (
    <div className="pres-glass p-4 flex flex-col gap-2" role="region" aria-label={title}>
      <div className="flex items-center justify-between gap-2">
        <h4 className="font-semibold text-sm text-[var(--pres-text)] m-0">{title}</h4>
        <span className={tagClass}>{evidence}</span>
      </div>
      <svg ref={svgRef} viewBox={`0 0 ${W} ${H}`} className="w-full h-auto" role="img" aria-label={`${title} (${yLabel} vs ${xLabel})`}>
        <line x1={padL} y1={padT} x2={padL} y2={padT + plotH} stroke="rgba(255,255,255,0.2)" />
        <line x1={padL} y1={padT + plotH} x2={W - padR} y2={padT + plotH} stroke="rgba(255,255,255,0.2)" />
        {xLabels.map((lbl, i) => (
          <text key={lbl} x={toX(i, xLabels.length)} y={H - 8} textAnchor="middle" fill="#88a08e" fontSize="10">
            {lbl}
          </text>
        ))}
        {series.map((s) => {
          const d = s.points
            .map((p, i) => `${i === 0 ? 'M' : 'L'} ${toX(i, s.points.length).toFixed(1)} ${toY(p.y).toFixed(1)}`)
            .join(' ');
          return (
            <g key={s.label}>
              <path className="av-line-path" d={d} fill="none" stroke={s.color} strokeWidth="2.5" strokeLinecap="round" />
              {s.points.map((p, i) => (
                <circle key={p.x} cx={toX(i, s.points.length)} cy={toY(p.y)} r="3.5" fill={s.color}>
                  <title>{`${s.label} (${p.x}): ${p.y}`}</title>
                </circle>
              ))}
            </g>
          );
        })}
      </svg>
      <div className="flex justify-between text-[11px] text-[var(--pres-text-subtle)]">
        <span>Y: {yLabel} · X: {xLabel}</span>
        <span className="flex gap-3">
          {series.map((s) => (
            <span key={s.label} className="inline-flex items-center gap-1">
              <span className="w-2 h-2 rounded-full" style={{ background: s.color }} />
              {s.label}
            </span>
          ))}
        </span>
      </div>
    </div>
  );
};
