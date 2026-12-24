import React, { useEffect, useRef } from 'react';
import gsap from 'gsap';

interface KenBurnsProps {
  src: string;
  alt: string;
  active: boolean;
  reducedMotion?: boolean;
  className?: string;
}

export const KenBurns: React.FC<KenBurnsProps> = ({ src, alt, active, reducedMotion = false, className = '' }) => {
  const imgRef = useRef<HTMLImageElement>(null);

  useEffect(() => {
    const el = imgRef.current;
    if (!el || !active || reducedMotion) return;
    const tween = gsap.fromTo(
      el,
      { scale: 1.0, xPercent: 0, yPercent: 0 },
      { scale: 1.08, xPercent: -1.5, yPercent: -1.0, duration: 14, ease: 'none', repeat: -1, yoyo: true }
    );
    return () => {
      tween.kill();
    };
  }, [active, reducedMotion]);

  return (
    <div className={`overflow-hidden relative ${className}`}>
      <img
        ref={imgRef}
        src={src}
        alt={alt}
        loading="lazy"
        className="w-full h-full object-cover will-change-transform"
      />
    </div>
  );
};
