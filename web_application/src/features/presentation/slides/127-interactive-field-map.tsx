import { useState } from 'react';
import { Camera, Crosshair, History, Layers, MapPin, Navigation } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import {
  BATTERY_PLAN_CONFIG,
  FIELD_ZONES,
  SURVEY_OVERVIEW,
  type ZoneRecord,
} from '../data/fieldSurveyData';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Interactive Field Map & Zone Evidence Inspector',
  steps: 1,
  adSeconds: 18,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Interactive 6x6 field map over the KML-aligned survey orthophoto. Distinguishes weak vegetation (amber), inspection priority (orange), captured close-ups (blue), historical memory (green), and unverified zones (grey). Note: ±0.02 m is homography reprojection error, not field GPS accuracy.',
};

const LEGEND_ITEMS = [
  { label: 'Weak vegetation', color: '#f0b342' },
  { label: 'Inspection priority', color: '#f97316' },
  { label: 'Captured close-up', color: '#3b82f6' },
  { label: 'Historical memory', color: '#22c55e' },
  { label: 'Unverified / unknown', color: '#6b7280' },
] as const;

// SVG coordinates (0..600 x 0..600) for center of each 6x6 cell
function zoneCenter(z: ZoneRecord) {
  return {
    x: z.col * 100 + 50,
    y: z.row * 100 + 50,
  };
}

export default function InteractiveFieldMapSlide({ active, reducedMotion }: SlideProps) {
  const [selectedId, setSelectedId] = useState<string>('B4');
  const [showRoute, setShowRoute] = useState<boolean>(true);
  const [showOrtho, setShowOrtho] = useState<boolean>(true);

  const selectedZone = FIELD_ZONES.find((z) => z.id === selectedId) || FIELD_ZONES[0];

  const routePoints = BATTERY_PLAN_CONFIG.sequence
    .map((id) => FIELD_ZONES.find((z) => z.id === id))
    .filter((z): z is ZoneRecord => Boolean(z))
    .map((z) => {
      const c = zoneCenter(z);
      return `${c.x},${c.y}`;
    })
    .join(' ');

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 10 }}>
      {/* Header */}
      <div style={{ flexShrink: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', gap: 10, flexWrap: 'wrap' }}>
        <div>
          <span className="pres-pill cool">Interactive Field Map · {SURVEY_OVERVIEW.areaM2} m² Potato Plot</span>
          <AnimatedHeadline
            text="Zone Map, Planned Route & Captured Evidence"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 4 }}
          />
        </div>

        {/* Layer Toggles */}
        <div className="pres-no-print" style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={() => setShowOrtho((v) => !v)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              padding: '4px 10px',
              borderRadius: 999,
              border: '1px solid var(--border)',
              background: showOrtho ? 'var(--accent)' : 'var(--surface-solid)',
              color: showOrtho ? 'var(--accent-contrast)' : 'var(--text)',
              fontSize: '0.7rem',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            <Layers size={12} /> Aerial Ortho
          </button>
          <button
            type="button"
            onClick={() => setShowRoute((v) => !v)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: 5,
              padding: '4px 10px',
              borderRadius: 999,
              border: '1px solid var(--border)',
              background: showRoute ? '#f97316' : 'var(--surface-solid)',
              color: showRoute ? '#ffffff' : 'var(--text)',
              fontSize: '0.7rem',
              fontWeight: 700,
              cursor: 'pointer',
            }}
          >
            <Navigation size={12} /> Planned Route
          </button>
        </div>
      </div>

      {/* Main Content: Left Map + Legend | Right Zone Inspector */}
      <div
        style={{
          flex: '1 1 0',
          minHeight: 0,
          minWidth: 0,
          display: 'grid',
          gridTemplateColumns: 'minmax(0, 1.05fr) minmax(0, 0.95fr)',
          gap: 14,
        }}
      >
        {/* LEFT: Interactive 6x6 Field Map */}
        <div
          className="pres-glass"
          style={{
            padding: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
            minHeight: 0,
          }}
        >
          {/* Legend */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 10px', fontSize: '0.66rem', flexShrink: 0 }}>
            {LEGEND_ITEMS.map((item) => (
              <span key={item.label} style={{ display: 'inline-flex', alignItems: 'center', gap: 4, color: 'var(--muted)', fontWeight: 600 }}>
                <span style={{ width: 9, height: 9, borderRadius: 2, background: item.color, display: 'inline-block' }} />
                {item.label}
              </span>
            ))}
          </div>

          {/* Map Viewport */}
          <div
            style={{
              flex: '1 1 0',
              minHeight: 0,
              position: 'relative',
              borderRadius: 12,
              overflow: 'hidden',
              background: '#0b1810',
              border: '1.5px solid var(--border-strong)',
              display: 'grid',
              placeItems: 'center',
            }}
          >
            <div style={{ position: 'relative', width: '100%', height: '100%', maxWidth: 440, aspectRatio: '1 / 1' }}>
              {showOrtho && (
                <img
                  src="/presentation/data/ground.webp"
                  alt="KML-aligned aerial orthophoto of the surveyed potato field"
                  style={{
                    position: 'absolute',
                    inset: 0,
                    width: '100%',
                    height: '100%',
                    objectFit: 'cover',
                    opacity: 0.72,
                  }}
                />
              )}

              {/* Field boundary outline */}
              <div
                aria-hidden="true"
                style={{
                  position: 'absolute',
                  inset: 4,
                  border: '2px dashed rgba(108, 212, 130, 0.75)',
                  borderRadius: 6,
                  pointerEvents: 'none',
                  zIndex: 1,
                }}
              />

              {/* Planned Route SVG Overlay */}
              {showRoute && (
                <svg
                  viewBox="0 0 600 600"
                  aria-hidden="true"
                  style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none', zIndex: 2 }}
                >
                  <polyline
                    points={routePoints}
                    fill="none"
                    stroke="#f97316"
                    strokeWidth="5"
                    strokeDasharray="10 7"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              )}

              {/* 6x6 Interactive Zone Grid */}
              <div
                style={{
                  position: 'relative',
                  zIndex: 3,
                  width: '100%',
                  height: '100%',
                  display: 'grid',
                  gridTemplateColumns: 'repeat(6, minmax(0, 1fr))',
                  gridTemplateRows: 'repeat(6, minmax(0, 1fr))',
                  gap: 2,
                  padding: 4,
                }}
              >
                {FIELD_ZONES.map((z) => {
                  const isSel = z.id === selectedZone.id;
                  const borderColor = isSel
                    ? '#ffffff'
                    : z.inspectionPriority === 'High'
                      ? '#f97316'
                      : z.weakVegetation
                        ? '#f0b342'
                        : 'rgba(255,255,255,0.18)';
                  const bg = isSel
                    ? 'rgba(108, 212, 130, 0.34)'
                    : z.weakVegetation
                      ? 'rgba(240, 179, 66, 0.22)'
                      : 'rgba(10, 20, 14, 0.26)';

                  return (
                    <button
                      key={z.id}
                      type="button"
                      onClick={() => setSelectedId(z.id)}
                      aria-label={`Select zone ${z.id}`}
                      style={{
                        position: 'relative',
                        borderRadius: 5,
                        border: isSel ? '2px solid #ffffff' : `1px solid ${borderColor}`,
                        background: bg,
                        color: '#ffffff',
                        cursor: 'pointer',
                        display: 'flex',
                        flexDirection: 'column',
                        justifyContent: 'space-between',
                        padding: 3,
                        fontSize: '0.62rem',
                        fontWeight: 700,
                        transition: reducedMotion ? 'none' : 'transform 140ms ease, background 140ms ease',
                        transform: isSel ? 'scale(1.04)' : 'scale(1)',
                      }}
                    >
                      <span style={{ textShadow: '0 1px 3px rgba(0,0,0,0.9)' }}>{z.id}</span>
                      <div style={{ display: 'flex', gap: 2, justifyContent: 'flex-end', alignItems: 'center' }}>
                        {z.historicalGreenPct !== undefined && (
                          <span
                            title="Historical memory"
                            style={{ width: 6, height: 6, borderRadius: '50%', background: '#22c55e' }}
                          />
                        )}
                        {z.hasCapturedCloseup && (
                          <span
                            title="Captured close-up"
                            style={{ width: 6, height: 6, borderRadius: '50%', background: '#3b82f6' }}
                          />
                        )}
                        {showRoute && z.plannedOrder && (
                          <span
                            title={`Planned waypoint #${z.plannedOrder}`}
                            style={{
                              padding: '0 4px',
                              borderRadius: 999,
                              background: '#f97316',
                              color: '#ffffff',
                              fontSize: '0.54rem',
                              fontWeight: 800,
                            }}
                          >
                            {z.plannedOrder}
                          </span>
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div style={{ fontSize: '0.64rem', color: 'var(--subtle)', flexShrink: 0 }}>
            Homography reprojection fit: ±{SURVEY_OVERVIEW.homographyErrorM} m (fitting error only, not independently measured field GPS accuracy).
          </div>
        </div>

        {/* RIGHT: Zone Inspector Panel */}
        <div
          className="pres-glass"
          style={{
            padding: 16,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: 10,
            minHeight: 0,
            overflow: 'hidden',
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <Crosshair size={17} color="var(--accent)" />
              <strong style={{ fontSize: '1.05rem' }}>Zone {selectedZone.id}</strong>
            </div>
            <span
              className="pres-pill"
              style={{
                fontSize: '0.68rem',
                background:
                  selectedZone.inspectionPriority === 'High'
                    ? 'rgba(249, 115, 22, 0.16)'
                    : selectedZone.inspectionPriority === 'Medium'
                      ? 'rgba(240, 179, 66, 0.16)'
                      : 'rgba(107, 114, 128, 0.16)',
                borderColor:
                  selectedZone.inspectionPriority === 'High'
                    ? '#f97316'
                    : selectedZone.inspectionPriority === 'Medium'
                      ? '#f0b342'
                      : '#6b7280',
                color:
                  selectedZone.inspectionPriority === 'High'
                    ? '#f97316'
                    : selectedZone.inspectionPriority === 'Medium'
                      ? '#f0b342'
                      : 'var(--muted)',
              }}
            >
              Priority: {selectedZone.inspectionPriority}
            </span>
          </div>

          {/* Distinct Category Badges (Never merged!) */}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 4,
                fontSize: '0.68rem',
                fontWeight: 700,
                padding: '3px 8px',
                borderRadius: 999,
                background: selectedZone.hasCapturedCloseup ? 'rgba(59, 130, 246, 0.16)' : 'var(--bg-elevated)',
                border: `1px solid ${selectedZone.hasCapturedCloseup ? '#3b82f6' : 'var(--border)'}`,
                color: selectedZone.hasCapturedCloseup ? '#3b82f6' : 'var(--muted)',
              }}
            >
              <Camera size={12} /> {selectedZone.hasCapturedCloseup ? 'Close-up Captured (27 Dec)' : 'No Close-up Captured'}
            </span>

            <span
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 4,
                fontSize: '0.68rem',
                fontWeight: 700,
                padding: '3px 8px',
                borderRadius: 999,
                background: selectedZone.plannedOrder ? 'rgba(249, 115, 22, 0.16)' : 'var(--bg-elevated)',
                border: `1px solid ${selectedZone.plannedOrder ? '#f97316' : 'var(--border)'}`,
                color: selectedZone.plannedOrder ? '#f97316' : 'var(--muted)',
              }}
            >
              <MapPin size={12} /> {selectedZone.plannedOrder ? `Planned Waypoint #${selectedZone.plannedOrder}` : 'Not in Route Plan'}
            </span>
          </div>

          {/* Key Zone Metrics */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
            <div style={{ padding: '8px 10px', borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.65rem', color: 'var(--subtle)', display: 'flex', alignItems: 'center', gap: 4 }}>
                <History size={11} color="#22c55e" /> Historical Green Cover
              </div>
              <div className="tabular-nums" style={{ fontSize: '1rem', fontWeight: 700, marginTop: 2 }}>
                {selectedZone.historicalGreenPct !== undefined ? `${selectedZone.historicalGreenPct.toFixed(3)}%` : 'Not recorded'}
              </div>
            </div>

            <div style={{ padding: '8px 10px', borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.65rem', color: 'var(--subtle)' }}>Times Seen (20 Dec)</div>
              <div className="tabular-nums" style={{ fontSize: '1rem', fontWeight: 700, marginTop: 2 }}>
                {selectedZone.timesSeen !== undefined ? `${selectedZone.timesSeen} times` : '—'}
              </div>
            </div>
          </div>

          {/* Latest Event & Evidence */}
          <div style={{ padding: '9px 11px', borderRadius: 10, background: 'var(--bg-elevated)', border: '1px solid var(--border)', fontSize: '0.74rem' }}>
            <div style={{ fontSize: '0.65rem', color: 'var(--subtle)', fontWeight: 700, marginBottom: 2 }}>LATEST RECORDED EVENT</div>
            <div style={{ fontWeight: 600, color: 'var(--text)' }}>{selectedZone.latestEvent}</div>
            <div style={{ marginTop: 5, fontSize: '0.7rem', color: 'var(--muted)' }}>{selectedZone.evidenceNote}</div>
          </div>

          {/* Associated Close-Up Preview (if captured) */}
          <div
            style={{
              flex: '1 1 0',
              minHeight: 0,
              borderRadius: 10,
              overflow: 'hidden',
              background: 'var(--bg)',
              border: '1px solid var(--border)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              position: 'relative',
            }}
          >
            {selectedZone.closeupImage ? (
              <img
                src={selectedZone.closeupImage}
                alt={`Captured close-up evidence for zone ${selectedZone.id}`}
                style={{ width: '100%', height: '100%', objectFit: 'contain' }}
              />
            ) : (
              <span style={{ fontSize: '0.74rem', color: 'var(--subtle)', padding: 12, textAlign: 'center' }}>
                No close-up photograph captured for Zone {selectedZone.id}. Select B4, E2, F5, C5, or E5 to view close-up evidence.
              </span>
            )}
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Click any zone A1–F6. Planned waypoints and captured close-up points are tracked as separate layers."
      />
    </div>
  );
}
