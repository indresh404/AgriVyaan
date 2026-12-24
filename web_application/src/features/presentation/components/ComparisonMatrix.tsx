import React, { useEffect, useRef } from 'react';
import gsap from 'gsap';
import comparisonData from '../content/comparison.json';
import { MOTION } from '../theme/motion';

interface ComparisonMatrixProps {
  active: boolean;
  step: number;
  reducedMotion?: boolean;
}

const STATUS_BADGE: Record<string, { symbol: string; label: string; cls: string }> = {
  yes: { symbol: '✓', label: 'Yes', cls: 'text-[var(--pres-accent)] font-bold' },
  partial: { symbol: '◐', label: 'Partial', cls: 'text-[var(--pres-accent-warm)] font-semibold' },
  no: { symbol: '✕', label: 'No', cls: 'text-[var(--pres-text-subtle)]' },
  unknown: { symbol: '—', label: 'Unknown', cls: 'text-[var(--pres-text-subtle)]' },
};

export const ComparisonMatrix: React.FC<ComparisonMatrixProps> = ({ active, step, reducedMotion = false }) => {
  const tableRef = useRef<HTMLTableElement>(null);

  useEffect(() => {
    const el = tableRef.current;
    if (!el || !active) return;
    const cells = el.querySelectorAll('.cm-tick');
    if (reducedMotion) {
      gsap.set(cells, { opacity: 1, scale: 1 });
      return;
    }
    const ctx = gsap.context(() => {
      gsap.fromTo(
        cells,
        { opacity: 0, scale: 0.7 },
        { opacity: 1, scale: 1, duration: 0.35, stagger: 0.015, ease: MOTION.easeOut }
      );
    }, el);
    return () => ctx.revert();
  }, [active, reducedMotion]);

  const highlightAgri = step >= 1;

  return (
    <div className="pres-glass p-3 overflow-x-auto">
      <table ref={tableRef} className="w-full text-left border-collapse text-xs">
        <thead>
          <tr className="border-b border-[var(--pres-border)]">
            <th className="py-2 px-2.5 text-[var(--pres-text-muted)] font-semibold">Capability</th>
            {comparisonData.columns.map((col) => (
              <th
                key={col.key}
                className={`py-2 px-2.5 text-center font-semibold ${
                  col.key === 'agrivyaan' && highlightAgri
                    ? 'text-[var(--pres-accent)] bg-[rgba(116,217,135,0.12)] rounded-t-lg'
                    : 'text-[var(--pres-text-muted)]'
                }`}
              >
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {comparisonData.rows.map((row) => (
            <tr key={row.feature} className="border-b border-[var(--pres-border)]/50 last:border-b-0">
              <td className="py-1.5 px-2.5 text-[var(--pres-text)] font-medium">{row.feature}</td>
              {comparisonData.columns.map((col) => {
                const cell = (row as unknown as Record<string, { status: string; verified_on?: string; source?: string }>)[col.key];
                const info = STATUS_BADGE[cell?.status || 'unknown'] || STATUS_BADGE.unknown;
                const isAgri = col.key === 'agrivyaan';
                return (
                  <td
                    key={col.key}
                    title={cell ? `${info.label} · ${cell.source || ''} (${cell.verified_on || ''})` : 'Unknown'}
                    className={`py-1.5 px-2 text-center ${
                      isAgri && highlightAgri ? 'bg-[rgba(116,217,135,0.09)]' : ''
                    }`}
                  >
                    <span className={`cm-tick inline-flex items-center justify-center gap-1 ${info.cls}`}>
                      <span aria-hidden="true">{info.symbol}</span>
                      <span className="sr-only">{info.label}</span>
                    </span>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
