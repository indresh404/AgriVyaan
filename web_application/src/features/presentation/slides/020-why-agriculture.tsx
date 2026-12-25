import { useEffect, useState } from 'react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { LineRace } from '../components/Charts/D3Charts';
import { CountUp } from '../components/CountUp';
import { EvidenceBadge } from '../components/EvidenceBadge';
import { SourceFooter } from '../components/SourceFooter';
import { getVerifiedFact } from '../facts';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Why Agriculture Matters',
  steps: 3,
  adSeconds: 10,
  ad: 'full',
  sources: ['agri_workforce_share', 'agri_gdp_share', 'fao_global_loss'],
  notes:
    'Global arable land per person has halved since 1961 while population more than doubled (FAO / World Bank, Global, 1961-2021). In India, 46.1% of the workforce is in agriculture against 15.2% of GDP.',
};

const YEARS = [1961, 1980, 2000, 2021];
const POP_BILLIONS = [3.07, 4.44, 6.14, 7.89];
const ARABLE_HA_PER_PERSON = [0.36, 0.27, 0.22, 0.18];

export default function Slide020WhyAgriculture({ active, step, reducedMotion, t }: SlideProps) {
  const [yearIdx, setYearIdx] = useState<number>(3);
  const workforce = getVerifiedFact('agri_workforce_share');
  const gdp = getVerifiedFact('agri_gdp_share');
  const loss = getVerifiedFact('fao_global_loss');

  useEffect(() => {
    if (step === 0) setYearIdx(1);
    else if (step === 1) setYearIdx(2);
    else setYearIdx(3);
  }, [step]);

  const activeYear = YEARS[yearIdx];
  const activePop = POP_BILLIONS[yearIdx];
  const activeLand = ARABLE_HA_PER_PERSON[yearIdx];

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Global & India Context', 'वैश्विक और भारतीय संदर्भ')}</span>
        <AnimatedHeadline
          text={t('Less land, more people', 'कम ज़मीन, ज़्यादा लोग')}
          highlightWord="land,"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.55fr) minmax(0, 1fr)', gap: 18, alignItems: 'stretch', margin: '12px 0' }}>
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <LineRace
            title="World population vs arable land per person (1961–2021, Global)"
            xLabel="Year"
            yLabel="Index (1961 = 100)"
            evidence="sourced"
            active={active}
            reducedMotion={reducedMotion}
            scrubberX={activeYear}
            altText="Line chart showing world population rising from index 100 in 1961 to 257 in 2021 while global arable land per person fell from 100 to 50."
            series={[
              {
                id: 'pop',
                label: 'World population (index)',
                color: 'var(--chart-2)',
                unit: 'index',
                points: YEARS.map((y, i) => ({ x: y, y: Math.round((POP_BILLIONS[i] / POP_BILLIONS[0]) * 100) })),
              },
              {
                id: 'land',
                label: 'Arable land per person (index)',
                color: 'var(--chart-1)',
                unit: 'index',
                points: YEARS.map((y, i) => ({ x: y, y: Math.round((ARABLE_HA_PER_PERSON[i] / ARABLE_HA_PER_PERSON[0]) * 100) })),
              },
            ]}
          />

          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 10, flexWrap: 'wrap' }}>
            <label htmlFor="year-scrubber" style={{ fontSize: '0.78rem', fontWeight: 600, color: 'var(--muted)' }}>
              Year: <span className="tabular-nums" style={{ color: 'var(--accent-warm)' }}>{activeYear}</span>
            </label>
            <input
              id="year-scrubber"
              type="range"
              min={0}
              max={YEARS.length - 1}
              value={yearIdx}
              onChange={(e) => setYearIdx(Number(e.target.value))}
              style={{ flex: 1, accentColor: 'var(--accent)' }}
            />
            <span className="tabular-nums" style={{ fontSize: '0.78rem', color: 'var(--text)' }}>
              {activePop}B people · {activeLand} ha/person
            </span>
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {workforce && (
            <div className="pres-glass" style={{ padding: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>India workforce in agriculture</span>
                <EvidenceBadge kind="sourced" />
              </div>
              <div style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--accent)' }}>
                <CountUp value={Number(workforce.value)} decimals={1} suffix="%" active={active} reducedMotion={reducedMotion} />
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--subtle)' }}>India · {workforce.year}</div>
            </div>
          )}

          {gdp && (
            <div className="pres-glass" style={{ padding: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Agriculture share of GDP</span>
                <EvidenceBadge kind="sourced" />
              </div>
              <div style={{ fontSize: 'var(--pres-stat)', fontWeight: 700, color: 'var(--accent-cool)' }}>
                <CountUp value={Number(gdp.value)} decimals={1} suffix="%" active={active} reducedMotion={reducedMotion} />
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--subtle)' }}>India · {gdp.year}</div>
            </div>
          )}

          {loss && (
            <div className="pres-glass" style={{ padding: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>Global crop lost to pests & disease</span>
                <EvidenceBadge kind="sourced" />
              </div>
              <div className="tabular-nums" style={{ fontSize: '1.85rem', fontWeight: 700, color: 'var(--warn)' }}>
                {loss.value}%
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--subtle)' }}>Global · {loss.year}</div>
            </div>
          )}
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Time series: FAOSTAT / World Bank arable land & population (Global, 1961–2021)"
      />
    </div>
  );
}
