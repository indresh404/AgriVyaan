import React, { useEffect, useRef, useState } from 'react';
import gsap from 'gsap';
import { MOTION } from '../theme/motion';

interface AnimatedNumberProps {
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  active: boolean;
  reducedMotion?: boolean;
  className?: string;
}

export const AnimatedNumber: React.FC<AnimatedNumberProps> = ({
  value,
  decimals = 0,
  prefix = '',
  suffix = '',
  active,
  reducedMotion = false,
  className = '',
}) => {
  const [display, setDisplay] = useState<number>(reducedMotion ? value : 0);
  const objRef = useRef<{ val: number }>({ val: 0 });

  useEffect(() => {
    if (!active) return;
    if (reducedMotion) {
      setDisplay(value);
      return;
    }
    objRef.current.val = 0;
    const tween = gsap.to(objRef.current, {
      val: value,
      duration: MOTION.durationCount,
      ease: MOTION.easeOut,
      onUpdate: () => {
        setDisplay(objRef.current.val);
      },
    });
    return () => {
      tween.kill();
    };
  }, [value, active, reducedMotion]);

  const formatted = display.toLocaleString('en-IN', {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });

  return (
    <span className={`tabular-nums ${className}`}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  );
};
