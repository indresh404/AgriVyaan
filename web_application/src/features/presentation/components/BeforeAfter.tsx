import React, { useState } from 'react';

interface BeforeAfterProps {
  beforeSrc: string;
  afterSrc: string;
  beforeLabel: string;
  afterLabel: string;
  alt?: string;
  beforeAlt?: string;
  afterAlt?: string;
}

export const BeforeAfter: React.FC<BeforeAfterProps> = ({
  beforeSrc,
  afterSrc,
  beforeLabel,
  afterLabel,
  alt = 'Comparison image',
  beforeAlt,
  afterAlt,
}) => {
  const [pos, setPos] = useState<number>(52);

  return (
    <div
      style={{
        position: 'relative',
        width: '100%',
        height: '100%',
        minHeight: 240,
        borderRadius: 12,
        overflow: 'hidden',
        border: '1px solid var(--border)',
        background: '#0c140e',
        userSelect: 'none',
      }}
    >
      <img
        src={afterSrc}
        alt={afterAlt || `${alt} — ${afterLabel}`}
        style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
      />
      <div
        style={{
          position: 'absolute',
          inset: 0,
          overflow: 'hidden',
          background: '#0c140e',
          clipPath: `inset(0 ${100 - pos}% 0 0)`,
        }}
      >
        <img
          src={beforeSrc}
          alt={beforeAlt || `${alt} — ${beforeLabel}`}
          style={{ width: '100%', height: '100%', objectFit: 'contain', display: 'block' }}
        />
      </div>

      <div
        aria-hidden="true"
        style={{
          position: 'absolute',
          top: 0,
          bottom: 0,
          width: 2,
          background: 'var(--accent-warm)',
          boxShadow: '0 0 12px rgba(240, 179, 66, 0.7)',
          pointerEvents: 'none',
          left: `${pos}%`,
        }}
      >
        <div
          style={{
            position: 'absolute',
            top: '50%',
            transform: 'translate(-50%, -50%)',
            width: 30,
            height: 30,
            borderRadius: 999,
            background: 'var(--accent-warm)',
            color: '#09120c',
            fontWeight: 700,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            fontSize: 12,
          }}
        >
          ↔
        </div>
      </div>

      <span
        style={{
          position: 'absolute',
          top: 10,
          left: 10,
          padding: '3px 9px',
          borderRadius: 6,
          fontSize: '0.72rem',
          fontWeight: 600,
          background: 'rgba(0,0,0,0.72)',
          color: '#ffffff',
        }}
      >
        {beforeLabel}
      </span>
      <span
        style={{
          position: 'absolute',
          top: 10,
          right: 10,
          padding: '3px 9px',
          borderRadius: 6,
          fontSize: '0.72rem',
          fontWeight: 600,
          background: 'rgba(0,0,0,0.72)',
          color: '#6cd482',
        }}
      >
        {afterLabel}
      </span>

      <input
        type="range"
        min={0}
        max={100}
        value={pos}
        aria-label={`Compare ${beforeLabel} and ${afterLabel}`}
        onChange={(e) => setPos(Number(e.target.value))}
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          opacity: 0,
          cursor: 'ew-resize',
        }}
      />
    </div>
  );
};
