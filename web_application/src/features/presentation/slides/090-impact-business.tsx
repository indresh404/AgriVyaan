import { AnimatedBarChart } from '../components/Charts/AnimatedCharts';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Impact & Sustainability',
    title: 'Intended impact & shared-fleet business model',
    sub: 'Impact items are hypotheses to be measured in trials; pricing is an estimate from the finance plan.',
  },
  hi: {
    pill: 'प्रभाव और व्यवसाय मॉडल',
    title: 'अपेक्षित प्रभाव और साझा ड्रोन सेवा मॉडल',
    sub: 'प्रभाव बिंदु परीक्षणों में मापे जाने हैं; मूल्य निर्धारण वित्तीय योजना का अनुमान है।',
  },
};

export const meta: SlideMeta = {
  title: 'Impact, benefits and business model',
  steps: 3,
  adSeconds: 14,
  sources: ['cost_per_acre_est', 'battery_coverage_est'],
  notes: 'Never claim guaranteed profit or yield increase. Tag every impact item "to be measured".',
};

export default function SlideImpactBusiness({ active, step, lang, reducedMotion }: SlideProps) {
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

      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="pres-glass p-4">
          <div className="flex justify-between items-center mb-1.5">
            <strong className="text-sm text-[var(--pres-accent)]">Intended farmer impact</strong>
            <span className="pres-pill info">To be measured</span>
          </div>
          <ul className="text-xs text-[var(--pres-text-muted)] space-y-1.5 m-0 pl-4">
            <li>Free plain-language report in farmer&apos;s language + voice.</li>
            <li>Better timing, less whole-crop guesswork.</li>
            <li>Local operator employment &amp; FPO/KVK evidence trail.</li>
          </ul>
        </div>

        <div className={`pres-glass p-4 transition-opacity duration-500 ${step >= 1 ? 'opacity-100' : 'opacity-30'}`}>
          <div className="flex justify-between items-center mb-1.5">
            <strong className="text-sm text-[var(--pres-accent-warm)]">Who pays (Hypothesis)</strong>
            <span className="pres-pill warm">Hypothesis</span>
          </div>
          <ul className="text-xs text-[var(--pres-text-muted)] space-y-1.5 m-0 pl-4">
            <li>FPOs &amp; cooperatives (bulk crop checks).</li>
            <li>Food processors &amp; seed producers (contract quality).</li>
            <li>Crop insurers (transparent loss documentation).</li>
          </ul>
        </div>

        <div className={`pres-glass p-4 transition-opacity duration-500 ${step >= 2 ? 'opacity-100' : 'opacity-30'}`}>
          <div className="flex justify-between items-center mb-1.5">
            <strong className="text-sm text-white">Three services</strong>
            <span className="pres-pill">Shared fleet</span>
          </div>
          <ul className="text-xs text-[var(--pres-text-muted)] space-y-1.5 m-0 pl-4">
            <li><strong>Crop check:</strong> Whole-crop scan + walk-through map.</li>
            <li><strong>Spraying:</strong> Targeted spot/zone spray when verified.</li>
            <li><strong>Check and spray:</strong> Combined seasonal package.</li>
          </ul>
        </div>
      </div>

      <AnimatedBarChart
        title="Unit-economics reference range (ESTIMATE — fields to be filled after FPO trials)"
        xLabel="INR per acre (estimate)"
        evidence="Estimate"
        sourceNote="Finance plan estimate"
        active={active}
        reducedMotion={reducedMotion}
        maxVal={350}
        data={[
          { label: 'Low-volume scenario (40 acres/mo)', value: 250, unit: 'INR/acre', color: '#f2b84b' },
          { label: 'High-utilisation FPO scenario (160 acres/mo)', value: 150, unit: 'INR/acre', color: '#74d987' },
        ]}
      />

      <SourceFooter sources={meta.sources} extraNote="No profit or yield claims; awaiting field validation" />
    </div>
  );
}
