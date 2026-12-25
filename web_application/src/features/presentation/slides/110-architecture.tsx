import { useEffect, useState } from 'react';
import { Wifi, WifiOff } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { ArchitectureDiagram } from '../components/ArchitectureDiagram';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'System Architecture',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: ['battery_coverage_est'],
  notes:
    'AgriVyaan runs end-to-end offline from capture to local store and farmer report. When connectivity returns, weather ET0, Sarvam OCR/voice, and backend sync activate.',
};

export default function Slide110Architecture({ active, step, reducedMotion, t }: SlideProps) {
  const [pathMode, setPathMode] = useState<'offline' | 'online'>('offline');

  useEffect(() => {
    setPathMode(step >= 1 ? 'online' : 'offline');
  }, [step]);

  return (
    <div className="pres-stage-frame">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <span className="pres-pill">{t('Offline-First Pipeline', 'ऑफ़लाइन-प्रथम आर्किटेक्चर')}</span>
          <AnimatedHeadline
            text={t('Works offline, enriches online', 'ऑफ़लाइन काम करे, ऑनलाइन जुड़ने पर समृद्ध हो')}
            highlightWord="offline,"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
          />
        </div>

        <div style={{ display: 'inline-flex', gap: 6 }}>
          <button
            type="button"
            onClick={() => setPathMode('offline')}
            className="pres-pill"
            style={{
              cursor: 'pointer',
              background: pathMode === 'offline' ? 'var(--accent)' : 'var(--surface)',
              color: pathMode === 'offline' ? 'var(--accent-contrast)' : 'var(--text)',
            }}
          >
            <WifiOff size={13} aria-hidden="true" /> Offline path
          </button>
          <button
            type="button"
            onClick={() => setPathMode('online')}
            className="pres-pill cool"
            style={{
              cursor: 'pointer',
              background: pathMode === 'online' ? 'var(--accent-cool)' : 'var(--surface)',
              color: pathMode === 'online' ? 'var(--accent-contrast)' : 'var(--text)',
            }}
          >
            <Wifi size={13} aria-hidden="true" /> Online additions
          </button>
        </div>
      </div>

      <div className="pres-glass" style={{ padding: 18, margin: '12px 0' }}>
        <ArchitectureDiagram mode={pathMode} active={active} reducedMotion={reducedMotion} />
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Click or hover any node to inspect its role"
      />
    </div>
  );
}
