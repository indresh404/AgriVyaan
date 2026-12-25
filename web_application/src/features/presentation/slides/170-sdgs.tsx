import { AnimatedHeadline } from '../components/AnimatedText';
import { SdgTile } from '../components/SdgTile';
import { SourceFooter } from '../components/SourceFooter';
import sdgRaw from '../content/sdg.json';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Goals We Aim to Support (SDGs)',
  steps: 2,
  adSeconds: 10,
  ad: 'full',
  sources: ['census_2015_small_marginal_share'],
  notes:
    'Alignment with 7 UN Sustainable Development Goals, each tagged intended, to be measured. Uses SDG icons from assets/about/ alongside official SDG colours.',
};

interface SdgGoal {
  number: number;
  title: string;
  color: string;
  image?: string;
  how: string;
}

export default function Slide170Sdgs({ active, step, reducedMotion, t }: SlideProps) {
  const goals = sdgRaw.goals as SdgGoal[];

  return (
    <div className="pres-stage-frame">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 10 }}>
        <div>
          <span className="pres-pill">{t('UN Sustainable Development Goals', 'सतत विकास लक्ष्य')}</span>
          <AnimatedHeadline
            text={t(sdgRaw.heading, 'लक्ष्य जिनका हम समर्थन करना चाहते हैं')}
            highlightWord="support"
            active={active}
            reducedMotion={reducedMotion}
            style={{ fontSize: 'var(--pres-h2)', marginTop: 8 }}
          />
        </div>
        <span className="pres-pill warm">{sdgRaw.tag}</span>
      </div>

      <div
        style={{
          flex: 1,
          minHeight: 0,
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))',
          alignContent: 'center',
          gap: 14,
          margin: '12px 0',
        }}
      >
        {goals.map((g, idx) => (
          <SdgTile
            key={g.number}
            number={g.number}
            title={g.title}
            color={g.color}
            image={g.image}
            how={g.how}
            tag={step >= 1 ? `${sdgRaw.tag} · Goal ${g.number}` : sdgRaw.tag}
            index={idx}
            active={active}
            reducedMotion={reducedMotion}
          />
        ))}
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote={sdgRaw.note}
      />
    </div>
  );
}
