import React from 'react';
import { motion } from 'motion/react';
import { MOTION } from '../theme/motion';

interface AnimatedHeadlineProps {
  text: string;
  active: boolean;
  reducedMotion: boolean;
  mode?: 'word' | 'letter';
  highlightWord?: string;
  className?: string;
  style?: React.CSSProperties;
  as?: 'h1' | 'h2' | 'h3';
}

export const AnimatedHeadline: React.FC<AnimatedHeadlineProps> = ({
  text,
  active,
  reducedMotion,
  mode = 'word',
  highlightWord,
  className = '',
  style,
  as = 'h2',
}) => {
  const Tag = as;
  const tokens = mode === 'letter' ? [...text] : text.split(' ');

  return (
    <Tag
      className={`pres-display ${className}`}
      style={{
        margin: 0,
        lineHeight: 1.12,
        ...style,
      }}
    >
      {tokens.map((tok, i) => {
        const clean = tok.replace(/[.,!?।]/g, '').toLowerCase();
        const isHighlighted = highlightWord && clean === highlightWord.toLowerCase();
        const delay = reducedMotion ? 0 : i * (mode === 'letter' ? 0.032 : 0.068);

        return (
          <span
            key={`${tok}-${i}`}
            style={{
              display: 'inline-block',
              overflow: 'hidden',
              verticalAlign: 'bottom',
              marginRight: mode === 'word' && i < tokens.length - 1 ? '0.28em' : undefined,
              position: 'relative',
            }}
          >
            <motion.span
              initial={reducedMotion ? { opacity: 0 } : { y: '105%', opacity: 0 }}
              animate={
                active
                  ? reducedMotion
                    ? { opacity: 1 }
                    : { y: '0%', opacity: 1 }
                  : reducedMotion
                    ? { opacity: 0 }
                    : { y: '105%', opacity: 0 }
              }
              transition={{
                duration: reducedMotion ? 0.2 : MOTION.durationEnterSec,
                delay,
                ease: MOTION.easeExpo,
              }}
              style={{
                display: 'inline-block',
                color: isHighlighted ? 'var(--accent)' : undefined,
                position: 'relative',
              }}
            >
              {tok === ' ' ? '\u00A0' : tok}
              {isHighlighted && (
                <motion.span
                  aria-hidden="true"
                  initial={{ scaleX: 0 }}
                  animate={active ? { scaleX: 1 } : { scaleX: 0 }}
                  transition={{
                    duration: reducedMotion ? 0 : 0.48,
                    delay: delay + 0.18,
                    ease: MOTION.easeExpo,
                  }}
                  style={{
                    position: 'absolute',
                    left: 0,
                    right: 0,
                    bottom: 2,
                    height: 3,
                    borderRadius: 99,
                    background: 'var(--accent-warm)',
                    transformOrigin: 'left center',
                  }}
                />
              )}
            </motion.span>
          </span>
        );
      })}
    </Tag>
  );
};
