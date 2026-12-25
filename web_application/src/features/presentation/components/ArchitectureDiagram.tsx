import React, { useState } from 'react';
import { motion } from 'motion/react';

interface ArchNode {
  id: string;
  label: string;
  sub: string;
  x: number;
  y: number;
  w: number;
  h: number;
  onlineOnly?: boolean;
  role: string;
}

const NODES: ArchNode[] = [
  { id: 'capture', label: 'Drone & Phone (Optix)', sub: 'Stage 1 + Stage 2 RGB', x: 24, y: 88, w: 170, h: 66, role: 'Captures full-crop aerial and leaf close-up photos offline.' },
  { id: 'engine', label: 'Processing Engine', sub: 'ExG, triage, fusion', x: 240, y: 88, w: 170, h: 66, role: 'Runs green-vs-soil math, weak-area ranking, and soil/weather fusion.' },
  { id: 'store', label: 'Local Store', sub: 'SQLite & report.html', x: 456, y: 88, w: 160, h: 66, role: 'Stores 180-day crop memory and self-contained offline reports.' },
  { id: 'online', label: 'Online Additions', sub: 'Weather, Sarvam OCR/Voice, Sync', x: 456, y: 196, w: 195, h: 64, onlineOnly: true, role: 'Fetches Open-Meteo ET0, runs Sarvam STT/TTS/OCR, and syncs when reachable.' },
  { id: 'backend', label: 'Backend & Auth', sub: 'FastAPI + Supabase', x: 670, y: 88, w: 155, h: 66, onlineOnly: true, role: 'Validates tokens, stores synced bookings, and serves operator portal.' },
  { id: 'clients', label: 'Farmer, Operator & Web', sub: 'App, Dashboard, Guide', x: 670, y: 196, w: 170, h: 64, role: 'Operator verifies findings; farmer gets plain-language voice report.' },
];

const EDGES = [
  { from: 'capture', to: 'engine', d: 'M 194 121 L 240 121', onlineOnly: false },
  { from: 'engine', to: 'store', d: 'M 410 121 L 456 121', onlineOnly: false },
  { from: 'store', to: 'clients', d: 'M 536 154 L 536 175 L 755 175 L 755 196', onlineOnly: false },
  { from: 'store', to: 'backend', d: 'M 616 121 L 670 121', onlineOnly: true },
  { from: 'engine', to: 'online', d: 'M 325 154 L 325 228 L 456 228', onlineOnly: true },
  { from: 'online', to: 'backend', d: 'M 651 228 L 748 228 L 748 154', onlineOnly: true },
];

interface ArchitectureDiagramProps {
  mode: 'offline' | 'online';
  active: boolean;
  reducedMotion: boolean;
}

export const ArchitectureDiagram: React.FC<ArchitectureDiagramProps> = ({
  mode,
  active,
  reducedMotion,
}) => {
  const [selected, setSelected] = useState<ArchNode>(NODES[1]);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      <svg
        viewBox="0 0 865 280"
        role="img"
        aria-label="AgriVyaan system architecture from drone and phone Optix through processing engine and local store to backend and farmer/operator apps"
        style={{ width: '100%', height: 'auto', display: 'block' }}
      >
        {EDGES.map((e, i) => {
          const disabled = mode === 'offline' && e.onlineOnly;
          return (
            <g key={`${e.from}-${e.to}`} opacity={disabled ? 0.2 : 0.9}>
              <path
                d={e.d}
                fill="none"
                stroke={e.onlineOnly ? 'var(--accent-cool)' : 'var(--accent)'}
                strokeWidth={2.4}
                strokeDasharray={e.onlineOnly ? '5 4' : undefined}
              />
              {active && !reducedMotion && !disabled && (
                <circle r={4} fill={e.onlineOnly ? 'var(--accent-cool)' : 'var(--accent-warm)'}>
                  <animateMotion dur={`${1.8 + i * 0.2}s`} repeatCount="indefinite" path={e.d} />
                </circle>
              )}
            </g>
          );
        })}

        {NODES.map((n) => {
          const disabled = mode === 'offline' && n.onlineOnly;
          const isSel = selected.id === n.id;
          return (
            <motion.g
              key={n.id}
              tabIndex={0}
              role="button"
              aria-label={`${n.label}: ${n.role}`}
              onClick={() => setSelected(n)}
              onMouseEnter={() => setSelected(n)}
              onKeyDown={(ev) => {
                if (ev.key === 'Enter' || ev.key === ' ') {
                  ev.preventDefault();
                  setSelected(n);
                }
              }}
              style={{ cursor: 'pointer', opacity: disabled ? 0.3 : 1 }}
            >
              <rect
                x={n.x}
                y={n.y}
                width={n.w}
                height={n.h}
                rx={12}
                fill="var(--surface-solid)"
                stroke={isSel ? 'var(--accent-warm)' : n.onlineOnly ? 'var(--accent-cool)' : 'var(--accent)'}
                strokeWidth={isSel ? 2.6 : 1.6}
              />
              <text x={n.x + 12} y={n.y + 26} fill="var(--text)" fontSize={12.5} fontWeight={700}>
                {n.label}
              </text>
              <text x={n.x + 12} y={n.y + 45} fill="var(--muted)" fontSize={10.5}>
                {n.sub}
              </text>
            </motion.g>
          );
        })}
      </svg>

      <div
        className="pres-glass"
        style={{
          padding: '10px 14px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          fontSize: '0.84rem',
        }}
      >
        <div>
          <strong style={{ color: 'var(--accent)' }}>{selected.label}:</strong>{' '}
          <span style={{ color: 'var(--muted)' }}>{selected.role}</span>
        </div>
        <span className="pres-pill" style={{ flexShrink: 0 }}>
          {mode === 'offline' ? 'Offline path active' : 'Online additions active'}
        </span>
      </div>
    </div>
  );
};
