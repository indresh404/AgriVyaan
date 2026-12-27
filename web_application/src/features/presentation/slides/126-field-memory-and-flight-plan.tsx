import { useState } from 'react';
import { BatteryCharging, Calendar, History, Navigation } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Field Memory & Smart Battery Plan',
  steps: 1,
  adSeconds: 16,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Measured vs entered field memory (180-day expiry) and greedy battery-reserve flight planner (ESTIMATE until measured).',
};

const BATTERY_FLIGHTS = [
  { battery: 1, spots: ['P1 (B4)', 'P2 (A5)', 'P3 (C3)'], timeS: 148, budgetS: 189, marginS: 41 },
  { battery: 2, spots: ['P4 (D2)', 'P5 (E4)'], timeS: 112, budgetS: 189, marginS: 77 },
];

export default function FieldMemoryAndFlightPlanSlide({ active, reducedMotion }: SlideProps) {
  const [selectedBattery, setSelectedBattery] = useState<number>(1);
  const currentFlight = BATTERY_FLIGHTS.find((f) => f.battery === selectedBattery) || BATTERY_FLIGHTS[0];
  const pctUsed = Math.round((currentFlight.timeS / currentFlight.budgetS) * 100);

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 12 }}>
      <div>
        <span className="pres-pill warm">Field Memory &amp; Flight Plan</span>
        <AnimatedHeadline
          text="Measured Field Memory & Battery Plan"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 6 }}
        />
      </div>

      <div style={{ flex: 1, minHeight: 0, minWidth: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: 16 }}>
        {/* Left: Simple Field Memory */}
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 800, fontSize: '0.96rem' }}>
            <History size={17} color="var(--warn)" /> Digital Field Memory (180-day expiry)
          </div>

          <div style={{ padding: 12, borderRadius: 10, background: 'rgba(240,179,66,0.12)', border: '1px solid var(--warn)', fontSize: '0.82rem', lineHeight: 1.5 }}>
            <strong>1 measured scan</strong> (<code>origin: captured</code>) recorded.
            <br />
            <b>Fly the same crop again to see change.</b>
          </div>

          <ul style={{ margin: 0, paddingLeft: 18, fontSize: '0.8rem', color: 'var(--muted)', lineHeight: 1.65 }}>
            <li><b>Measured vs Entered:</b> <code>prepare_records.py</code> rows stay tagged <code>origin: entered</code> and never count as &ldquo;worse&rdquo;.</li>
            <li><b>Flight matching:</b> Compares two measured scans only with accepted <code>corners.json</code> and brightness normalisation.</li>
            <li><b>CLI:</b> <code>memory list</code> · <code>memory purge</code> · <code>scan add</code></li>
          </ul>
        </div>

        {/* Right: Simple Animated Battery Planner */}
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 12 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 800, fontSize: '0.96rem' }}>
              <BatteryCharging size={17} color="var(--ok)" /> Smart Battery Planner
            </div>
            <span className="pres-pill warm" style={{ fontSize: '0.7rem' }}>ESTIMATE · NOT FLOWN</span>
          </div>

          <div style={{ display: 'flex', gap: 8 }}>
            {BATTERY_FLIGHTS.map((fl) => (
              <button
                key={fl.battery}
                type="button"
                onClick={() => setSelectedBattery(fl.battery)}
                style={{
                  padding: '6px 14px',
                  borderRadius: 999,
                  cursor: 'pointer',
                  fontSize: '0.78rem',
                  fontWeight: 700,
                  background: selectedBattery === fl.battery ? 'var(--ok)' : 'var(--bg)',
                  color: selectedBattery === fl.battery ? '#07110b' : 'var(--text)',
                  border: '1px solid var(--border)',
                  transition: reducedMotion ? 'none' : 'all 200ms ease',
                }}
              >
                Battery {fl.battery}
              </button>
            ))}
          </div>

          <div style={{ padding: 14, borderRadius: 10, background: 'var(--bg)', border: '1px solid var(--border)', fontSize: '0.8rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 700, marginBottom: 8 }}>
              <Navigation size={15} color="var(--ok)" /> Route: {currentFlight.spots.join(' → ')}
            </div>
            <div style={{ height: 8, borderRadius: 999, background: 'rgba(128,128,128,0.18)', overflow: 'hidden', marginBottom: 8 }}>
              <div
                style={{
                  width: `${pctUsed}%`,
                  height: '100%',
                  background: 'var(--ok)',
                  borderRadius: 999,
                  transition: reducedMotion ? 'none' : 'width 350ms ease',
                }}
              />
            </div>
            <div style={{ color: 'var(--muted)' }}>
              Est. time: <b>{currentFlight.timeS} s</b> / {currentFlight.budgetS} s (30% return reserve) · Margin: <b>{currentFlight.marginS} s</b>
            </div>
          </div>

          <div style={{ fontSize: '0.74rem', color: 'var(--muted)', display: 'flex', alignItems: 'center', gap: 6, borderTop: '1px solid var(--border)', paddingTop: 8 }}>
            <Calendar size={14} style={{ flexShrink: 0 }} />
            <span>Usable flight time (4.5 min) is an ESTIMATE until measured. Exports CSV &amp; <code>.waypoints</code>.</span>
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Click Battery 1 / Battery 2 to inspect the greedy reserve-budget route."
      />
    </div>
  );
}
