import React from 'react';
import { formatSourceFooter } from '../facts';

interface SourceFooterProps {
  sources?: string[];
  allowUnverified?: boolean;
  extraNote?: string;
}

export const SourceFooter: React.FC<SourceFooterProps> = ({ sources, allowUnverified = false, extraNote }) => {
  const lines = formatSourceFooter(sources, allowUnverified);
  if (lines.length === 0 && !extraNote) return null;
  return (
    <footer className="pres-source-footer" aria-label="Slide sources">
      <span>
        {lines.length > 0 ? `Sources: ${lines.join(' · ')}` : ''}
      </span>
      {extraNote && <span>{extraNote}</span>}
    </footer>
  );
};
