import React from 'react';
import { motion } from 'motion/react';

interface KenBurnsProps {
  src: string;
  alt: string;
  active: boolean;
  reducedMotion?: boolean;
  overlay?: string;
  className?: string;
}

export const KenBurns: React.FC<KenBurnsProps> = ({
  src,
  alt,
  active,
  reducedMotion = false,
  overlay,
  className = '',
}) => {
  return (
    <div
      className={className}
      style={{
        position: 'absolute',
        inset: 0,
        overflow: 'hidden',
        zIndex: 0,
      }}
    >
      <motion.img
        src={src}
        alt={alt}
        loading="lazy"
        initial={{ scale: 1, x: '0%', y: '0%' }}
        animate={
          active && !reducedMotion
            ? { scale: [1, 1.07, 1], x: ['0%', '-1.2%', '0%'], y: ['0%', '-0.8%', '0%'] }
            : { scale: 1, x: '0%', y: '0%' }
        }
        transition={{ duration: 16, repeat: Infinity, ease: 'easeInOut' }}
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          willChange: 'transform',
        }}
      />
      {overlay && (
        <div
          aria-hidden="true"
          style={{
            position: 'absolute',
            inset: 0,
            background: overlay,
          }}
        />
      )}
    </div>
  );
};
