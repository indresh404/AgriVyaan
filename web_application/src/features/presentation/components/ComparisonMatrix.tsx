import React from 'react';
import { motion } from 'motion/react';
import comparisonData from '../content/comparison.json';
import { MOTION } from '../theme/motion';

interface ComparisonMatrixProps {
  active: boolean;
  step: number;
  reducedMotion?: boolean;
}

const STATUS_BADGE: Record<string, { symbol: string; label: string; color: string }> = {
  yes: { symbol: '✓', label: 'Yes', color: 'var(--ok)' },
  partial: { symbol: '◐', label: 'Partial', color: 'var(--warn)' },
  no: { symbol: '✕', label: 'No', color: 'var(--subtle)' },
  unknown: { symbol: '—', label: 'Unknown', color: 'var(--subtle)' },
};

export const ComparisonMatrix: React.FC<ComparisonMatrixProps> = ({ active, step, reducedMotion = false }) => {
  const highlightAgri = step >= 1;

  return (
    <table style={{ width: '100%', textAlign: 'left', borderCollapse: 'collapse', fontSize: '0.78rem' }}>
      <thead>
        <tr style={{ borderBottom: '1px solid var(--border)' }}>
          <th style={{ padding: '7px 8px', color: 'var(--muted)', fontWeight: 600 }}>Capability</th>
          {comparisonData.columns.map((col) => (
            <th
              key={col.key}
              style={{
                padding: '7px 8px',
                textAlign: 'center',
                fontWeight: 700,
                color: col.key === 'agrivyaan' && highlightAgri ? 'var(--accent)' : 'var(--muted)',
                background: col.key === 'agrivyaan' && highlightAgri ? 'color-mix(in srgb, var(--accent) 12%, transparent)' : undefined,
                borderRadius: col.key === 'agrivyaan' ? '8px 8px 0 0' : undefined,
              }}
            >
              {col.label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {comparisonData.rows.map((row, rIdx) => (
          <tr key={row.feature} style={{ borderBottom: '1px solid var(--border)' }}>
            <td style={{ padding: '6px 8px', fontWeight: 600 }}>{row.feature}</td>
            {comparisonData.columns.map((col) => {
              const cell = row[col.key as keyof typeof row] as {
                status: string;
                verified_on?: string;
                source?: string;
              };
              const verified = Boolean(cell?.verified_on && cell?.source);
              const badge = verified ? STATUS_BADGE[cell.status] || STATUS_BADGE.unknown : STATUS_BADGE.unknown;
              return (
                <td
                  key={col.key}
                  title={cell?.source ? `${badge.label} (${cell.source}, ${cell.verified_on})` : badge.label}
                  style={{
                    padding: '6px 8px',
                    textAlign: 'center',
                    background: col.key === 'agrivyaan' && highlightAgri ? 'color-mix(in srgb, var(--accent) 10%, transparent)' : undefined,
                  }}
                >
                  <motion.span
                    initial={reducedMotion ? { opacity: 1 } : { opacity: 0, scale: 0.7 }}
                    animate={active ? { opacity: 1, scale: 1 } : { opacity: 0, scale: 0.7 }}
                    transition={{ duration: reducedMotion ? 0 : 0.25, delay: reducedMotion ? 0 : rIdx * 0.03, ease: MOTION.easeOut }}
                    style={{ display: 'inline-block', color: badge.color, fontWeight: 700 }}
                    aria-label={badge.label}
                  >
                    {badge.symbol}
                  </motion.span>
                </td>
              );
            })}
          </tr>
        ))}
      </tbody>
    </table>
  );
};
