import { AnimatedNumber } from '../components/AnimatedNumber';
import { KenBurns } from '../components/KenBurns';
import { SourceFooter } from '../components/SourceFooter';
import interviews from '../content/interviews.json';
import type { SlideMeta, SlideProps } from '../types';

export const copy = {
  en: {
    pill: 'Ground Reality',
    title: 'Problems of the smallholder farmer',
    sub: 'Thin margins, late visual detection, and whole-crop guesswork.',
  },
  hi: {
    pill: 'ज़मीनी हकीकत',
    title: 'छोटे किसान की प्रमुख समस्याएं',
    sub: 'सीमित आय, देरी से पहचान और पूरे खेत में अनुमान से छिड़काव।',
  },
};

export const meta: SlideMeta = {
  title: 'Problems of the farmer',
  steps: 4,
  adSeconds: 14,
  sources: ['nso_2019_income', 'nso_2019_debt_share', 'fao_global_loss'],
  notes: 'Show NSO income/debt numbers alongside our field interview observations without inventing farmer counts.',
};

export default function SlideFarmerProblems({ active, step, lang, reducedMotion }: SlideProps) {
  const c = copy[lang];
  const nLabel = interviews.n ? `Based on ${interviews.n} farmer interviews (${interviews.district})` : `Field interview observations (${interviews.district})`;

  return (
    <div className="relative flex flex-col h-full justify-between gap-4">
      <div className="absolute inset-0 -z-10 opacity-20 rounded-2xl overflow-hidden pointer-events-none">
        <KenBurns src="/presentation/survey/closeup_1.webp" alt="Survey potato close-up" active={active} reducedMotion={reducedMotion} className="w-full h-full" />
        <div className="absolute inset-0 bg-gradient-to-t from-[#08120c] via-[#08120c]/70 to-[#08120c]/85" />
      </div>

      <div>
        <span className="pres-pill warm mb-2">{c.pill}</span>
        <h2 className="m-0 font-bold text-white" style={{ fontFamily: 'var(--pres-font-display)', fontSize: 'var(--pres-h2)' }}>
          {c.title}
        </h2>
        <p className="text-sm text-[var(--pres-text-muted)] mt-1 mb-0">{c.sub}</p>
      </div>

      {/* Part 1: Sourced hard numbers */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="pres-glass p-4">
          <div className="text-2xl font-bold text-[var(--pres-accent-warm)]">
            ₹<AnimatedNumber value={10218} active={active} reducedMotion={reducedMotion} />/mo
          </div>
          <div className="text-xs text-[var(--pres-text-muted)]">Average agricultural household income (NSO 2018–19)</div>
        </div>
        <div className="pres-glass p-4">
          <div className="text-2xl font-bold text-[var(--pres-danger)]">
            <AnimatedNumber value={50.2} decimals={1} suffix="%" active={active} reducedMotion={reducedMotion} />
          </div>
          <div className="text-xs text-[var(--pres-text-muted)]">Agricultural households in debt (avg ₹74,121)</div>
        </div>
        <div className="pres-glass p-4">
          <div className="text-2xl font-bold text-white">20–40%</div>
          <div className="text-xs text-[var(--pres-text-muted)]">Global crop production lost to pests &amp; diseases (FAO)</div>
        </div>
      </div>

      {/* Part 2: Own interview findings */}
      <div className="flex flex-col gap-2">
        <div className="text-xs font-semibold uppercase tracking-wider text-[var(--pres-accent)]">{nLabel}</div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {interviews.findings.map((f, idx) => {
            const visible = step >= idx + 1;
            return (
              <div
                key={f.id}
                className={`pres-glass p-4 border-l-4 border-l-[var(--pres-accent-warm)] transition-all duration-500 ${
                  visible ? 'opacity-100 translate-y-0' : 'opacity-20 translate-y-2'
                }`}
              >
                <p className="text-base font-bold text-white m-0 mb-1.5">“{f.statement}”</p>
                <p className="text-xs text-[var(--pres-text-muted)] m-0">{f.detail}</p>
              </div>
            );
          })}
        </div>
      </div>

      <SourceFooter sources={meta.sources} extraNote="Global FAO figure is not India-specific" />
    </div>
  );
}
