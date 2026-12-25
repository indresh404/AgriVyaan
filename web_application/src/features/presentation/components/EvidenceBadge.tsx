import React from 'react';
import { CheckCircle2, Compass, Target, TriangleAlert } from 'lucide-react';

export type EvidenceKind = 'sourced' | 'estimate' | 'target' | 'to_measure';

interface EvidenceBadgeProps {
  kind: EvidenceKind;
  label?: string;
}

const CONFIG: Record<EvidenceKind, { text: string; cls: string; Icon: React.FC<{ size?: number }> }> = {
  sourced: { text: 'Sourced', cls: 'pres-pill', Icon: CheckCircle2 },
  estimate: { text: 'Estimate', cls: 'pres-pill warm', Icon: TriangleAlert },
  target: { text: 'Design target', cls: 'pres-pill cool', Icon: Target },
  to_measure: { text: 'To be measured', cls: 'pres-pill warm', Icon: Compass },
};

export const EvidenceBadge: React.FC<EvidenceBadgeProps> = ({ kind, label }) => {
  const cfg = CONFIG[kind];
  const Icon = cfg.Icon;
  return (
    <span className={cfg.cls} style={{ fontSize: '0.7rem', padding: '2px 9px' }}>
      <Icon size={12} aria-hidden="true" />
      <span>{label || cfg.text}</span>
    </span>
  );
};
