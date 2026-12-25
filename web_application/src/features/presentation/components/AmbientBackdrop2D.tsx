import React from 'react';
import { motion } from 'motion/react';

interface AmbientBackdrop2DProps {
  reducedMotion: boolean;
}

export const AmbientBackdrop2D: React.FC<AmbientBackdrop2DProps> = ({ reducedMotion }) => {
  return (
    <div
      aria-hidden="true"
      style={{
        position: 'absolute',
        inset: 0,
        pointerEvents: 'none',
        overflow: 'hidden',
        zIndex: 1,
      }}
    >
      {/* Soft drifting glassmorphic gradient orbs */}
      <motion.div
        animate={reducedMotion ? undefined : { x: [0, 36, -18, 0], y: [0, -24, 18, 0] }}
        transition={{ duration: 18, repeat: Infinity, ease: 'easeInOut' }}
        style={{
          position: 'absolute',
          top: '-12%',
          right: '-6%',
          width: '44vw',
          height: '44vw',
          borderRadius: '50%',
          background: 'radial-gradient(circle, color-mix(in srgb, var(--accent) 22%, transparent), transparent 68%)',
          filter: 'blur(38px)',
        }}
      />
      <motion.div
        animate={reducedMotion ? undefined : { x: [0, -28, 22, 0], y: [0, 26, -16, 0] }}
        transition={{ duration: 22, repeat: Infinity, ease: 'easeInOut' }}
        style={{
          position: 'absolute',
          bottom: '-14%',
          left: '-8%',
          width: '40vw',
          height: '40vw',
          borderRadius: '50%',
          background: 'radial-gradient(circle, color-mix(in srgb, var(--accent-warm) 16%, transparent), transparent 70%)',
          filter: 'blur(42px)',
        }}
      />

      {/* Animated 2D topographic crop contour lines */}
      <svg
        viewBox="0 0 1440 810"
        preserveAspectRatio="none"
        style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: 0.16 }}
      >
        <motion.path
          d="M -60 660 C 260 540, 520 740, 860 600 S 1260 500, 1520 620"
          fill="none"
          stroke="var(--accent)"
          strokeWidth="1.4"
          strokeDasharray="8 8"
          animate={reducedMotion ? undefined : { strokeDashoffset: [0, -64] }}
          transition={{ duration: 12, repeat: Infinity, ease: 'linear' }}
        />
        <motion.path
          d="M -40 160 C 310 240, 620 90, 960 210 S 1280 280, 1500 140"
          fill="none"
          stroke="var(--accent-cool)"
          strokeWidth="1.2"
          strokeDasharray="6 10"
          animate={reducedMotion ? undefined : { strokeDashoffset: [0, 64] }}
          transition={{ duration: 14, repeat: Infinity, ease: 'linear' }}
        />
      </svg>
    </div>
  );
};
