import React from 'react';
import { motion } from 'motion/react';
import { MOTION } from '../theme/motion';

interface SdgTileProps {
  number: number;
  title: string;
  color: string;
  image?: string;
  how: string;
  tag: string;
  index: number;
  active: boolean;
  reducedMotion: boolean;
}

export const SdgTile: React.FC<SdgTileProps> = ({
  number,
  title,
  color,
  image,
  how,
  tag,
  index,
  active,
  reducedMotion,
}) => {
  return (
    <motion.div
      className="pres-glass"
      initial={reducedMotion ? { opacity: 0 } : { opacity: 0, rotateX: -16, y: 14 }}
      animate={active ? { opacity: 1, rotateX: 0, y: 0 } : { opacity: 0, rotateX: -16, y: 14 }}
      transition={{ duration: reducedMotion ? 0.15 : 0.48, delay: reducedMotion ? 0 : index * 0.065, ease: MOTION.easeExpo }}
      style={{
        padding: 16,
        borderTop: `5px solid ${color}`,
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
        minWidth: 0,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
        {image ? (
          <img
            src={image}
            alt={`SDG ${number}: ${title}`}
            style={{
              width: 56,
              height: 56,
              borderRadius: 10,
              objectFit: 'cover',
              border: `2px solid ${color}`,
              flexShrink: 0,
            }}
          />
        ) : (
          <span
            className="tabular-nums"
            style={{
              display: 'inline-grid',
              placeItems: 'center',
              width: 56,
              height: 56,
              borderRadius: 10,
              background: color,
              color: '#ffffff',
              fontWeight: 800,
              fontSize: '1.35rem',
              flexShrink: 0,
            }}
          >
            {number}
          </span>
        )}
        <span style={{ fontSize: '0.72rem', color: 'var(--warn)', fontWeight: 600, textAlign: 'right' }}>{tag}</span>
      </div>
      <strong style={{ fontSize: '1.05rem', lineHeight: 1.25 }}>{title}</strong>
      <span style={{ fontSize: '0.88rem', color: 'var(--muted)', lineHeight: 1.42 }}>{how}</span>
    </motion.div>
  );
};
