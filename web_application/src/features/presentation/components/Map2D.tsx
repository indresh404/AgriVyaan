import React from 'react';
import { motion } from 'motion/react';
import { MOTION } from '../theme/motion';

interface Map2DProps {
  districtLabel: string;
  zoomStep: number; // 0 = India, 1 = UP + Pratapgarh
  active: boolean;
  reducedMotion: boolean;
}

export const Map2D: React.FC<Map2DProps> = ({
  districtLabel,
  zoomStep,
  active,
  reducedMotion,
}) => {
  const isZoomed = zoomStep >= 1;

  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        height: '100%',
        minHeight: 260,
        borderRadius: 14,
        overflow: 'hidden',
        background: 'var(--bg-elevated)',
        border: '1px solid var(--border)',
      }}
    >
      <motion.svg
        viewBox="0 0 360 360"
        role="img"
        aria-label={`Simplified map of India zooming to ${districtLabel} (approximate district location)`}
        style={{ width: '100%', height: '100%', display: 'block' }}
        animate={
          active && isZoomed
            ? { scale: 2.05, x: -24, y: 26 }
            : { scale: 1, x: 0, y: 0 }
        }
        transition={{ duration: reducedMotion ? 0.15 : 0.75, ease: MOTION.easeExpo }}
      >
        {/* Subtle graticule */}
        {[72, 144, 216, 288].map((g) => (
          <g key={g}>
            <line x1={g} y1={0} x2={g} y2={360} stroke="var(--chart-grid)" strokeDasharray="3 4" />
            <line x1={0} y1={g} x2={360} y2={g} stroke="var(--chart-grid)" strokeDasharray="3 4" />
          </g>
        ))}

        {/* Simplified India outline */}
        <path
          d="M148 34 L178 46 L192 78 L224 96 L274 114 L298 134 L276 154 L250 144 L236 174 L214 212 L192 266 L168 326 L146 280 L124 224 L98 186 L74 156 L92 128 L118 110 L124 72 Z"
          fill="color-mix(in srgb, var(--accent) 16%, var(--surface-solid))"
          stroke="var(--border-strong)"
          strokeWidth="2"
          strokeLinejoin="round"
        />

        {/* Simplified Uttar Pradesh / Indo-Gangetic region */}
        <path
          d="M150 104 L196 106 L222 126 L216 148 L174 146 L146 128 Z"
          fill="color-mix(in srgb, var(--accent) 28%, transparent)"
          stroke="var(--accent)"
          strokeWidth="1.6"
        />

        {/* Approximate Pratapgarh district pulse (no exact coordinates) */}
        <g transform="translate(198, 132)">
          {!reducedMotion && (
            <motion.circle
              r={16}
              fill="none"
              stroke="var(--accent-warm)"
              strokeWidth={1.8}
              animate={{ r: [7, 20], opacity: [0.9, 0] }}
              transition={{ duration: 1.8, repeat: Infinity, ease: 'easeOut' }}
            />
          )}
          <circle r={6} fill="var(--accent-warm)" stroke="var(--bg)" strokeWidth={1.6} />
          <text
            x={10}
            y={4}
            fill="var(--text)"
            fontSize={isZoomed ? 7.5 : 10}
            fontWeight={700}
          >
            {districtLabel}
          </text>
        </g>
      </motion.svg>

      <div
        style={{
          position: 'absolute',
          left: 12,
          bottom: 10,
          padding: '4px 10px',
          borderRadius: 999,
          background: 'var(--surface-strong)',
          border: '1px solid var(--border)',
          fontSize: '0.72rem',
          color: 'var(--muted)',
        }}
      >
        Approximate district only · Exact coordinates hidden
      </div>
    </div>
  );
};
