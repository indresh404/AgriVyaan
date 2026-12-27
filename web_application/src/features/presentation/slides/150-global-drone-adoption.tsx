import { ArrowRight, CalendarDays, FileText, Plane, Sprout } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Slide 8 — Global Agricultural Drone Adoption',
  steps: 1,
  adSeconds: 18,
  ad: 'full',
  sources: [],
  notes:
    'Slide 8 — Global agricultural drone adoption. The supplied chart reports country-level operating agricultural drone counts and density estimates as of mid-2025. These figures do not say whether drones are farmer-owned, rented, or offered as a service. Explain drone-as-a-service separately as a model for smallholders.',
};

const COUNTRY_DATA = [
  { country: 'Argentina', drones: 2000, density: 5 },
  { country: 'Brazil', drones: 12000, density: 19 },
  { country: 'China', drones: 251000, density: 196 },
  { country: 'India', drones: 7000, density: 4 },
  { country: 'Japan', drones: 19939, density: 464 },
  { country: 'South Korea', drones: 8422, density: 557 },
  { country: 'Thailand', drones: 15038, density: 70 },
  { country: 'Türkiye', drones: 6000, density: 25 },
  { country: 'United States', drones: 5410, density: 3 },
  { country: 'Vietnam', drones: 4000, density: 34 },
] as const;

const MAX_DRONES = Math.max(...COUNTRY_DATA.map(({ drones }) => drones));
const MAX_DENSITY = Math.max(...COUNTRY_DATA.map(({ density }) => density));
const EMPHASIZED_COUNTRIES = new Set(['Brazil', 'China', 'Japan']);

const COUNTRY_SPOTLIGHTS = [
  { country: 'China', value: '251,000', metric: 'reported agricultural drones', color: '#818cf8' },
  { country: 'Japan', value: '464', metric: 'drones per 1,000 km² cropland', color: '#22d3ee' },
  { country: 'Brazil', value: '12,000', metric: 'reported agricultural drones', color: '#4ade80' },
] as const;

const SERVICE_STEPS = [
  { title: 'Farmer or FPO books a visit', Icon: CalendarDays },
  { title: 'Local operator brings a shared drone', Icon: Plane },
  { title: 'Field is surveyed or treated as planned', Icon: Sprout },
  { title: 'Farmer receives findings and guidance', Icon: FileText },
];

function formatDrones(count: number) {
  return count.toLocaleString('en-IN');
}

export default function Slide150GlobalDroneAdoption({
  active,
  reducedMotion,
  t,
}: SlideProps) {
  return (
    <div
      className="pres-stage-frame"
      style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 8 }}
    >
      <div>
        <span className="pres-pill">{t('Slide 8 — Global adoption', 'स्लाइड 8 — वैश्विक उपयोग')}</span>
        <AnimatedHeadline
          text={t('Agricultural drones are in use worldwide', 'दुनिया भर में खेती के लिए ड्रोन उपयोग हो रहे हैं')}
          highlightWord={t('worldwide', 'दुनिया भर में')}
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 5 }}
        />
        <p style={{ margin: '2px 0 0', color: 'var(--text)', fontSize: '0.78rem', fontWeight: 600 }}>
          {t(
            'Reported drone counts vary by country and by cultivated area.',
            'रिपोर्ट किए गए ड्रोन की संख्या देशों और खेती के क्षेत्र के अनुसार अलग-अलग है।',
          )}
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, minmax(0, 1fr))', gap: 10 }}>
        {COUNTRY_SPOTLIGHTS.map(({ country, value, metric, color }, index) => (
          <div
            key={country}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 12,
              minWidth: 0,
              padding: '8px 13px',
              borderRadius: 12,
              background: `linear-gradient(110deg, color-mix(in srgb, ${color} 15%, var(--surface-solid)), var(--surface-solid) 72%)`,
              border: '1px solid var(--border)',
              borderLeft: `3px solid ${color}`,
              animation: active && !reducedMotion ? `slide8RowIn 350ms ease ${index * 80}ms both` : 'none',
            }}
          >
            <strong style={{ color, fontSize: '1.4rem', lineHeight: 1, fontVariantNumeric: 'tabular-nums' }}>{value}</strong>
            <span style={{ minWidth: 0 }}>
              <span style={{ display: 'block', fontSize: '0.76rem', fontWeight: 800, lineHeight: 1.15 }}>{t(country)}</span>
              <span style={{ display: 'block', marginTop: 2, color: 'var(--muted)', fontSize: '0.64rem', lineHeight: 1.2 }}>{t(metric)}</span>
            </span>
          </div>
        ))}
      </div>

      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: 'flex',
          flexDirection: 'column',
          minWidth: 0,
        }}
      >
        <section
          aria-label={t('Reported agricultural drone figures by country', 'देश के अनुसार कृषि ड्रोन के रिपोर्ट किए गए आँकड़े')}
          style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, minWidth: 0 }}
        >
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '110px minmax(0, 1.25fr) 72px minmax(0, 0.9fr) 42px',
              gap: 10,
              alignItems: 'end',
              padding: '0 12px 5px',
              borderBottom: '1px solid var(--border-strong)',
              color: 'var(--muted)',
              fontSize: '0.64rem',
              fontWeight: 800,
              lineHeight: 1.25,
            }}
          >
            <span>{t('COUNTRY', 'देश')}</span>
            <span>{t('Reported agricultural drones', 'रिपोर्ट किए गए कृषि ड्रोन')}</span>
            <span />
            <span>{t('Drones per 1,000 km² cropland', 'प्रति 1,000 km² खेती की भूमि पर ड्रोन')}</span>
            <span />
          </div>

          <div style={{ flex: 1, minHeight: 0, display: 'grid', gridTemplateRows: `repeat(${COUNTRY_DATA.length}, minmax(0, 1fr))` }}>
            {COUNTRY_DATA.map(({ country, drones, density }, index) => {
              const isEmphasized = EMPHASIZED_COUNTRIES.has(country);
              const isIndia = country === 'India';
              const countColor = isIndia ? '#f59e0b' : isEmphasized ? 'var(--accent)' : 'var(--accent-cool)';
              return (
                <div
                  key={country}
                  style={{
                    display: 'grid',
                    gridTemplateColumns: '110px minmax(0, 1.25fr) 72px minmax(0, 0.9fr) 42px',
                    gap: 10,
                    alignItems: 'center',
                    padding: '2px 12px',
                    borderBottom: '1px solid var(--border)',
                    background: isEmphasized || isIndia ? `color-mix(in srgb, ${countColor} 7%, transparent)` : 'transparent',
                    animation: active && !reducedMotion ? `slide8RowIn 300ms ease ${index * 35}ms both` : 'none',
                  }}
                >
                  <strong style={{ color: isEmphasized || isIndia ? 'var(--text)' : 'var(--muted)', fontSize: '0.75rem', lineHeight: 1.1 }}>
                    {t(country)}
                  </strong>
                  <div
                    aria-label={`${formatDrones(drones)} reported agricultural drones`}
                    style={{ height: 15, borderRadius: 999, background: 'var(--surface-strong)', overflow: 'hidden' }}
                  >
                    <div
                      style={{
                        height: '100%',
                        width: `${Math.max((drones / MAX_DRONES) * 100, 1.5)}%`,
                        borderRadius: 999,
                        background: `linear-gradient(90deg, ${countColor}, color-mix(in srgb, ${countColor} 62%, white))`,
                        transition: reducedMotion ? 'none' : 'width 900ms cubic-bezier(0.2, 0.8, 0.2, 1)',
                      }}
                    />
                  </div>
                  <strong style={{ color: isEmphasized || isIndia ? countColor : 'var(--text)', fontSize: '0.74rem', fontVariantNumeric: 'tabular-nums' }}>
                    {formatDrones(drones)}
                  </strong>
                  <div
                    aria-label={`${density} agricultural drones per 1,000 square kilometers of cropland`}
                    style={{ height: 15, borderRadius: 999, background: 'var(--surface-strong)', overflow: 'hidden' }}
                  >
                    <div
                      style={{
                        height: '100%',
                        width: `${Math.max((density / MAX_DENSITY) * 100, density > 0 ? 1.5 : 0)}%`,
                        borderRadius: 999,
                        background: 'linear-gradient(90deg, var(--accent-cool), color-mix(in srgb, var(--accent-cool) 62%, white))',
                        transition: reducedMotion ? 'none' : 'width 900ms cubic-bezier(0.2, 0.8, 0.2, 1)',
                      }}
                    />
                  </div>
                  <strong style={{ color: 'var(--accent-cool)', fontSize: '0.72rem', fontVariantNumeric: 'tabular-nums' }}>
                    {density}
                  </strong>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      <section
        aria-label={t('Illustrative drone-as-a-service workflow', 'ड्रोन-एज़-अ-सर्विस का उदाहरण')}
        style={{
          display: 'grid',
          gridTemplateColumns: '170px repeat(4, minmax(0, 1fr))',
          alignItems: 'center',
          gap: 10,
          padding: '8px 12px',
          borderRadius: 12,
          background: 'linear-gradient(100deg, color-mix(in srgb, var(--accent) 13%, var(--surface-solid)), var(--surface-solid) 58%)',
          border: '1px solid var(--border)',
        }}
      >
        <div>
          <div style={{ color: 'var(--accent)', fontSize: '0.65rem', fontWeight: 800, letterSpacing: '0.07em' }}>
            {t('DRONE-AS-A-SERVICE', 'ड्रोन-एज़-अ-सर्विस')}
          </div>
          <div style={{ color: 'var(--muted)', fontSize: '0.61rem', lineHeight: 1.25 }}>
            {t('Illustrative model', 'उदाहरण मॉडल')}
          </div>
        </div>
        {SERVICE_STEPS.map(({ title, Icon }, index) => (
          <div key={title} style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
            <span
              style={{
                width: 30,
                height: 30,
                display: 'inline-flex',
                flexShrink: 0,
                alignItems: 'center',
                justifyContent: 'center',
                borderRadius: 10,
                color: 'var(--accent)',
                background: 'var(--surface-solid)',
                border: '1px solid var(--border-strong)',
              }}
            >
              <Icon size={15} aria-hidden="true" />
            </span>
            <span style={{ minWidth: 0, color: 'var(--text)', fontSize: '0.66rem', fontWeight: 700, lineHeight: 1.25 }}>
              {t(title)}
            </span>
            {index < SERVICE_STEPS.length - 1 && (
              <ArrowRight size={14} color="var(--accent-cool)" aria-hidden="true" style={{ flexShrink: 0 }} />
            )}
          </div>
        ))}
      </section>

      <p style={{ margin: 0, color: 'var(--muted)', fontSize: '0.61rem', lineHeight: 1.25 }}>
        {t(
          'Country figures show reported drone counts, not ownership or service-model adoption.',
          'देश के आँकड़े रिपोर्ट किए गए ड्रोन बताते हैं, स्वामित्व या सेवा मॉडल को नहीं।',
        )}
      </p>

      <SourceFooter
        extraNote="Chart data: mid-2025, The Conversation; source credited in supplied graphic: Belton, Baldiga et al. (2025). Counts are reported estimates, not service-model adoption."
      />
      <style>{`
        @keyframes slide8RowIn {
          from { opacity: 0; transform: translateX(7px); }
          to { opacity: 1; transform: translateX(0); }
        }
      `}</style>
    </div>
  );
}
