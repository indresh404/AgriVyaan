import { useState } from 'react';
import { CheckCircle2, HelpCircle, Link2, ShieldCheck, XCircle } from 'lucide-react';
import { AnimatedHeadline } from '../components/AnimatedText';
import { SourceFooter } from '../components/SourceFooter';
import type { SlideMeta, SlideProps } from '../types';

export const meta: SlideMeta = {
  title: 'Human Verification & Audit Trail',
  steps: 1,
  adSeconds: 16,
  ad: 'full',
  sources: ['lab_to_field_ai_gap'],
  notes:
    'Interactive human verification (Accept / Reject with reason / Ask expert) and SHA-256 hash-chained audit trail.',
};

type VerifyStatus = 'pending' | 'accepted_possible' | 'rejected' | 'needs_expert';
const REJECT_REASONS = ['shadow', 'soil', 'healthy leaf', 'water', 'path or object', 'other'] as const;

export default function HumanVerificationAuditSlide({ active, reducedMotion }: SlideProps) {
  const [status, setStatus] = useState<VerifyStatus>('pending');
  const [reason, setReason] = useState<string>('shadow');
  const [chain, setChain] = useState<Array<{ action: string; actor: string; hash: string }>>([
    { action: 'run_start', actor: 'indresh (operator)', hash: 'a4f9c2e1...81b0' },
    { action: 'model_hint', actor: 'leaf_classifier', hash: 'b812d0f4...39e2' },
  ]);

  const applyDecision = (next: VerifyStatus) => {
    setStatus(next);
    const label = next === 'rejected' ? `rejected (${reason})` : next;
    const pseudoHash = `${next.slice(0, 4)}e7a1...${(chain.length + 10).toString(16)}f9`;
    setChain((prev) => [...prev.slice(-3), { action: `verify:${label}`, actor: 'indresh', hash: pseudoHash }]);
  };

  const checkedCount = status === 'accepted_possible' ? 1 : 0;

  return (
    <div className="pres-stage-frame" style={{ display: 'flex', flexDirection: 'column', height: '100%', gap: 12 }}>
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
          <span className="pres-pill" style={{ background: 'rgba(108, 212, 130, 0.14)', color: 'var(--ok)', borderColor: 'var(--ok)' }}>
            Checked by a person: {checkedCount} of 1 spot
          </span>
          <span style={{ fontSize: '0.74rem', color: 'var(--muted)' }}>
            Who scanned: indresh · Model: convnext_small (hint) · Who verified: {status === 'pending' ? 'pending' : 'indresh'}
          </span>
        </div>
        <AnimatedHeadline
          text="Human Verification & Audit Trail"
          active={active}
          reducedMotion={reducedMotion}
          style={{ fontSize: 'var(--pres-h2)', marginTop: 6 }}
        />
      </div>

      <div style={{ flex: 1, minHeight: 0, minWidth: 0, display: 'grid', gridTemplateColumns: 'minmax(0, 1fr) minmax(0, 1fr)', gap: 16 }}>
        {/* Left: Simple Interactive Spot Card */}
        <div
          className="pres-glass"
          style={{
            padding: 18,
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            gap: 12,
            transition: reducedMotion ? 'none' : 'transform 260ms ease, border-color 260ms ease',
            borderColor: status === 'accepted_possible' ? 'var(--ok)' : status === 'rejected' ? 'var(--bad)' : status === 'needs_expert' ? 'var(--warn)' : 'var(--border)',
          }}
        >
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
              <strong style={{ fontSize: '1rem' }}>Spot #1 · P1 (Zone B4)</strong>
              <span className="pres-pill" style={{ fontSize: '0.72rem' }}>Status: {status}</span>
            </div>
            <p style={{ fontSize: '0.82rem', color: 'var(--muted)', margin: 0, lineHeight: 1.5 }}>
              Nothing the farmer sees calls a spot checked until a person marks it <b>accepted_possible</b> or better. Rejected spots become labelled hard negatives.
            </p>
          </div>

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={() => applyDecision('accepted_possible')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 5, padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontWeight: 700, fontSize: '0.78rem', background: 'rgba(84,214,134,0.16)', color: 'var(--ok)', border: '1px solid var(--ok)', transition: 'transform 160ms ease' }}
            >
              <CheckCircle2 size={14} /> Accept
            </button>
            <select
              aria-label="Reject reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              style={{ padding: '7px 9px', borderRadius: 8, background: 'var(--bg)', color: 'var(--text)', border: '1px solid var(--border)', fontSize: '0.78rem' }}
            >
              {REJECT_REASONS.map((r) => (
                <option key={r} value={r}>{r}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => applyDecision('rejected')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 5, padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontWeight: 700, fontSize: '0.78rem', background: 'rgba(235,87,87,0.16)', color: 'var(--bad)', border: '1px solid var(--bad)', transition: 'transform 160ms ease' }}
            >
              <XCircle size={14} /> Reject
            </button>
            <button
              type="button"
              onClick={() => applyDecision('needs_expert')}
              style={{ display: 'inline-flex', alignItems: 'center', gap: 5, padding: '7px 13px', borderRadius: 8, cursor: 'pointer', fontWeight: 700, fontSize: '0.78rem', background: 'rgba(240,179,66,0.16)', color: 'var(--warn)', border: '1px solid var(--warn)', transition: 'transform 160ms ease' }}
            >
              <HelpCircle size={14} /> Ask expert
            </button>
          </div>

          <div style={{ fontSize: '0.74rem', color: 'var(--muted)', borderTop: '1px solid var(--border)', paddingTop: 8 }}>
            Export verified labels: <code>python -m engine export-labels</code> → <code>labels.csv</code>
          </div>
        </div>

        {/* Right: Simple Hash Chain */}
        <div className="pres-glass" style={{ padding: 18, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 10 }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 800, fontSize: '0.92rem', color: 'var(--ok)' }}>
              <ShieldCheck size={17} /> SHA-256 Audit Chain
            </div>
            <span className="pres-pill" style={{ fontSize: '0.7rem' }}>chain intact</span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, flex: 1, justifyContent: 'center' }}>
            {chain.map((ev, idx) => (
              <div
                key={`${ev.action}-${idx}`}
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  padding: '8px 12px',
                  borderRadius: 10,
                  background: 'var(--bg)',
                  border: '1px solid var(--border)',
                  fontSize: '0.78rem',
                  transition: reducedMotion ? 'none' : 'all 240ms ease',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
                  <Link2 size={14} color="var(--ok)" />
                  <strong>#{idx + 1} {ev.action}</strong>
                  <span style={{ color: 'var(--muted)' }}>({ev.actor})</span>
                </div>
                <code style={{ fontSize: '0.7rem', color: 'var(--accent-cool)' }}>{ev.hash}</code>
              </div>
            ))}
          </div>

          <div style={{ fontSize: '0.74rem', color: 'var(--muted)', borderTop: '1px solid var(--border)', paddingTop: 8 }}>
            Tamper check: <code>python -m engine audit --verify</code> · Downloadable <code>audit.json</code>
          </div>
        </div>
      </div>

      <SourceFooter
        sources={meta.sources}
        extraNote="Click Accept, Reject, or Ask expert to see the hash chain grow live."
      />
    </div>
  );
}
