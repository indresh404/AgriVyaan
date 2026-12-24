import { AnimatedBarChart, AnimatedLineChart } from '../components/Charts/AnimatedCharts';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Research & Hypotheses',
    title: 'How AgriVyaan aims to do better',
    sub: 'Every estimate and design target below is a hypothesis to validate in controlled field trials.',
  },
  hi: {
    pill: 'शोध और परिकल्पना',
    title: 'एग्रीव्यान कैसे बेहतर परिणाम दे सकता है',
    sub: 'नीचे दिए गए अनुमान और लक्ष्य खेत परीक्षणों में सत्यापित किए जाने हैं।',
  },
};

export const meta: SlideMeta = {
  title: 'Research and statistics',
  steps: 3,
  adSeconds: 14,
  sources: ['reading_level_existing_apps', 'reading_level_target', 'lab_to_field_ai_gap', 'cost_per_acre_est', 'battery_coverage_est'],
  notes: 'Clearly distinguish sourced benchmarks from design targets and finance-plan estimates.',
};

export default function SlideResearchStats({ active, step, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];

  return (
    <div className="flex flex-col h-full justify-between gap-3">
      <div>
        <span className="pres-pill warm mb-1.5">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
          {c.title}
        </h2>
        <p className="text-xs text-[var(--pres-text-muted)] m-0 mt-1">{c.sub}</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 flex-1 items-stretch">
        <AnimatedBarChart
          title="Advisory reading level (Gunning Fog grade)"
          xLabel="Grade level (lower = easier)"
          evidence="Design target"
          sourceNote="textstat audit"
          active={active}
          reducedMotion={reducedMotion}
          maxVal={14}
          data={[
            { label: 'Typical agritech advisories', value: 10.5, unit: 'Fog', color: '#f06d5b', detail: 'High-school reading level' },
            { label: 'AgriVyaan summary target', value: 6.0, unit: 'Fog', color: '#74d987', detail: 'Short sentences + regional voice' },
          ]}
        />

        <AnimatedBarChart
          title="Lab-to-field AI accuracy drop (why human review stays)"
          xLabel="Accuracy (%)"
          evidence="Sourced"
          sourceNote="Cross-domain leaf study"
          active={active}
          reducedMotion={reducedMotion}
          maxVal={100}
          data={[
            { label: 'Lab dataset (uniform background)', value: 99, unit: '%', color: '#5bb8f5' },
            { label: 'Unseen field conditions', value: 31, unit: '%', color: '#f2b84b', detail: 'Lighting, soil, and clutter shift predictions' },
          ]}
        />

        <div className={`transition-opacity duration-500 ${step >= 1 ? 'opacity-100' : 'opacity-30'}`}>
          <AnimatedLineChart
            title="Cost per acre scenario (shared fleet — ESTIMATE)"
            xLabel="Acres / month"
            yLabel="INR / acre"
            evidence="Estimate"
            active={active && step >= 1}
            reducedMotion={reducedMotion}
            series={[
              {
                label: 'Estimated cost (INR/acre)',
                color: '#f2b84b',
                points: [
                  { x: '40 ac', y: 260 },
                  { x: '80 ac', y: 210 },
                  { x: '120 ac', y: 175 },
                  { x: '160 ac', y: 155 },
                ],
              },
            ]}
          />
        </div>

        <div className={`transition-opacity duration-500 ${step >= 2 ? 'opacity-100' : 'opacity-30'}`}>
          <AnimatedBarChart
            title="F450 battery coverage scenario (ESTIMATE)"
            xLabel="Acres per LiPo pack"
            evidence="Estimate"
            sourceNote="Flight plan estimate"
            active={active && step >= 2}
            reducedMotion={reducedMotion}
            maxVal={8}
            data={[
              { label: 'Conservative (windy / 30m alt)', value: 4.0, unit: 'acres', color: '#c88a4b' },
              { label: 'Nominal (calm / 40m alt)', value: 6.0, unit: 'acres', color: '#74d987' },
            ]}
          />
        </div>
      </div>

      <SourceFooter sources={meta.sources} extraNote="Cost & battery figures are estimates pending FPO trials" />
    </div>
  );
}
