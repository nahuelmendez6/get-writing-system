import React, { useState } from 'react';
import {
  Check,
  CheckCircle2,
  Copy,
  Edit3,
  Eye,
  Mail,
  Save,
  Send,
} from 'lucide-react';
import type {
  FamilySummaryBlocks,
  WeeklyFamilySummarySendResponse,
  WeeklyFamilySummaryTeacher,
} from '../../types/monitoring';

interface FamilySummariesTabProps {
  summaries: WeeklyFamilySummaryTeacher[];
  onSaveEdit: (
    summaryId: string,
    edited: FamilySummaryBlocks,
    status: 'draft' | 'approved',
  ) => Promise<void>;
  onSendSummary: (
    summaryId: string,
    recipientEmail?: string,
  ) => Promise<WeeklyFamilySummarySendResponse>;
}

const STATUS_BADGE: Record<
  WeeklyFamilySummaryTeacher['status'],
  { label: string; classes: string }
> = {
  draft: { label: 'Draft', classes: 'bg-slate-100 text-slate-700' },
  approved: { label: 'Approved', classes: 'bg-sky-100 text-sky-800' },
  sent: { label: 'Sent', classes: 'bg-emerald-100 text-emerald-800' },
};

function buildWhatsappFallback(summary: WeeklyFamilySummaryTeacher): string {
  const s = summary.effective_summary;
  return (
    `Weekly English summary for ${summary.student_first_name}:\n\n` +
    `• What we worked on: ${s.what_we_worked_on}\n` +
    `• Consistency: ${s.effort_and_consistency}\n` +
    `• Strengths & next steps: ${s.strengths_and_next_steps}\n` +
    `• 2-min home tip: ${s.home_tip_2min}`
  );
}

export const FamilySummariesTab: React.FC<FamilySummariesTabProps> = ({
  summaries,
  onSaveEdit,
  onSendSummary,
}) => {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftBlocks, setDraftBlocks] = useState<FamilySummaryBlocks | null>(
    null,
  );
  const [emailById, setEmailById] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [deliveryFeedbackById, setDeliveryFeedbackById] = useState<
    Record<string, { url: string; detail: string; whatsappText: string }>
  >({});

  const startEditing = (item: WeeklyFamilySummaryTeacher) => {
    setEditingId(item.id);
    setDraftBlocks({ ...item.effective_summary });
  };

  const handleSave = async (summaryId: string, status: 'draft' | 'approved') => {
    if (!draftBlocks) {
      return;
    }
    setBusyId(summaryId);
    try {
      await onSaveEdit(summaryId, draftBlocks, status);
      setEditingId(null);
      setDraftBlocks(null);
    } finally {
      setBusyId(null);
    }
  };

  const handleSend = async (item: WeeklyFamilySummaryTeacher) => {
    setBusyId(item.id);
    try {
      const targetEmail = (
        emailById[item.id] ??
        item.parent_emails?.[0] ??
        ''
      ).trim();
      const res = await onSendSummary(item.id, targetEmail);
      setDeliveryFeedbackById((prev) => ({
        ...prev,
        [item.id]: {
          url: res.share_url,
          detail: res.delivery_detail,
          whatsappText: res.whatsapp_text,
        },
      }));
    } finally {
      setBusyId(null);
    }
  };

  const handleCopyWhatsapp = async (item: WeeklyFamilySummaryTeacher) => {
    const text =
      deliveryFeedbackById[item.id]?.whatsappText ?? buildWhatsappFallback(item);
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      await navigator.clipboard.writeText(text);
    }
    setCopiedId(item.id);
    setTimeout(() => setCopiedId((curr) => (curr === item.id ? null : curr)), 2000);
  };

  if (summaries.length === 0) {
    return (
      <div className="bg-white border border-slate-200 rounded-2xl p-8 text-center text-sm text-slate-500">
        No family summaries have been generated for this week yet. They are
        generated automatically on Sundays at 11:00.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {summaries.map((item) => {
        const isEditing = editingId === item.id && draftBlocks !== null;
        const badge = STATUS_BADGE[item.status];
        const isBusy = busyId === item.id;
        const delivery = deliveryFeedbackById[item.id];

        return (
          <article
            key={item.id}
            className="bg-white border border-slate-200 rounded-2xl p-5 shadow-2xs space-y-4"
          >
            {/* Card header */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
              <div>
                <h3 className="text-base font-bold text-slate-900">
                  {item.student_full_name}
                </h3>
                <p className="text-xs text-slate-500">
                  Week of {item.week_start_date}
                  {item.teacher_edited_json ? ' · Edited by teacher' : ' · AI draft'}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`px-2.5 py-1 rounded-full text-xs font-bold ${badge.classes}`}
                >
                  {badge.label}
                </span>
                {item.opened_at ? (
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-bold">
                    <Eye className="w-3.5 h-3.5" />
                    Opened by family ({item.open_count})
                  </span>
                ) : (
                  <span className="px-2.5 py-1 rounded-full bg-slate-50 border border-slate-200 text-slate-500 text-xs font-medium">
                    Not opened yet
                  </span>
                )}
              </div>
            </div>

            {/* 4 Summary blocks (view or edit mode) */}
            {isEditing ? (
              <div className="space-y-3">
                {(
                  [
                    ['what_we_worked_on', 'What we worked on'],
                    ['effort_and_consistency', 'Effort & consistency'],
                    ['strengths_and_next_steps', 'Strengths & next steps'],
                    ['home_tip_2min', '2-minute home tip'],
                  ] as const
                ).map(([field, label]) => (
                  <div key={field} className="space-y-1">
                    <label className="block text-xs font-bold text-slate-600">
                      {label}
                    </label>
                    <textarea
                      rows={2}
                      value={draftBlocks[field]}
                      onChange={(e) =>
                        setDraftBlocks((prev) =>
                          prev ? { ...prev, [field]: e.target.value } : prev,
                        )
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:outline-none focus:border-[#0d3471]"
                    />
                  </div>
                ))}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleSave(item.id, 'approved')}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#0d3471] text-white text-xs font-bold hover:bg-[#092654] disabled:opacity-50"
                  >
                    <Save className="w-3.5 h-3.5" />
                    Save & approve
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setEditingId(null);
                      setDraftBlocks(null);
                    }}
                    className="px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                    What we worked on
                  </p>
                  <p className="text-slate-800">{item.effective_summary.what_we_worked_on}</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                    Effort & consistency
                  </p>
                  <p className="text-slate-800">
                    {item.effective_summary.effort_and_consistency}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                  <p className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                    Strengths & next steps
                  </p>
                  <p className="text-slate-800">
                    {item.effective_summary.strengths_and_next_steps}
                  </p>
                </div>
                <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200/80">
                  <p className="text-[11px] font-bold uppercase text-amber-800 mb-1">
                    2-minute home tip
                  </p>
                  <p className="text-slate-900 font-medium">
                    {item.effective_summary.home_tip_2min}
                  </p>
                </div>
              </div>
            )}

            {/* Actions footer */}
            {!isEditing && (
              <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => startEditing(item)}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-bold text-slate-700 hover:bg-slate-50"
                >
                  <Edit3 className="w-3.5 h-3.5" />
                  Edit before approving
                </button>

                <div className="flex items-center gap-1.5">
                  <div className="relative">
                    <Mail className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="email"
                      value={emailById[item.id] ?? item.parent_emails?.[0] ?? ''}
                      onChange={(e) =>
                        setEmailById((prev) => ({
                          ...prev,
                          [item.id]: e.target.value,
                        }))
                      }
                      placeholder="Family email (optional)"
                      className="pl-8 pr-3 py-2 rounded-xl border border-slate-200 text-xs text-slate-800 w-48 focus:outline-none focus:border-[#0d3471]"
                    />
                  </div>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => void handleSend(item)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#0d3471] text-white text-xs font-bold hover:bg-[#092654] disabled:opacity-50"
                  >
                    <Send className="w-3.5 h-3.5" />
                    Send by email
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => void handleCopyWhatsapp(item)}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 text-white text-xs font-bold hover:bg-emerald-700"
                >
                  {copiedId === item.id ? (
                    <>
                      <Check className="w-3.5 h-3.5" />
                      Copied for WhatsApp
                    </>
                  ) : (
                    <>
                      <Copy className="w-3.5 h-3.5" />
                      Copy WhatsApp message
                    </>
                  )}
                </button>
              </div>
            )}

            {delivery && (
              <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-xs text-emerald-900 flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 font-semibold">
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                  {delivery.detail}
                </span>
                <a
                  href={delivery.url}
                  target="_blank"
                  rel="noreferrer"
                  className="underline font-bold text-[#0d3471]"
                >
                  Open family link
                </a>
              </div>
            )}
          </article>
        );
      })}
    </div>
  );
};
