import React, { useEffect, useState } from 'react';
import {
  AlertTriangle, CheckCircle2, ChevronDown, ChevronUp, HelpCircle,
  History, MapPin, RefreshCw, ShieldCheck,
} from 'lucide-react';

interface EvidenceItem {
  id: string;
  evidence_type: string;
  metric_name: string;
  previous_value?: string | null;
  current_value?: string | null;
  unit?: string | null;
  data_source: string;
  evidence_summary: string;
}

interface QuestionItem {
  id: string;
  question_order: number;
  question_text: string;
  farmer_explanation: string;
  operator_explanation?: {
    why_generated?: string;
    evidence_values?: Array<{ label: string; value: unknown; unit?: string; origin?: string; source?: string }>;
  };
  answer_options: string[];
}

interface ComparisonItem {
  question_id: string;
  question_text: string;
  farmer_response?: { selected_answer?: string; additional_notes?: string } | null;
  operator_response?: { selected_answer?: string; additional_notes?: string } | null;
  has_conflict: boolean;
}

interface AuditItem {
  id: string;
  actor_role: string;
  action_type: string;
  event_source: string;
  reason?: string | null;
  created_at: string;
}

interface InquiryRecord {
  id: string;
  field_id: number;
  field_name?: string;
  crop_name?: string;
  zone_id: string;
  inquiry_type: string;
  title: string;
  trigger_reason: string;
  priority: string;
  status: string;
  latitude?: number | null;
  longitude?: number | null;
  location_accuracy?: number | null;
  reassessment_summary?: {
    updated_explanation?: string;
    recommended_next_step?: string;
    conflict_count?: number;
  } | null;
  created_at: string;
  updated_at: string;
}

interface InquiryBundle {
  inquiry: InquiryRecord;
  evidence: EvidenceItem[];
  questions: QuestionItem[];
  response_comparison: ComparisonItem[];
  timeline: AuditItem[];
}

const INITIAL_BUNDLES: InquiryBundle[] = [
  {
    inquiry: {
      id: 'inq-b5-1001',
      field_id: 1,
      field_name: 'North Potato Plot',
      crop_name: 'Potato',
      zone_id: 'B5',
      inquiry_type: 'conflicting_evidence',
      title: 'Conflicting crop & soil signals in Zone B5',
      trigger_reason:
        'Declining vegetation detected in Zone B5, while available soil and weather records do not fully explain the change.',
      priority: 'high',
      status: 'awaiting_verification',
      latitude: 25.95142,
      longitude: 82.18465,
      location_accuracy: 4.5,
      created_at: '2026-12-31T08:30:00Z',
      updated_at: '2026-12-31T10:15:00Z',
    },
    evidence: [
      {
        id: 'ev-1',
        evidence_type: 'camera_observation',
        metric_name: 'Aerial anomaly score',
        previous_value: '0.21',
        current_value: '0.72',
        unit: '0-1 index',
        data_source: 'Stage 1 aerial vision',
        evidence_summary: 'Aerial anomaly score rose from 0.21 to 0.72.',
      },
      {
        id: 'ev-2',
        evidence_type: 'ai_prediction',
        metric_name: 'Close-up disease classifier',
        current_value: 'Early Blight (41.0%)',
        data_source: 'ixrbhii/potato-disease-convnext',
        evidence_summary: 'Confidence below threshold; marked uncertain.',
      },
      {
        id: 'ev-3',
        evidence_type: 'soil_record',
        metric_name: 'Soil Health Card',
        current_value: 'pH 6.4 · Moisture 42% · N 210',
        data_source: 'soil_health',
        evidence_summary: 'Soil baseline within normal range.',
      },
    ],
    questions: [
      {
        id: 'q-1',
        question_order: 1,
        question_text: 'Have you noticed yellowing on the leaves in this area?',
        farmer_explanation: 'Weaker green colour in Zone B5 may indicate early nutrient or water stress.',
        operator_explanation: {
          why_generated: 'Aerial greenness dropped in Zone B5; ground check of chlorosis required.',
          evidence_values: [
            { label: 'Aerial anomaly score', value: 0.72, unit: '0-1', origin: 'measured', source: 'Stage 1' },
            { label: 'Canopy cover', value: 0.54, unit: 'fraction', origin: 'measured', source: 'Stage 1' },
          ],
        },
        answer_options: ['Yes', 'No', 'Not sure', 'Not applicable'],
      },
      {
        id: 'q-2',
        question_order: 2,
        question_text: 'Have you noticed insects or animals damaging the plants?',
        farmer_explanation: 'Insect damage is one possible reason for declining growth in Zone B5.',
        operator_explanation: {
          why_generated: 'Soil does not explain the drop; biotic pest pressure must be verified.',
          evidence_values: [
            { label: 'Close-up model', value: 'Early Blight (41%)', origin: 'model_predicted', source: 'ConvNeXt-Small' },
            { label: 'Soil pH / Moisture', value: '6.4 / 42%', origin: 'fetched', source: 'soil_health' },
          ],
        },
        answer_options: ['Yes', 'No', 'Not sure', 'Not applicable'],
      },
    ],
    response_comparison: [
      {
        question_id: 'q-1',
        question_text: 'Have you noticed yellowing on the leaves in this area?',
        farmer_response: { selected_answer: 'Yes' },
        operator_response: { selected_answer: 'Yes' },
        has_conflict: false,
      },
      {
        question_id: 'q-2',
        question_text: 'Have you noticed insects or animals damaging the plants?',
        farmer_response: { selected_answer: 'No' },
        operator_response: { selected_answer: 'Yes', additional_notes: 'Aphids on lower leaves' },
        has_conflict: true,
      },
    ],
    timeline: [
      {
        id: 'a-1',
        actor_role: 'ai',
        action_type: 'inquiry_created',
        event_source: 'ai',
        reason: 'Conflicting vegetation & soil signals in Zone B5.',
        created_at: '2026-12-31T08:30:00Z',
      },
      {
        id: 'a-2',
        actor_role: 'farmer',
        action_type: 'farmer_response_submitted',
        event_source: 'farmer',
        reason: 'Farmer submitted checklist responses.',
        created_at: '2026-12-31T09:40:00Z',
      },
      {
        id: 'a-3',
        actor_role: 'operator',
        action_type: 'conflict_detected',
        event_source: 'system',
        reason: 'Farmer and operator responses differ on insect presence.',
        created_at: '2026-12-31T10:15:00Z',
      },
    ],
  },
  {
    inquiry: {
      id: 'inq-a3-1002',
      field_id: 1,
      field_name: 'North Potato Plot',
      crop_name: 'Potato',
      zone_id: 'A3',
      inquiry_type: 'unexplained_growth_change',
      title: 'Unexplained growth decline in Zone A3',
      trigger_reason: 'Canopy cover in Zone A3 decreased from 0.78 to 0.59 across measured scans.',
      priority: 'normal',
      status: 'pending',
      latitude: 25.95085,
      longitude: 82.18392,
      location_accuracy: 6.0,
      created_at: '2026-12-31T09:00:00Z',
      updated_at: '2026-12-31T09:00:00Z',
    },
    evidence: [
      {
        id: 'ev-a3-1',
        evidence_type: 'historical_observation',
        metric_name: 'Vegetation canopy cover',
        previous_value: '0.78',
        current_value: '0.59',
        unit: 'fraction (0-1)',
        data_source: 'crop_memory',
        evidence_summary: 'Canopy cover decreased by 0.19 since previous scan.',
      },
    ],
    questions: [
      {
        id: 'q-a3-1',
        question_order: 1,
        question_text: 'Are there visible spots, brown patches, or holes on the leaves?',
        farmer_explanation: 'Checks if weak growth in Zone A3 is linked to leaf lesions or chewing.',
        operator_explanation: {
          why_generated: 'No close-up image yet for Zone A3; visual lesion check needed.',
          evidence_values: [
            { label: 'Canopy cover', value: 0.59, unit: 'fraction', origin: 'measured', source: 'Stage 1' },
          ],
        },
        answer_options: ['Yes', 'No', 'Not sure', 'Not applicable'],
      },
    ],
    response_comparison: [
      {
        question_id: 'q-a3-1',
        question_text: 'Are there visible spots, brown patches, or holes on the leaves?',
        farmer_response: null,
        operator_response: null,
        has_conflict: false,
      },
    ],
    timeline: [
      {
        id: 'a-a3-1',
        actor_role: 'ai',
        action_type: 'inquiry_created',
        event_source: 'ai',
        reason: 'Unexplained canopy decline detected in Zone A3.',
        created_at: '2026-12-31T09:00:00Z',
      },
    ],
  },
];

const cardStyle: React.CSSProperties = {
  background: '#fff',
  border: '1px solid #e5e5dc',
  borderRadius: 12,
  padding: 18,
  boxShadow: '0 3px 14px rgba(40,48,32,.035)',
};

export const FieldInquiriesView: React.FC = () => {
  const [bundles, setBundles] = useState<InquiryBundle[]>(INITIAL_BUNDLES);
  const [selectedId, setSelectedId] = useState<string>(INITIAL_BUNDLES[0].inquiry.id);
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [expandedWhy, setExpandedWhy] = useState<Record<string, boolean>>({});
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [note, setNote] = useState('');
  const [toast, setToast] = useState('');

  useEffect(() => {
    const base = (import.meta.env.VITE_BACKEND_URL as string | undefined)?.replace(/\/+$/, '');
    if (!base) return;
    fetch(`${base}/api/field-inquiries`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.items?.length) {
          const mapped: InquiryBundle[] = data.items.map((inq: InquiryRecord) => ({
            inquiry: inq,
            evidence: [],
            questions: [],
            response_comparison: [],
            timeline: [],
          }));
          setBundles(mapped);
          setSelectedId(mapped[0].inquiry.id);
        }
      })
      .catch(() => {});
  }, []);

  const filtered = bundles.filter((b) => statusFilter === 'all' || b.inquiry.status === statusFilter);
  const active = bundles.find((b) => b.inquiry.id === selectedId) || filtered[0] || bundles[0];
  const remainingCount = bundles.filter((b) => !['verified', 'resolved', 'archived'].includes(b.inquiry.status)).length;

  const updateActiveBundle = (updater: (b: InquiryBundle) => InquiryBundle) => {
    setBundles((prev) => prev.map((b) => (b.inquiry.id === active.inquiry.id ? updater(b) : b)));
  };

  const handleSubmitOperatorAnswers = () => {
    const answeredEntries = Object.entries(answers).filter(([qid]) =>
      active.questions.some((q) => q.id === qid)
    );
    if (!answeredEntries.length) {
      setToast('Select at least one operator answer first.');
      return;
    }
    const now = new Date().toISOString();
    updateActiveBundle((b) => {
      const nextComp = b.response_comparison.map((c) => {
        const picked = answers[c.question_id];
        if (!picked) return c;
        const fAns = c.farmer_response?.selected_answer;
        return {
          ...c,
          operator_response: { selected_answer: picked, additional_notes: note || undefined },
          has_conflict: Boolean(fAns && fAns !== picked),
        };
      });
      return {
        ...b,
        inquiry: {
          ...b.inquiry,
          status: b.inquiry.status === 'pending' ? 'in_progress' : b.inquiry.status,
          updated_at: now,
        },
        response_comparison: nextComp,
        timeline: [
          ...b.timeline,
          {
            id: `aud-${Date.now()}`,
            actor_role: 'operator',
            action_type: 'operator_response_submitted',
            event_source: 'operator',
            reason: `Operator submitted ${answeredEntries.length} observation(s).`,
            created_at: now,
          },
        ],
      };
    });
    setToast('Operator observations saved.');
  };

  const handleReassess = () => {
    const now = new Date().toISOString();
    const conflicts = active.response_comparison.filter((c) => c.has_conflict).length;
    updateActiveBundle((b) => ({
      ...b,
      inquiry: {
        ...b.inquiry,
        updated_at: now,
        reassessment_summary: {
          conflict_count: conflicts,
          updated_explanation:
            conflicts > 0
              ? `Preserved original AI evidence. ${conflicts} response conflict(s) require verification.`
              : 'Combined AI evidence with operator & farmer observations. Field Memory updated.',
          recommended_next_step:
            conflicts > 0
              ? 'Verify conflicting observation on site before closing.'
              : 'Mark inquiry verified and monitor in next scan.',
        },
      },
      timeline: [
        ...b.timeline,
        {
          id: `aud-${Date.now()}`,
          actor_role: 'ai',
          action_type: 'ai_reassessment_executed',
          event_source: 'ai',
          reason: 'Evidence reassessed & Field Memory updated.',
          created_at: now,
        },
      ],
    }));
    setToast('Evidence reassessed and Field Memory updated.');
  };

  const handleStatusChange = (status: string) => {
    const now = new Date().toISOString();
    updateActiveBundle((b) => ({
      ...b,
      inquiry: { ...b.inquiry, status, updated_at: now },
      timeline: [
        ...b.timeline,
        {
          id: `aud-${Date.now()}`,
          actor_role: 'operator',
          action_type: status === 'verified' ? 'inquiry_verified' : 'status_changed',
          event_source: 'operator',
          reason: `Operator marked inquiry as ${status}.`,
          created_at: now,
        },
      ],
    }));
    setToast(`Inquiry marked ${status}.`);
  };

  return (
    <div style={{ maxWidth: 1320, margin: '0 auto', padding: '26px 32px 42px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', marginBottom: 20 }}>
        <div>
          <div style={{ fontSize: 11, fontWeight: 700, letterSpacing: '.09em', color: '#74836c' }}>
            FIELD INTELLIGENCE / OPERATOR VERIFICATION
          </div>
          <h1 style={{ fontFamily: 'Georgia, serif', fontSize: 32, fontWeight: 500, margin: '6px 0', color: '#202a1e' }}>
            Field Inquiries
          </h1>
          <p style={{ fontSize: 13.5, color: '#777c72', margin: 0 }}>
            Inspect uncertain zones, compare farmer & operator observations, and verify findings.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10, alignItems: 'center' }}>
          <span
            style={{
              padding: '7px 12px',
              borderRadius: 20,
              background: '#fff7ed',
              border: '1px solid #fed7aa',
              color: '#9a3412',
              fontSize: 12,
              fontWeight: 700,
            }}
          >
            {remainingCount} Remaining
          </span>
          <button
            className="op-btn op-btn-secondary"
            onClick={() => setToast('Refreshed field inquiry queue.')}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      {toast && (
        <div
          style={{
            ...cardStyle,
            marginBottom: 14,
            padding: '10px 14px',
            background: '#eff4e9',
            color: '#425b3a',
            fontSize: 12.5,
            fontWeight: 600,
          }}
        >
          {toast}
        </div>
      )}

      <div style={{ display: 'flex', gap: 8, marginBottom: 16, flexWrap: 'wrap' }}>
        {[
          ['all', 'All'],
          ['pending', 'Pending'],
          ['in_progress', 'Active'],
          ['awaiting_verification', 'Awaiting Verification'],
          ['verified', 'Verified'],
          ['resolved', 'Resolved'],
        ].map(([k, lbl]) => (
          <button
            key={k}
            onClick={() => setStatusFilter(k)}
            style={{
              padding: '6px 12px',
              borderRadius: 20,
              border: '1px solid #dcdcd2',
              background: statusFilter === k ? '#466142' : '#fff',
              color: statusFilter === k ? '#fff' : '#4a5246',
              fontSize: 12,
              fontWeight: 600,
              cursor: 'pointer',
            }}
          >
            {lbl}
          </button>
        ))}
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '360px 1fr', gap: 18, alignItems: 'start' }}>
        {/* Left: Inquiry Queue */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {filtered.map((b) => {
            const inq = b.inquiry;
            const isSel = inq.id === active.inquiry.id;
            return (
              <button
                key={inq.id}
                onClick={() => setSelectedId(inq.id)}
                style={{
                  ...cardStyle,
                  textAlign: 'left',
                  cursor: 'pointer',
                  borderColor: isSel ? '#466142' : '#e5e5dc',
                  background: isSel ? '#f7f9f5' : '#fff',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <span style={{ fontSize: 11, fontWeight: 800, color: '#466142' }}>Zone {inq.zone_id}</span>
                  <span style={{ fontSize: 10, fontWeight: 700, textTransform: 'uppercase', color: '#8a6425' }}>
                    {inq.priority} · {inq.status.replace(/_/g, ' ')}
                  </span>
                </div>
                <div style={{ fontSize: 14, fontWeight: 700, color: '#202a1e', marginBottom: 4 }}>{inq.title}</div>
                <div style={{ fontSize: 12, color: '#6b7066', lineHeight: 1.4 }}>{inq.trigger_reason}</div>
              </button>
            );
          })}
        </div>

        {/* Right: Operator Inspection Detail */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 12 }}>
              <div>
                <div style={{ fontSize: 11, fontWeight: 700, color: '#74836c' }}>
                  {active.inquiry.field_name} · {active.inquiry.crop_name} · Zone {active.inquiry.zone_id}
                </div>
                <h2 style={{ fontFamily: 'Georgia, serif', fontSize: 22, margin: '4px 0 6px' }}>
                  {active.inquiry.title}
                </h2>
                <p style={{ fontSize: 13, color: '#5c6258', margin: 0 }}>{active.inquiry.trigger_reason}</p>
              </div>
              <div style={{ display: 'flex', gap: 8 }}>
                <button className="op-btn op-btn-secondary" onClick={() => handleStatusChange('verified')}>
                  <ShieldCheck size={14} /> Verify
                </button>
                <button className="op-btn op-btn-primary" onClick={() => handleStatusChange('resolved')}>
                  <CheckCircle2 size={14} /> Resolve
                </button>
              </div>
            </div>

            {active.inquiry.latitude != null && active.inquiry.longitude != null && (
              <div style={{ marginTop: 12, fontSize: 12, color: '#466142', display: 'flex', alignItems: 'center', gap: 6 }}>
                <MapPin size={14} />
                GPS: {active.inquiry.latitude.toFixed(5)}, {active.inquiry.longitude.toFixed(5)} (±{active.inquiry.location_accuracy ?? '?'}m)
              </div>
            )}
          </div>

          {/* Technical Evidence */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 10 }}>Technical Evidence</div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 10 }}>
              {active.evidence.map((ev) => (
                <div key={ev.id} style={{ padding: 10, borderRadius: 8, background: '#f8f8f4', border: '1px solid #ecece4' }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: '#52634b' }}>{ev.metric_name}</div>
                  <div style={{ fontSize: 14, fontWeight: 700, margin: '3px 0' }}>{ev.current_value ?? 'N/A'}</div>
                  <div style={{ fontSize: 11, color: '#7a7f75' }}>{ev.data_source}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Operator Checklist + Explanations */}
          <div style={cardStyle}>
            <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 10 }}>Operator Verification Checklist</div>
            {active.questions.map((q) => {
              const open = Boolean(expandedWhy[q.id]);
              return (
                <div key={q.id} style={{ padding: 12, borderRadius: 10, background: '#f9faf7', border: '1px solid #e5e5dc', marginBottom: 10 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                    <strong style={{ fontSize: 13 }}>
                      {q.question_order}. {q.question_text}
                    </strong>
                    <button
                      onClick={() => setExpandedWhy((p) => ({ ...p, [q.id]: !p[q.id] }))}
                      style={{ border: 0, background: 'transparent', color: '#466142', fontSize: 11.5, fontWeight: 700, cursor: 'pointer', display: 'flex', alignItems: 'center', gap: 4 }}
                    >
                      <HelpCircle size={13} /> Why? {open ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
                    </button>
                  </div>
                  <div style={{ display: 'flex', gap: 6, marginTop: 8, flexWrap: 'wrap' }}>
                    {q.answer_options.map((opt) => (
                      <button
                        key={opt}
                        onClick={() => setAnswers((p) => ({ ...p, [q.id]: opt }))}
                        style={{
                          padding: '5px 10px',
                          borderRadius: 16,
                          border: '1px solid #d4d7cd',
                          background: answers[q.id] === opt ? '#466142' : '#fff',
                          color: answers[q.id] === opt ? '#fff' : '#333',
                          fontSize: 12,
                          cursor: 'pointer',
                        }}
                      >
                        {opt}
                      </button>
                    ))}
                  </div>
                  {open && (
                    <div style={{ marginTop: 8, padding: 8, borderRadius: 8, background: '#fff', border: '1px solid #dce5d5', fontSize: 12, color: '#555' }}>
                      <div><b>Farmer explanation:</b> {q.farmer_explanation}</div>
                      {q.operator_explanation?.why_generated && (
                        <div style={{ marginTop: 4 }}><b>Operator reasoning:</b> {q.operator_explanation.why_generated}</div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}

            <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
              <input
                className="op-input"
                style={{ flex: 1 }}
                placeholder="Operator inspection note..."
                value={note}
                onChange={(e) => setNote(e.target.value)}
              />
              <button className="op-btn op-btn-primary" onClick={handleSubmitOperatorAnswers}>
                Save Operator Answers
              </button>
              <button className="op-btn op-btn-secondary" onClick={handleReassess}>
                Reassess Evidence
              </button>
            </div>
          </div>

          {/* Side-by-side Comparison + Timeline */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 14 }}>
            <div style={cardStyle}>
              <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 8 }}>Farmer vs Operator Responses</div>
              {active.response_comparison.map((c) => (
                <div
                  key={c.question_id}
                  style={{
                    padding: 8,
                    borderRadius: 8,
                    marginBottom: 8,
                    background: c.has_conflict ? '#fffbeb' : '#f8f8f4',
                    border: `1px solid ${c.has_conflict ? '#fcd34d' : '#ecece4'}`,
                    fontSize: 12,
                  }}
                >
                  <div style={{ fontWeight: 600, marginBottom: 4 }}>{c.question_text}</div>
                  <div>Farmer: <b>{c.farmer_response?.selected_answer ?? 'Pending'}</b> · Operator: <b>{c.operator_response?.selected_answer ?? 'Pending'}</b></div>
                  {c.has_conflict && (
                    <div style={{ color: '#b45309', fontWeight: 700, marginTop: 3, display: 'flex', alignItems: 'center', gap: 4 }}>
                      <AlertTriangle size={12} /> Conflict — clarification needed
                    </div>
                  )}
                </div>
              ))}
              {active.inquiry.reassessment_summary && (
                <div style={{ marginTop: 8, padding: 8, borderRadius: 8, background: '#eef4ea', fontSize: 12 }}>
                  <b>Reassessment:</b> {active.inquiry.reassessment_summary.updated_explanation}
                </div>
              )}
            </div>

            <div style={cardStyle}>
              <div style={{ fontSize: 13, fontWeight: 700, marginBottom: 8, display: 'flex', alignItems: 'center', gap: 6 }}>
                <History size={14} /> Immutable Audit Timeline
              </div>
              {active.timeline.map((t) => (
                <div key={t.id} style={{ padding: '6px 0', borderBottom: '1px solid #efefe8', fontSize: 12 }}>
                  <b>{t.action_type.replace(/_/g, ' ')}</b> ({t.event_source})
                  <div style={{ color: '#777c72', fontSize: 11 }}>{t.reason}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
