import React from 'react';
import type { PresentationTheme } from '../types';

interface ThemeToggleProps {
  theme: PresentationTheme;
  onToggle: (buttonEl: HTMLButtonElement | null) => void;
}

export const ThemeToggle: React.FC<ThemeToggleProps> = ({ theme, onToggle }) => {
  const isDark = theme === 'dark';
  return (
    <button
      type="button"
      onClick={(e) => onToggle(e.currentTarget)}
      aria-label={isDark ? 'Switch to light theme (D)' : 'Switch to dark theme (D)'}
      title={isDark ? 'Light theme (D)' : 'Dark theme (D)'}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 6,
        padding: '6px 10px',
        borderRadius: 999,
        border: '1px solid var(--border)',
        background: 'var(--surface-strong)',
        color: 'var(--text)',
        cursor: 'pointer',
        fontSize: '0.78rem',
        fontWeight: 600,
      }}
    >
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
        style={{
          transition: 'transform 320ms cubic-bezier(0.22, 1, 0.36, 1)',
          transform: isDark ? 'rotate(0deg)' : 'rotate(180deg)',
        }}
      >
        {isDark ? (
          <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
        ) : (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
          </>
        )}
      </svg>
      <span>{isDark ? 'Dark' : 'Light'}</span>
    </button>
  );
};
