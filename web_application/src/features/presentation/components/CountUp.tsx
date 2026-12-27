import React, { useEffect, useRef, useState } from 'react';
import { animate } from 'animejs';
import { MOTION } from '../theme/motion';

interface CountUpProps {
  value: number;
  active: boolean;
  reducedMotion: boolean;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  className?: string;
  style?: React.CSSProperties;
}

export const CountUp: React.FC<CountUpProps> = ({
  value,
  active,
  reducedMotion,
  decimals = 0,
  prefix = '',
  suffix = '',
  className = '',
  style,
}) => {
  const [display, setDisplay] = useState<number>(reducedMotion ? value : 0);
  const trackerRef = useRef({ v: 0 });

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setDisplay(value);
      return;
    }
    trackerRef.current.v = 0;
    const anim = animate(trackerRef.current, {
      v: value,
      duration: MOTION.durationCountMs,
      ease: MOTION.animeEaseExpo,
      onUpdate: () => {
        setDisplay(trackerRef.current.v);
      },
    });
    return () => {
      anim.pause();
    };
  }, [active, value, reducedMotion]);

  const formatted =
    decimals > 0
      ? display.toFixed(decimals)
      : Math.round(display).toLocaleString('en-IN');

  return (
    <span className={`tabular-nums ${className}`} style={style}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  );
};
