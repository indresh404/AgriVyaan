import React from 'react';
import './theme/fonts.css';
import './theme/tokens.css';
import { SlideshowReel } from './components/SlideshowReel';
import { prefersReducedMotion } from './theme/motion';
import { applyThemeAttribute, getInitialTheme } from './theme/theme';

interface SlideshowPlayerProps {
  onExit: () => void;
}

export const SlideshowPlayer: React.FC<SlideshowPlayerProps> = ({ onExit }) => {
  const theme = getInitialTheme();
  applyThemeAttribute(theme);
  return (
    <div className="pres-root" data-pres-theme={theme} style={{ position: 'fixed', inset: 0, zIndex: 9999 }}>
      <SlideshowReel onClose={onExit} reducedMotion={prefersReducedMotion()} />
    </div>
  );
};
