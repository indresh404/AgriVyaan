import { AnimatedHeadline } from '../components/AnimatedText';
import { Radar } from '../components/Charts/D3Charts';
import { ComparisonMatrix } from '../components/ComparisonMatrix';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'What We Did Not Find Elsewhere',
  steps: 2,
  adSeconds: 11,
  ad: 'full',
  sources: ['reading_level_target', 'census_2015_small_marginal_share'],
  notes:
    'Comparison across 10 capabilities from comparison.json, verified 2026-04-10. We never claim "nobody does this" — we report what we did not find in the reviewed public tools.',
};

export default function Slide150GapsWeFill({ active, step, reducedMotion, t }: SlideProps) {
  return (
    <div className="pres-stage-frame">
      <div>
        <span className="pres-pill">{t('Capability Comparison', 'तुलनात्मक विश्लेषण')}</span>
        <AnimatedHeadline
          text={t('What we did not find elsewhere', 'जो हमें अन्यत्र एक साथ नहीं मिला')}
          highlightWord="not"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
        />
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0, 1.5fr) minmax(0, 0.9fr)', gap: 14, margin: '10px 0', alignItems: 'center' }}>
        <div className="pres-glass" style={{ padding: 12, overflowX: 'auto' }}>
          <ComparisonMatrix active={active} step={step} reducedMotion={reducedMotion} />
        </div>

        <div className="pres-glass" style={{ padding: 14, display: 'grid', placeItems: 'center' }}>
          <Radar
            title="Smallholder fit profile (target vs typical tool)"
            evidence="target"
            active={active}
            reducedMotion={reducedMotion}
            altText="Radar chart comparing AgriVyaan design targets with typical single-function tools across coverage, offline use, voice, human check, and smallholder pricing."
            axes={[
              { label: 'Whole-crop', agrivyaan: 92, baseline: 35 },
              { label: 'Offline', agrivyaan: 95, baseline: 20 },
              { label: 'Voice/Lang', agrivyaan: 90, baseline: 45 },
              { label: 'Human check', agrivyaan: 96, baseline: 25 },
              { label: 'DaaS price', agrivyaan: 88, baseline: 30 },
            ]}
          />
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Matrix entries carry verified_on dates; unknown shown as dash"
      />
    </div>
  );
}
