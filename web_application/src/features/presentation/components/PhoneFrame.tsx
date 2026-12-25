import React from 'react';
import { motion } from 'motion/react';
import { Mic, Volume2 } from 'lucide-react';
import { MOTION } from '../theme/motion';

interface PhoneFrameProps {
  title: string;
  status: 'implemented' | 'in_progress' | 'planned';
  summary: string;
  screenshotSrc?: string;
  screenshotAlt?: string;
  voiceState?: 'listening' | 'thinking' | 'speaking';
  active: boolean;
  reducedMotion: boolean;
}

export const PhoneFrame: React.FC<PhoneFrameProps> = ({
  title,
  status,
  summary,
  screenshotSrc,
  screenshotAlt,
  voiceState = 'speaking',
  active,
  reducedMotion,
}) => {
  const statusColor =
    status === 'implemented' ? 'var(--ok)' : status === 'in_progress' ? 'var(--warn)' : 'var(--subtle)';

  return (
    <div
      className="pres-glass"
      style={{
        width: 'min(360px, 100%)',
        margin: '0 auto',
        borderRadius: 30,
        padding: 14,
        border: '2px solid var(--border-strong)',
        boxShadow: 'var(--shadow-lg)',
        position: 'relative',
        background: 'var(--bg-elevated)',
      }}
    >
      {/* Notch */}
      <div
        style={{
          width: 72,
          height: 6,
          borderRadius: 99,
          background: 'var(--border-strong)',
          margin: '0 auto 10px',
        }}
      />

      <div
        style={{
          borderRadius: 18,
          background: 'var(--surface)',
          border: '1px solid var(--border)',
          padding: 16,
          minHeight: 370,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
          gap: 10,
          position: 'relative',
          overflow: 'hidden',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
          <strong style={{ fontSize: '0.88rem' }}>{title}</strong>
          <span
            className="pres-pill"
            style={{
              fontSize: '0.68rem',
              padding: '2px 8px',
              borderColor: statusColor,
              color: statusColor,
            }}
          >
            {status.replace('_', ' ')}
          </span>
        </div>

        {screenshotSrc ? (
          <img
            src={screenshotSrc}
            alt={screenshotAlt || title}
            style={{ width: '100%', height: 190, objectFit: 'cover', borderRadius: 12 }}
          />
        ) : (
          <div
            style={{
              flex: 1,
              borderRadius: 12,
              border: '1px dashed var(--border-strong)',
              display: 'grid',
              placeItems: 'center',
              padding: 14,
              textAlign: 'center',
              fontSize: '0.78rem',
              color: 'var(--muted)',
              position: 'relative',
            }}
          >
            <div>
              <div style={{ fontWeight: 700, color: 'var(--text)', marginBottom: 4 }}>
                App screenshot pending
              </div>
              <div>{summary}</div>
            </div>

            {/* Highlight ring */}
            {!reducedMotion && active && (
              <motion.div
                aria-hidden="true"
                animate={{ scale: [0.95, 1.05, 0.95], opacity: [0.45, 0.9, 0.45] }}
                transition={{ duration: 2.2, repeat: Infinity, ease: MOTION.easeInOut }}
                style={{
                  position: 'absolute',
                  inset: 8,
                  borderRadius: 10,
                  border: '2px solid var(--accent)',
                  pointerEvents: 'none',
                }}
              />
            )}
          </div>
        )}

        {/* Floating Sarvam Voice AI Bubble */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: 8,
            padding: '7px 10px',
            borderRadius: 999,
            background: 'var(--surface-strong)',
            border: '1px solid var(--accent)',
            fontSize: '0.74rem',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            {voiceState === 'listening' ? (
              <Mic size={14} style={{ color: 'var(--accent)' }} aria-hidden="true" />
            ) : (
              <Volume2 size={14} style={{ color: 'var(--accent-warm)' }} aria-hidden="true" />
            )}
            <span style={{ fontWeight: 600, color: 'var(--text)', textTransform: 'capitalize' }}>
              Sarvam AI: {voiceState}
            </span>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 3, height: 14 }} aria-hidden="true">
            {[0, 1, 2, 3].map((bar) => (
              <motion.span
                key={bar}
                animate={
                  active && !reducedMotion
                    ? { height: ['4px', '14px', '6px', '12px', '4px'] }
                    : { height: '6px' }
                }
                transition={{ duration: 1.1, repeat: Infinity, delay: bar * 0.14 }}
                style={{
                  width: 3,
                  borderRadius: 99,
                  background: voiceState === 'listening' ? 'var(--accent)' : 'var(--accent-warm)',
                }}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
