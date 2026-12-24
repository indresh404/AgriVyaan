import React, { useState } from 'react';

interface BeforeAfterProps {
  beforeSrc: string;
  afterSrc: string;
  beforeLabel: string;
  afterLabel: string;
  alt: string;
}

export const BeforeAfter: React.FC<BeforeAfterProps> = ({
  beforeSrc,
  afterSrc,
  beforeLabel,
  afterLabel,
  alt,
}) => {
  const [pos, setPos] = useState<number>(52);

  return (
    <div className="relative w-full h-full min-h-[260px] rounded-xl overflow-hidden border border-[var(--pres-border)] bg-[#0c140e] select-none">
      <img src={afterSrc} alt={`${alt} — ${afterLabel}`} className="w-full h-full object-contain block" />
      <div
        className="absolute inset-0 overflow-hidden bg-[#0c140e]"
        style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}
      >
        <img src={beforeSrc} alt={`${alt} — ${beforeLabel}`} className="w-full h-full object-contain block" />
      </div>

      <div
        className="absolute top-0 bottom-0 w-0.5 bg-[var(--pres-accent-warm)] shadow-[0_0_12px_rgba(242,184,75,0.8)] pointer-events-none"
        style={{ left: `${pos}%` }}
      >
        <div className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2 w-8 h-8 rounded-full bg-[var(--pres-accent-warm)] text-[#09120c] font-bold flex items-center justify-center text-xs shadow-lg">
          ↔
        </div>
      </div>

      <span className="absolute top-2.5 left-2.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-black/70 text-white">
        {beforeLabel}
      </span>
      <span className="absolute top-2.5 right-2.5 px-2.5 py-1 rounded-md text-xs font-semibold bg-black/70 text-[var(--pres-accent)]">
        {afterLabel}
      </span>

      <input
        type="range"
        min={0}
        max={100}
        value={pos}
        aria-label={`Compare ${beforeLabel} and ${afterLabel}`}
        onChange={(e) => setPos(Number(e.target.value))}
        className="absolute inset-0 w-full h-full opacity-0 cursor-ew-resize"
      />
    </div>
  );
};
