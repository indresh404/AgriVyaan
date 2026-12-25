import { useEffect, useState } from 'react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { Map2D } from '../components/Map2D';
import { SourceFooter } from '../components/SourceFooter';
import interviewsRaw from '../content/interviews.json';
import type { SlideMeta, SlideProps } from '../types';

interface SurveySummary {
  crop?: { name?: string; crop?: string; acres?: number; consent_confirmed?: boolean };
  stage2?: { closeup_count?: number };
}

export const meta: SlideMeta = {
  title: 'Survey Location',
  steps: 2,
  adSeconds: 8,
  ad: 'short',
  sources: ['census_2015_avg_holding'],
  notes:
    'Field survey in Pratapgarh, Uttar Pradesh on a 0.16-acre potato crop. Only district-level location is shown; exact coordinates are omitted for farmer privacy.',
};

export default function Slide080SurveyLocation({ active, step, reducedMotion, t }: SlideProps) {
  const [survey, setSurvey] = useState<SurveySummary | null>(null);

  useEffect(() => {
    fetch('/presentation/data/survey_manifest.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setSurvey(d))
      .catch(() => {});
  }, []);

  const district = interviewsRaw.district || 'Pratapgarh, Uttar Pradesh';
  const cropName = survey?.crop?.crop || interviewsRaw.crop || 'Potato';
  const acres = survey?.crop?.acres ?? 0.16;
  const closeups = survey?.stage2?.closeup_count ?? 3;

  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Ground Survey', 'सर्वेक्षण स्थान')}</span>
        <AnimatedHeadline
          text={t('One smallholder potato crop, Pratapgarh', 'प्रतापगढ़ में एक छोटा आलू खेत')}
          highlightWord="Pratapgarh"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.35fr) minmax(0, 1fr)', gap: 18, margin: '12px 0', alignItems: 'stretch' }}>
        <Map2D districtLabel={district} zoomStep={step} active={active} reducedMotion={reducedMotion} />

        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="pres-glass" style={{ padding: 15 }}>
            <div style={{ fontSize: '0.75rem', color: 'var(--subtle)' }}>District</div>
            <div style={{ fontSize: '1.15rem', fontWeight: 700 }}>{district}</div>
          </div>
          <div className="pres-glass" style={{ padding: 15 }}>
            <div style={{ fontSize: '0.75rem', color: 'var(--subtle)' }}>Crop & approximate area</div>
            <div className="tabular-nums" style={{ fontSize: '1.15rem', fontWeight: 700, textTransform: 'capitalize' }}>
              {cropName} · ~{acres} acre
            </div>
          </div>
          <div className="pres-glass" style={{ padding: 15 }}>
            <div style={{ fontSize: '0.75rem', color: 'var(--subtle)' }}>What was captured</div>
            <div className="tabular-nums" style={{ fontSize: '1.05rem', fontWeight: 700 }}>
              1 full-crop aerial + {closeups} leaf close-ups
            </div>
          </div>
          <div className="pres-glass" style={{ padding: 15 }}>
            <div style={{ fontSize: '0.75rem', color: 'var(--subtle)' }}>Survey date</div>
            <div style={{ fontSize: '1rem', fontWeight: 600 }}>
              {interviewsRaw.date ? interviewsRaw.date : 'Captured Dec 2026 (EXIF stripped)'}
            </div>
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="District-level pin only; privacy preserved"
      />
    </div>
  );
}
