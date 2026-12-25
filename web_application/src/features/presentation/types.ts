import type { ComponentType } from 'react';

export type PresentationMode = 'present' | 'ad';
export type PresentationLang = 'en' | 'hi';
export type PresentationTheme = 'light' | 'dark';

export interface FactEntry {
  key: string;
  value: number | string;
  unit: string;
  label: string;
  source: string;
  url: string;
  year: string;
  geography: string;
  confidence: 'strong' | 'moderate' | 'estimate' | 'to_verify';
  note: string;
}

export interface SlideMeta {
  title: string;
  steps: number;
  adSeconds?: number;
  ad?: 'short' | 'full';
  needs3D?: boolean;
  sources?: string[];
  allowUnverified?: boolean;
  enabled?: boolean;
  notes: string;
}

export interface SlideProps {
  active: boolean;
  step: number;
  mode: PresentationMode;
  lang: PresentationLang;
  theme: PresentationTheme;
  facts: Record<string, FactEntry>;
  reducedMotion: boolean;
  t: (en: string, hi?: string) => string;
}

export interface RegisteredSlide {
  id: string;
  filename: string;
  meta: SlideMeta;
  Component: ComponentType<SlideProps>;
}
