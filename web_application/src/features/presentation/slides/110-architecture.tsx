import { useEffect, useState } from 'react';
import { Wifi, WifiOff } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { ArchitectureDiagram } from '../components/ArchitectureDiagram';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'System Architecture & Hardware',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: ['battery_coverage_est'],
  notes:
    'AgriVyaan runs end-to-end offline from capture to local store and farmer report. Hardware stack uses F450 quadcopter, Raspberry Pi, Pixhawk, RGB camera, GPS M8N, and soil sensor.',
};

const HARDWARE = [
  { name: 'F450 Quadcopter', src: '/assets/about/Drone.png' },
  { name: 'Raspberry Pi', src: '/assets/about/technical/rasberry.png' },
  { name: 'Pixhawk FC', src: '/assets/about/technical/pixhawk.png' },
  { name: 'RGB Camera', src: '/assets/about/technical/camera.png' },
  { name: 'GPS M8N', src: '/assets/about/technical/gps_m8n.png' },
  { name: 'Soil Sensor', src: '/assets/about/technical/soil_sensor.png' },
];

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

      <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: 'column', justifyContent: 'center', gap: 10, margin: '8px 0' }}>
        <div className="pres-glass" style={{ padding: 14 }}>
          <ArchitectureDiagram mode={pathMode} active={active} reducedMotion={reducedMotion} />
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(120px, 1fr))', gap: 8 }}>
          {HARDWARE.map((hw) => (
            <div
              key={hw.name}
              className="pres-glass"
              style={{ padding: '7px 10px', display: 'flex', alignItems: 'center', gap: 8 }}
            >
              <img
                src={hw.src}
                alt={hw.name}
                style={{ width: 32, height: 32, objectFit: 'contain', borderRadius: 6, flexShrink: 0 }}
              />
              <span style={{ fontSize: '0.78rem', fontWeight: 600 }}>{hw.name}</span>
            </div>
          ))}
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Click or hover any node to inspect its role"
      />
    </div>
  );
}
