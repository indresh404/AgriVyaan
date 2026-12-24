import React, { useEffect, useRef } from 'react';
import gsap from 'gsap';
import { MOTION } from '../theme/motion';

interface Milestone {
  phase: string;
  title: string;
  status: 'built' | 'next' | 'research';
  note: string;
}

const MILESTONES: Milestone[] = [
  { phase: 'Phase 1', title: 'Single drone proof', status: 'built', note: 'F450 + Pixhawk + Stage 1/2 engine' },
  { phase: 'Phase 2', title: 'Soil OCR & voice', status: 'built', note: 'Hindi summary + Fog <= 6 + Sarvam/local OCR' },
  { phase: 'Phase 3', title: 'Controlled field pilot', status: 'next', note: 'Agronomist/KVK review of starting thresholds' },
  { phase: 'Phase 4', title: 'FPO pilot', status: 'next', note: 'Shared fleet economics & operator training' },
  { phase: 'Phase 5', title: 'More crops (own data)', status: 'research', note: 'Separate calibrated datasets per crop' },
  { phase: 'Phase 6', title: 'Multispectral camera', status: 'research', note: 'Red-edge / NIR when hardware budget allows' },
  { phase: 'Phase 7', title: 'Swarm (simulation only)', status: 'research', note: 'Multi-drone coordination in simulation' },
  { phase: 'Phase 8', title: 'Scheme & insurance links', status: 'research', note: 'FPO records for PMFBY / state schemes' },
];

export const Roadmap: React.FC<{ active: boolean; reducedMotion?: boolean }> = ({ active, reducedMotion = false }) => {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !active || reducedMotion) return;
    const cards = el.querySelectorAll('.rm-card');
    const ctx = gsap.context(() => {
      gsap.fromTo(
        cards,
        { opacity: 0, y: 18 },
        { opacity: 1, y: 0, duration: 0.5, stagger: 0.06, ease: MOTION.easeOut }
      );
    }, el);
    return () => ctx.revert();
  }, [active, reducedMotion]);

  return (
    <div ref={ref} className="grid grid-cols-2 md:grid-cols-4 gap-3">
      {MILESTONES.map((m) => {
        const isBuilt = m.status === 'built';
        const isNext = m.status === 'next';
        return (
          <div
            key={m.title}
            className={`rm-card p-3.5 rounded-xl border transition-colors ${
              isBuilt
                ? 'bg-[rgba(116,217,135,0.16)] border-[var(--pres-accent)]'
                : isNext
                ? 'bg-[rgba(242,184,75,0.10)] border-[var(--pres-accent-warm)]'
                : 'bg-transparent border-dashed border-[var(--pres-border-strong)]'
            }`}
          >
            <div className="flex items-center justify-between text-[11px] mb-1">
              <span className="font-semibold text-[var(--pres-text-muted)]">{m.phase}</span>
              <span
                className={
                  isBuilt
                    ? 'text-[var(--pres-accent)] font-bold'
                    : isNext
                    ? 'text-[var(--pres-accent-warm)] font-semibold'
                    : 'text-[var(--pres-text-subtle)]'
                }
              >
                {isBuilt ? 'Built' : isNext ? 'Next trial' : 'Planned'}
              </span>
            </div>
            <h4 className="text-sm font-bold text-[var(--pres-text)] m-0 mb-1">{m.title}</h4>
            <p className="text-xs text-[var(--pres-text-muted)] m-0">{m.note}</p>
          </div>
        );
      })}
    </div>
  );
};
