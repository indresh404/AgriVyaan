import { AnimatedNumber } from '../components/AnimatedNumber';
import { AnimatedBarChart, AnimatedDonutChart } from '../components/Charts/AnimatedCharts';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Domain & Crop Focus',
    title: 'Why agriculture, and why potato?',
    lead: 'India has 146.45 million operational holdings averaging 1.08 ha. Potato is a high-value, blight-vulnerable crop suited to aerial checks.',
  },
  hi: {
    pill: 'कृषि और आलू पर ध्यान',
    title: 'कृषि क्यों, और आलू की फसल ही क्यों?',
    lead: 'भारत में 14.64 करोड़ जोतों में से 86.21% छोटे व सीमांत हैं। आलू उच्च मूल्य वाली पर रोग-संवेदनशील फसल है।',
  },
};

export const meta: SlideMeta = {
  title: 'Why agriculture, why potato',
  steps: 3,
  adSeconds: 12,
  ad: 'short',
  sources: [
    'census_2015_small_marginal_share',
    'census_2015_total_holdings',
    'census_2015_avg_holding',
    'potato_production_india',
    'potato_area_india',
    'blight_loss_range',
  ],
  notes: 'Highlight smallholder dominance (86.21%) and potato blight vulnerability (20–75% potential loss).',
};

export default function SlideWhyAgriPotato({ active, step, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];

  return (
    <div className="flex flex-col h-full justify-between gap-4">
      <div>
        <span className="pres-pill mb-2">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
          {c.title}
        </h2>
        <p className="text-sm text-[var(--pres-text-muted)] mt-1 mb-0 max-w-3xl">{c.lead}</p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="pres-glass p-3.5">
          <div className="text-2xl font-bold text-[var(--pres-accent)]">
            <AnimatedNumber value={86.21} decimals={2} suffix="%" active={active} reducedMotion={reducedMotion} />
          </div>
          <div className="text-xs text-[var(--pres-text-muted)]">Small &amp; marginal holdings (&lt; 2 ha)</div>
        </div>
        <div className="pres-glass p-3.5">
          <div className="text-2xl font-bold text-white">
            <AnimatedNumber value={1.08} decimals={2} suffix=" ha" active={active} reducedMotion={reducedMotion} />
          </div>
          <div className="text-xs text-[var(--pres-text-muted)]">Average holding size in India</div>
        </div>
        <div className="pres-glass p-3.5">
          <div className="text-2xl font-bold text-[var(--pres-accent-warm)]">
            <AnimatedNumber value={2.16} decimals={2} suffix=" M ha" active={active} reducedMotion={reducedMotion} />
          </div>
          <div className="text-xs text-[var(--pres-text-muted)]">Potato harvested area (51.3 Mt output)</div>
        </div>
        <div className="pres-glass p-3.5">
          <div className="text-2xl font-bold text-[var(--pres-danger)]">20–75%</div>
          <div className="text-xs text-[var(--pres-text-muted)]">Late blight loss range in severe seasons</div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 flex-1 items-center">
        <AnimatedDonutChart
          title="Operational holdings by farm size (India)"
          centerValue="86.21%"
          centerSub="under 2 ha"
          evidence="Sourced"
          active={active}
          reducedMotion={reducedMotion}
          segments={[
            { label: 'Marginal (<1 ha)', value: 68.45, color: '#74d987' },
            { label: 'Small (1–2 ha)', value: 17.76, color: '#f2b84b' },
            { label: 'Semi-medium & larger (>2 ha)', value: 13.79, color: '#425849' },
          ]}
        />

        <div className={`transition-opacity duration-500 ${step >= 1 ? 'opacity-100' : 'opacity-25'}`}>
          <AnimatedBarChart
            title="Key potato diseases & late blight severity range"
            xLabel="Severity / potential loss (%)"
            evidence="Sourced"
            sourceNote="ICAR-CPRI / Karnataka review"
            active={active && step >= 1}
            reducedMotion={reducedMotion}
            maxVal={100}
            data={[
              { label: 'Late blight (severe season upper bound)', value: 75, unit: '%', color: '#f06d5b', detail: 'Phytophthora infestans — rapid leaf collapse' },
              { label: 'Late blight (typical season lower bound)', value: 20, unit: '%', color: '#f2b84b', detail: 'Early visual checks narrow the window' },
              { label: 'Agriculture share of India workforce', value: 46.1, unit: '%', color: '#74d987', detail: 'Largest employment sector (PLFS)' },
            ]}
          />
        </div>
      </div>

      <SourceFooter sources={meta.sources} />
    </div>
  );
}
