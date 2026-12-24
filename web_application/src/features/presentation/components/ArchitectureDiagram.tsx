import React, { useState } from 'react';

interface NodeInfo {
  id: string;
  label: string;
  x: number;
  y: number;
  role: string;
  onlineOnly?: boolean;
}

const NODES: NodeInfo[] = [
  { id: 'drone', label: 'Drone + Phone (Optix)', x: 20, y: 78, role: 'Captures low-altitude whole-crop and close-up photos.' },
  { id: 'engine', label: 'Processing Engine', x: 215, y: 78, role: 'Runs Stage 1 ExG/HSV, Stage 2 spots, change, and fusion locally.' },
  { id: 'store', label: 'Local Store (SQLite)', x: 410, y: 78, role: 'Caches scans, soil card baseline, and 180-day weak-spot memory.' },
  { id: 'online', label: 'Online Additions', x: 410, y: 12, role: 'Open-Meteo weather/ET0, Sarvam OCR & voice, cloud sync.', onlineOnly: true },
  { id: 'backend', label: 'Backend & Report', x: 605, y: 78, role: 'Generates self-contained HTML report and operator review queue.' },
  { id: 'clients', label: 'Farmer App · Web · Operator', x: 605, y: 146, role: 'Plain-language voice summary, walk-through map, and booking.' },
];

interface ArchitectureDiagramProps {
  active: boolean;
  reducedMotion?: boolean;
}

export const ArchitectureDiagram: React.FC<ArchitectureDiagramProps> = ({ reducedMotion = false }) => {
  const [showOnline, setShowOnline] = useState<boolean>(true);
  const [selected, setSelected] = useState<NodeInfo | null>(null);

  return (
    <div className="pres-glass p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowOnline(false)}
            className={`px-3 py-1 rounded-full text-xs font-semibold border transition-colors ${
              !showOnline
                ? 'bg-[var(--pres-accent)] text-[#08120c] border-transparent'
                : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
            }`}
          >
            Offline path
          </button>
          <button
            type="button"
            onClick={() => setShowOnline(true)}
            className={`px-3 py-1 rounded-full text-xs font-semibold border transition-colors ${
              showOnline
                ? 'bg-[var(--pres-info)] text-[#08120c] border-transparent'
                : 'border-[var(--pres-border)] text-[var(--pres-text-muted)]'
            }`}
          >
            Offline + Online additions
          </button>
        </div>
        <span className="text-xs text-[var(--pres-text-muted)]">
          {selected ? selected.role : 'Hover or click any node to inspect its role'}
        </span>
      </div>

      <svg viewBox="0 0 780 205" className="w-full h-auto" role="img" aria-label="AgriVyaan system architecture diagram">
        <defs>
          <marker id="arch-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
            <path d="M0 1 L9 5 L0 9 Z" fill="#74d987" />
          </marker>
          <style>{`
            .arch-wire { fill: none; stroke: rgba(116,217,135,0.65); stroke-width: 2.2; stroke-dasharray: 6 6; ${
              reducedMotion ? '' : 'animation: archFlow 2s linear infinite;'
            } }
            .arch-wire-online { stroke: rgba(91,184,245,0.75); }
            @keyframes archFlow { to { stroke-dashoffset: -24; } }
          `}</style>
        </defs>

        <path className="arch-wire" d="M170 103 L212 103" markerEnd="url(#arch-arr)" />
        <path className="arch-wire" d="M365 103 L407 103" markerEnd="url(#arch-arr)" />
        <path className="arch-wire" d="M560 103 L602 103" markerEnd="url(#arch-arr)" />
        <path className="arch-wire" d="M680 128 L680 144" markerEnd="url(#arch-arr)" />
        {showOnline && (
          <>
            <path className="arch-wire arch-wire-online" d="M485 62 L485 76" markerEnd="url(#arch-arr)" />
            <path className="arch-wire arch-wire-online" d="M560 37 C590 37, 590 95, 602 95" markerEnd="url(#arch-arr)" />
          </>
        )}

        {NODES.map((n) => {
          const muted = n.onlineOnly && !showOnline;
          const isSel = selected?.id === n.id;
          return (
            <g
              key={n.id}
              transform={`translate(${n.x}, ${n.y})`}
              onMouseEnter={() => setSelected(n)}
              onClick={() => setSelected(n)}
              style={{ cursor: 'pointer', opacity: muted ? 0.28 : 1, transition: 'opacity 0.25s ease' }}
              role="button"
              tabIndex={0}
              aria-label={`${n.label}: ${n.role}`}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setSelected(n); }}
            >
              <rect
                width="150"
                height="48"
                rx="10"
                fill={n.onlineOnly ? 'rgba(91,184,245,0.14)' : 'rgba(116,217,135,0.12)'}
                stroke={isSel ? '#f2b84b' : n.onlineOnly ? '#5bb8f5' : '#74d987'}
                strokeWidth={isSel ? 2.5 : 1.5}
              />
              <text x="75" y="28" textAnchor="middle" fill="#f3f7f2" fontSize="11.5" fontWeight="600">
                {n.label}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
