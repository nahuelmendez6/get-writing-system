import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Code2,
  Download,
  Layers,
  Lock,
  Plus,
  Rocket,
  Save,
  Trash2,
  X,
} from 'lucide-react';
import { curriculumAdminApi } from '../api/curriculumAdminApi';
import {
  getSeasonMeta,
  normalizeSeasonTag,
  SEASONAL_CATALOG,
} from '../../homework/utils/seasonalUtils';
import type {
  CurriculumIngestionJobDetail,
  CurriculumItemSeed,
  CurriculumItemType,
  CurriculumSeed,
  CurriculumUnitSeed,
  CurriculumUnitType,
} from '../types/curriculumIngest';

const UNIT_TYPE_OPTIONS: { value: CurriculumUnitType; label: string }[] = [
  { value: 'book', label: 'Book / Booklet' },
  { value: 'bridging', label: 'Bridging' },
  { value: 'phonics', label: 'Phonics' },
  { value: 'festivity', label: 'Festivity' },
  { value: 'summer_review', label: 'Summer Review' },
];

const SEASON_TAG_OPTIONS: { value: string; label: string }[] = [
  { value: '', label: 'None (regular content)' },
  ...SEASONAL_CATALOG.map((entry) => ({
    value: entry.tag,
    label: `${entry.emoji} ${entry.label} (${entry.defaultTerm === 4 ? 'Summer' : `T${entry.defaultTerm}`})`,
  })),
];

const ITEM_TYPE_OPTIONS: { value: CurriculumItemType; label: string }[] = [
  { value: 'vocabulary', label: 'Vocabulary' },
  { value: 'grammar', label: 'Grammar' },
  { value: 'bridging', label: 'Bridging' },
  { value: 'phonics', label: 'Phonics' },
  { value: 'reading_writing', label: 'Reading & Writing' },
  { value: 'listening', label: 'Listening' },
];

type BandKey = 'support' | 'core' | 'plus';

function toStringList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((v) => (typeof v === 'string' ? v : JSON.stringify(v)));
}

function getBandRuleText(rules: Record<string, unknown>, band: BandKey): string {
  const val = rules[band];
  if (typeof val === 'string') return val;
  if (val === undefined || val === null) return '';
  return JSON.stringify(val, null, 2);
}

interface ChipListEditorProps {
  label: string;
  items: string[];
  placeholder: string;
  disabled?: boolean;
  onChange: (next: string[]) => void;
}

const ChipListEditor: React.FC<ChipListEditorProps> = ({
  label,
  items,
  placeholder,
  disabled,
  onChange,
}) => {
  const [draft, setDraft] = useState('');

  const handleAdd = () => {
    const trimmed = draft.trim();
    if (!trimmed) return;
    if (!items.includes(trimmed)) {
      onChange([...items, trimmed]);
    }
    setDraft('');
  };

  return (
    <div className="space-y-1.5">
      <label className="block text-[11px] font-bold text-slate-600">{label}</label>
      <div className="flex flex-wrap gap-1.5">
        {items.map((entry, idx) => (
          <span
            key={`${entry}-${idx}`}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-slate-100 text-slate-800 text-[11px] border border-slate-200"
          >
            <span className="max-w-[260px] truncate">{entry}</span>
            {!disabled && (
              <button
                type="button"
                onClick={() => onChange(items.filter((_, i) => i !== idx))}
                className="text-slate-400 hover:text-rose-600 cursor-pointer"
                aria-label={`Remove ${entry}`}
              >
                <X className="w-3 h-3" />
              </button>
            )}
          </span>
        ))}
      </div>
      {!disabled && (
        <div className="flex gap-1.5">
          <input
            type="text"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                handleAdd();
              }
            }}
            placeholder={placeholder}
            className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#0d3471] focus:outline-none"
          />
          <button
            type="button"
            onClick={handleAdd}
            className="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700 cursor-pointer"
          >
            Add
          </button>
        </div>
      )}
    </div>
  );
};

interface CurriculumDraftEditorProps {
  job: CurriculumIngestionJobDetail;
  courseContext?: { id: string; code: string; name: string } | null;
  onJobUpdated: (job: CurriculumIngestionJobDetail) => void;
  onPublished: () => void;
}

export const CurriculumDraftEditor: React.FC<CurriculumDraftEditorProps> = ({
  job,
  courseContext,
  onJobUpdated,
  onPublished,
}) => {
  const isReadOnly = job.status === 'published';
  const [draft, setDraft] = useState<CurriculumSeed | null>(job.draft_json);
  const [dirty, setDirty] = useState(false);
  const [activeTab, setActiveTab] = useState<'visual' | 'json'>('visual');
  const [rawJsonText, setRawJsonText] = useState('');
  const [jsonSyntaxError, setJsonSyntaxError] = useState<string | null>(null);
  const [expandedUnits, setExpandedUnits] = useState<Record<string, boolean>>({});
  const [selectedBandByItem, setSelectedBandByItem] = useState<
    Record<string, BandKey>
  >({});
  const [isSaving, setIsSaving] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [showPublishModal, setShowPublishModal] = useState(false);
  const [isPublishing, setIsPublishing] = useState(false);

  const existingUnitSet = useMemo(
    () => new Set(job.existing_unit_codes || []),
    [job.existing_unit_codes],
  );
  const existingItemSet = useMemo(
    () => new Set(job.existing_item_codes || []),
    [job.existing_item_codes],
  );

  useEffect(() => {
    setDraft(job.draft_json);
    setDirty(false);
    if (job.draft_json) {
      setRawJsonText(JSON.stringify(job.draft_json, null, 2));
      setExpandedUnits((prev) => {
        if (Object.keys(prev).length > 0) return prev;
        const firstCode = job.draft_json?.units[0]?.code;
        return firstCode ? { [firstCode]: true } : {};
      });
    }
  }, [job.id, job.draft_json]);

  if (!draft) {
    return null;
  }

  const allItemCodes = draft.units.flatMap((u) => u.items.map((i) => i.code));
  const allUnitCodes = draft.units.map((u) => u.code);

  const mutateDraft = (updater: (current: CurriculumSeed) => CurriculumSeed) => {
    setDraft((prev) => {
      if (!prev) return prev;
      const updated = updater(prev);
      setRawJsonText(JSON.stringify(updated, null, 2));
      setJsonSyntaxError(null);
      setDirty(true);
      setSaveMessage(null);
      return updated;
    });
  };

  const handleSave = async (): Promise<CurriculumIngestionJobDetail | null> => {
    if (!draft) return null;
    setActionError(null);
    setSaveMessage(null);
    setIsSaving(true);
    try {
      const updated = await curriculumAdminApi.updateIngestionDraft(
        job.id,
        draft,
      );
      onJobUpdated(updated);
      setDirty(false);
      setSaveMessage('Draft saved and validated successfully.');
      return updated;
    } catch (err) {
      setActionError(
        err instanceof Error ? err.message : 'Could not save the draft.',
      );
      return null;
    } finally {
      setIsSaving(false);
    }
  };

  const handleDownloadJson = () => {
    const content = JSON.stringify(draft, null, 2);
    const blob = new Blob([content + '\n'], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${draft.profile.code.toLowerCase()}_curriculum.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleOpenPublishModal = async () => {
    if (dirty) {
      const saved = await handleSave();
      if (!saved) return;
    }
    setShowPublishModal(true);
  };

  const handleConfirmPublish = async () => {
    setIsPublishing(true);
    setActionError(null);
    try {
      await curriculumAdminApi.publishIngestionJob(job.id, courseContext?.id);
      const refreshed = await curriculumAdminApi.getIngestionJob(job.id);
      onJobUpdated(refreshed);
      setShowPublishModal(false);
      onPublished();
    } catch (err) {
      setActionError(
        err instanceof Error
          ? err.message
          : 'Could not publish the curriculum to the platform.',
      );
      setShowPublishModal(false);
    } finally {
      setIsPublishing(false);
    }
  };

  const addUnit = () => {
    const prefix = draft.profile.code.replace(/[^A-Z0-9]/g, '').slice(0, 10) || 'CURR';
    const nextIdx = draft.units.length + 1;
    const unitCode = `${prefix}-U${nextIdx}`;
    const itemCode = `${unitCode}-I1`;
    const newUnit: CurriculumUnitSeed = {
      code: unitCode,
      title: `Unit ${nextIdx}: New Unit`,
      unit_type: 'book',
      term: Math.min(3, Math.max(1, Math.ceil(nextIdx / 3))),
      sort_order: nextIdx,
      paired_unit_code: null,
      items: [
        {
          code: itemCode,
          title: 'New Curriculum Item',
          item_type: 'vocabulary',
          target_content: { vocabulary: [], structures: [] },
          common_traps: [],
          scaffolding_rules: {
            support: 'Guided word bank with 3 short options.',
            core: 'Standard multiple choice or fill-blank.',
            plus: 'Controlled production or sentence unscrambling.',
          },
          few_shot_examples: [],
          recycles_item_codes: [],
          sort_order: 1,
        },
      ],
    };
    mutateDraft((cur) => ({ ...cur, units: [...cur.units, newUnit] }));
    setExpandedUnits((prev) => ({ ...prev, [unitCode]: true }));
  };

  const moveUnit = (index: number, delta: -1 | 1) => {
    const target = index + delta;
    if (target < 0 || target >= draft.units.length) return;
    mutateDraft((cur) => {
      const copy = [...cur.units];
      const [moved] = copy.splice(index, 1);
      copy.splice(target, 0, moved);
      return {
        ...cur,
        units: copy.map((u, idx) => ({ ...u, sort_order: idx + 1 })),
      };
    });
  };

  const updateUnit = (unitIdx: number, patch: Partial<CurriculumUnitSeed>) => {
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, idx) =>
        idx === unitIdx ? { ...u, ...patch } : u,
      ),
    }));
  };

  const deleteUnit = (unitIdx: number) => {
    if (draft.units.length <= 1) return;
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units
        .filter((_, idx) => idx !== unitIdx)
        .map((u, idx) => ({ ...u, sort_order: idx + 1 })),
    }));
  };

  const addItem = (unitIdx: number) => {
    const unit = draft.units[unitIdx];
    const nextIdx = unit.items.length + 1;
    const newItem: CurriculumItemSeed = {
      code: `${unit.code}-I${nextIdx}`,
      title: `New Item ${nextIdx}`,
      item_type: 'vocabulary',
      target_content: { vocabulary: [], structures: [] },
      common_traps: [],
      scaffolding_rules: {
        support: 'Guided word bank with visual cue.',
        core: 'Standard multiple choice or fill-blank.',
        plus: 'Short recall or sentence ordering.',
      },
      few_shot_examples: [],
      recycles_item_codes: [],
      sort_order: nextIdx,
    };
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, idx) =>
        idx === unitIdx ? { ...u, items: [...u.items, newItem] } : u,
      ),
    }));
  };

  const updateItem = (
    unitIdx: number,
    itemIdx: number,
    patch: Partial<CurriculumItemSeed>,
  ) => {
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, uIdx) =>
        uIdx === unitIdx
          ? {
              ...u,
              items: u.items.map((it, iIdx) =>
                iIdx === itemIdx ? { ...it, ...patch } : it,
              ),
            }
          : u,
      ),
    }));
  };

  const moveItem = (unitIdx: number, itemIdx: number, delta: -1 | 1) => {
    const unit = draft.units[unitIdx];
    const target = itemIdx + delta;
    if (target < 0 || target >= unit.items.length) return;
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, uIdx) => {
        if (uIdx !== unitIdx) return u;
        const copy = [...u.items];
        const [moved] = copy.splice(itemIdx, 1);
        copy.splice(target, 0, moved);
        return {
          ...u,
          items: copy.map((it, idx) => ({ ...it, sort_order: idx + 1 })),
        };
      }),
    }));
  };

  const deleteItem = (unitIdx: number, itemIdx: number) => {
    if (draft.units[unitIdx].items.length <= 1) return;
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, uIdx) =>
        uIdx === unitIdx
          ? {
              ...u,
              items: u.items
                .filter((_, idx) => idx !== itemIdx)
                .map((it, idx) => ({ ...it, sort_order: idx + 1 })),
            }
          : u,
      ),
    }));
  };

  const hasValidationErrors =
    job.validation_errors.length > 0 || Boolean(jsonSyntaxError);

  return (
    <div className="space-y-4">
      {/* Warnings & Validation Banner */}
      {job.warnings_json.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-amber-900 font-bold text-xs">
            <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0" />
            Pedagogical review & extraction warnings ({job.warnings_json.length})
          </div>
          <ul className="list-disc pl-5 text-xs text-amber-900/90 space-y-1">
            {job.warnings_json.map((warning, idx) => (
              <li key={idx}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {job.validation_errors.length > 0 && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 space-y-1.5">
          <div className="flex items-center gap-2 text-rose-900 font-bold text-xs">
            <AlertTriangle className="w-4 h-4 text-rose-600 flex-shrink-0" />
            Schema errors blocking publication ({job.validation_errors.length})
          </div>
          <ul className="list-disc pl-5 text-xs text-rose-800 space-y-0.5">
            {job.validation_errors.map((err, idx) => (
              <li key={idx}>{err}</li>
            ))}
          </ul>
        </div>
      )}

      {actionError && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 font-medium">
          {actionError}
        </div>
      )}

      {saveMessage && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 font-medium flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          {saveMessage}
        </div>
      )}

      {/* Mode Switcher & Stats */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-white rounded-2xl border border-slate-200 p-3 shadow-xs">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setActiveTab('visual')}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors cursor-pointer ${
              activeTab === 'visual'
                ? 'bg-[#0d3471] text-white'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            Visual editor ({draft.units.length} units · {allItemCodes.length} items)
          </button>
          <button
            type="button"
            onClick={() => {
              setRawJsonText(JSON.stringify(draft, null, 2));
              setJsonSyntaxError(null);
              setActiveTab('json');
            }}
            className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors cursor-pointer ${
              activeTab === 'json'
                ? 'bg-[#0d3471] text-white'
                : 'text-slate-600 hover:bg-slate-100'
            }`}
          >
            <Code2 className="w-3.5 h-3.5" />
            Advanced JSON
          </button>
        </div>

        <div className="flex items-center gap-2 text-[11px] text-slate-600">
          {job.diff_preview && (
            <span className="px-2.5 py-1 rounded-full bg-slate-100 border border-slate-200 font-semibold">
              DB Diff: Units +{job.diff_preview.units_to_create} ~
              {job.diff_preview.units_to_update} | Items +
              {job.diff_preview.items_to_create} ~{job.diff_preview.items_to_update}
            </span>
          )}
          {dirty && (
            <span className="px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 font-bold">
              Unsaved changes
            </span>
          )}
        </div>
      </div>

      {/* Tab 1: Visual Editor */}
      {activeTab === 'visual' ? (
        <div className="space-y-4">
          {draft.units.map((unit, uIdx) => {
            const isExpanded = Boolean(expandedUnits[unit.code]);
            const isUnitLocked = existingUnitSet.has(unit.code);
            return (
              <div
                key={`${unit.code}-${uIdx}`}
                className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden"
              >
                {/* Unit Header */}
                <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedUnits((prev) => ({
                        ...prev,
                        [unit.code]: !prev[unit.code],
                      }))
                    }
                    className="flex items-center gap-2 text-left cursor-pointer min-w-0 flex-1"
                  >
                    {isExpanded ? (
                      <ChevronDown className="w-4 h-4 text-slate-500 flex-shrink-0" />
                    ) : (
                      <ChevronRight className="w-4 h-4 text-slate-500 flex-shrink-0" />
                    )}
                    <span className="font-mono text-xs font-bold text-[#0d3471] bg-[#0d3471]/10 px-2 py-0.5 rounded-md">
                      {unit.code}
                    </span>
                    {isUnitLocked && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-200 text-slate-700">
                        <Lock className="w-2.5 h-2.5" />
                        In DB
                      </span>
                    )}
                    <span className="text-xs font-bold text-slate-900 truncate">
                      {unit.title}
                    </span>
                    <span className="text-[11px] text-slate-500 flex-shrink-0">
                      (T{unit.term} · {unit.unit_type} · {unit.items.length} items)
                    </span>
                  </button>

                  {!isReadOnly && (
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        disabled={uIdx === 0}
                        onClick={() => moveUnit(uIdx, -1)}
                        className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-200 disabled:opacity-30 cursor-pointer"
                        title="Move unit up"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={uIdx === draft.units.length - 1}
                        onClick={() => moveUnit(uIdx, 1)}
                        className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-200 disabled:opacity-30 cursor-pointer"
                        title="Move unit down"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={isUnitLocked || draft.units.length <= 1}
                        onClick={() => deleteUnit(uIdx)}
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 disabled:opacity-30 cursor-pointer"
                        title={
                          isUnitLocked
                            ? 'Existing units in DB are protected'
                            : 'Delete unit'
                        }
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  )}
                </div>

                {/* Unit Body */}
                {isExpanded && (
                  <div className="p-4 space-y-4">
                    <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                      <div>
                        <label className="block text-[11px] font-bold text-slate-600 mb-1">
                          Unit code
                        </label>
                        <input
                          type="text"
                          disabled={isReadOnly || isUnitLocked}
                          value={unit.code}
                          onChange={(e) =>
                            updateUnit(uIdx, {
                              code: e.target.value.toUpperCase(),
                            })
                          }
                          className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono font-bold disabled:bg-slate-100 disabled:text-slate-500"
                        />
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-[11px] font-bold text-slate-600 mb-1">
                          Unit title
                        </label>
                        <input
                          type="text"
                          disabled={isReadOnly}
                          value={unit.title}
                          onChange={(e) =>
                            updateUnit(uIdx, { title: e.target.value })
                          }
                          className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                        />
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Type
                          </label>
                          <select
                            disabled={isReadOnly}
                            value={unit.unit_type}
                            onChange={(e) => {
                              const nextType = e.target.value as CurriculumUnitType;
                              if (nextType === 'summer_review') {
                                updateUnit(uIdx, {
                                  unit_type: nextType,
                                  term: 4,
                                  season_tag: 'summer',
                                });
                              } else if (nextType === 'festivity') {
                                const nextTag =
                                  unit.season_tag && unit.season_tag !== 'summer'
                                    ? unit.season_tag
                                    : 'christmas';
                                const meta = getSeasonMeta(nextTag);
                                updateUnit(uIdx, {
                                  unit_type: nextType,
                                  term:
                                    unit.term === 4 ? meta.defaultTerm : unit.term,
                                  season_tag: nextTag,
                                });
                              } else {
                                updateUnit(uIdx, {
                                  unit_type: nextType,
                                  term: unit.term === 4 ? 3 : unit.term,
                                  season_tag: null,
                                });
                              }
                            }}
                            className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs bg-white"
                          >
                            {UNIT_TYPE_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Term
                          </label>
                          <select
                            disabled={isReadOnly}
                            value={unit.term}
                            onChange={(e) =>
                              updateUnit(uIdx, { term: Number(e.target.value) })
                            }
                            className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs bg-white"
                          >
                            <option value={1}>T1</option>
                            <option value={2}>T2</option>
                            <option value={3}>T3</option>
                            <option value={4}>T4 (Summer)</option>
                          </select>
                        </div>
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-[11px] font-bold text-slate-600 mb-1">
                          Festivity / Holiday (nested tab)
                        </label>
                        <div className="flex gap-1.5">
                          <select
                            disabled={isReadOnly}
                            value={
                              unit.season_tag &&
                              !SEASON_TAG_OPTIONS.some(
                                (opt) => opt.value === unit.season_tag,
                              )
                                ? '__custom__'
                                : (unit.season_tag ?? '')
                            }
                            onChange={(e) => {
                              const val = e.target.value;
                              if (val === '__custom__') {
                                const custom =
                                  normalizeSeasonTag(unit.title) ?? 'festivity';
                                updateUnit(uIdx, {
                                  unit_type: 'festivity',
                                  term: unit.term === 4 ? 1 : unit.term,
                                  season_tag: custom,
                                });
                                return;
                              }
                              if (!val) {
                                updateUnit(uIdx, {
                                  season_tag: null,
                                  unit_type:
                                    unit.unit_type === 'festivity' ||
                                    unit.unit_type === 'summer_review'
                                      ? 'book'
                                      : unit.unit_type,
                                  term: unit.term === 4 ? 3 : unit.term,
                                });
                                return;
                              }
                              const meta = getSeasonMeta(val);
                              updateUnit(uIdx, {
                                season_tag: meta.tag,
                                unit_type:
                                  meta.tag === 'summer'
                                    ? 'summer_review'
                                    : 'festivity',
                                term: meta.defaultTerm,
                              });
                            }}
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                          >
                            {SEASON_TAG_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                            <option value="__custom__">
                              🎉 Other festivity (custom)...
                            </option>
                          </select>
                          {unit.season_tag &&
                            !SEASON_TAG_OPTIONS.some(
                              (opt) => opt.value === unit.season_tag,
                            ) && (
                              <input
                                type="text"
                                disabled={isReadOnly}
                                value={unit.season_tag}
                                placeholder="e.g. diwali"
                                onChange={(e) =>
                                  updateUnit(uIdx, {
                                    unit_type: 'festivity',
                                    season_tag:
                                      normalizeSeasonTag(e.target.value) ??
                                      e.target.value.toLowerCase(),
                                  })
                                }
                                className="w-36 rounded-lg border border-slate-300 px-2 py-1.5 text-xs font-mono"
                              />
                            )}
                        </div>
                      </div>
                      <div className="sm:col-span-2">
                        <label className="block text-[11px] font-bold text-slate-600 mb-1">
                          Paired unit (paired_unit_code)
                        </label>
                        <select
                          disabled={isReadOnly}
                          value={unit.paired_unit_code || ''}
                          onChange={(e) =>
                            updateUnit(uIdx, {
                              paired_unit_code: e.target.value || null,
                            })
                          }
                          className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                        >
                          <option value="">None</option>
                          {allUnitCodes
                            .filter((c) => c !== unit.code)
                            .map((c) => (
                              <option key={c} value={c}>
                                {c}
                              </option>
                            ))}
                        </select>
                      </div>
                    </div>

                    {/* Items list */}
                    <div className="space-y-3 pt-2 border-t border-slate-100">
                      <div className="flex items-center justify-between">
                        <h4 className="text-xs font-bold text-slate-700">
                          Curriculum items ({unit.items.length})
                        </h4>
                        {!isReadOnly && (
                          <button
                            type="button"
                            onClick={() => addItem(uIdx)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold text-[#0d3471] bg-[#0d3471]/10 hover:bg-[#0d3471]/15 cursor-pointer"
                          >
                            <Plus className="w-3.5 h-3.5" />
                            Add item
                          </button>
                        )}
                      </div>

                      {unit.items.map((item, iIdx) => {
                        const isItemLocked = existingItemSet.has(item.code);
                        const itemBand: BandKey =
                          selectedBandByItem[item.code] ?? 'support';
                        const vocab = toStringList(item.target_content?.vocabulary);
                        const structures = toStringList(
                          item.target_content?.structures,
                        );
                        const traps = toStringList(item.common_traps);

                        return (
                          <div
                            key={`${item.code}-${iIdx}`}
                            className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-3"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <div className="flex items-center gap-2 flex-wrap">
                                <input
                                  type="text"
                                  disabled={isReadOnly || isItemLocked}
                                  value={item.code}
                                  onChange={(e) =>
                                    updateItem(uIdx, iIdx, {
                                      code: e.target.value.toUpperCase(),
                                    })
                                  }
                                  className="w-40 rounded-lg border border-slate-300 px-2 py-1 text-xs font-mono font-bold bg-white disabled:bg-slate-200/80 disabled:text-slate-600"
                                />
                                {isItemLocked && (
                                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-200 text-slate-700">
                                    <Lock className="w-2.5 h-2.5" />
                                    In DB
                                  </span>
                                )}
                                <select
                                  disabled={isReadOnly}
                                  value={item.item_type}
                                  onChange={(e) =>
                                    updateItem(uIdx, iIdx, {
                                      item_type: e.target
                                        .value as CurriculumItemType,
                                    })
                                  }
                                  className="rounded-lg border border-slate-300 px-2 py-1 text-xs bg-white"
                                >
                                  {ITEM_TYPE_OPTIONS.map((opt) => (
                                    <option key={opt.value} value={opt.value}>
                                      {opt.label}
                                    </option>
                                  ))}
                                </select>
                              </div>

                              {!isReadOnly && (
                                <div className="flex items-center gap-1">
                                  <button
                                    type="button"
                                    disabled={iIdx === 0}
                                    onClick={() => moveItem(uIdx, iIdx, -1)}
                                    className="p-1 rounded text-slate-500 hover:bg-slate-200 disabled:opacity-30 cursor-pointer"
                                  >
                                    <ArrowUp className="w-3.5 h-3.5" />
                                  </button>
                                  <button
                                    type="button"
                                    disabled={iIdx === unit.items.length - 1}
                                    onClick={() => moveItem(uIdx, iIdx, 1)}
                                    className="p-1 rounded text-slate-500 hover:bg-slate-200 disabled:opacity-30 cursor-pointer"
                                  >
                                    <ArrowDown className="w-3.5 h-3.5" />
                                  </button>
                                  <button
                                    type="button"
                                    disabled={
                                      isItemLocked || unit.items.length <= 1
                                    }
                                    onClick={() => deleteItem(uIdx, iIdx)}
                                    className="p-1 rounded text-slate-400 hover:text-rose-600 disabled:opacity-30 cursor-pointer"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </div>
                              )}
                            </div>

                            <input
                              type="text"
                              disabled={isReadOnly}
                              value={item.title}
                              onChange={(e) =>
                                updateItem(uIdx, iIdx, { title: e.target.value })
                              }
                              placeholder="Title shown in the teacher Weekly Checklist"
                              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-900 bg-white"
                            />

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                              <ChipListEditor
                                label="Target vocabulary"
                                items={vocab}
                                placeholder="Add word and press Enter..."
                                disabled={isReadOnly}
                                onChange={(next) =>
                                  updateItem(uIdx, iIdx, {
                                    target_content: {
                                      ...item.target_content,
                                      vocabulary: next,
                                    },
                                  })
                                }
                              />
                              <ChipListEditor
                                label="Structures / grammar"
                                items={structures}
                                placeholder="Add structure..."
                                disabled={isReadOnly}
                                onChange={(next) =>
                                  updateItem(uIdx, iIdx, {
                                    target_content: {
                                      ...item.target_content,
                                      structures: next,
                                    },
                                  })
                                }
                              />
                            </div>

                            <ChipListEditor
                              label="Common traps (typical Spanish-speaker errors)"
                              items={traps}
                              placeholder="e.g. Confusing 'on Monday' vs 'in Monday'..."
                              disabled={isReadOnly}
                              onChange={(next) =>
                                updateItem(uIdx, iIdx, { common_traps: next })
                              }
                            />

                            {/* Scaffolding rules tabs */}
                            <div className="space-y-1.5">
                              <div className="flex items-center justify-between">
                                <span className="text-[11px] font-bold text-slate-600">
                                  Scaffolding by band (scaffolding_rules)
                                </span>
                                <div className="flex gap-1">
                                  {(['support', 'core', 'plus'] as BandKey[]).map(
                                    (b) => (
                                      <button
                                        key={b}
                                        type="button"
                                        onClick={() =>
                                          setSelectedBandByItem((prev) => ({
                                            ...prev,
                                            [item.code]: b,
                                          }))
                                        }
                                        className={`px-2 py-0.5 rounded-md text-[10px] font-bold uppercase cursor-pointer ${
                                          itemBand === b
                                            ? 'bg-[#0d3471] text-white'
                                            : 'bg-white border border-slate-200 text-slate-600'
                                        }`}
                                      >
                                        {b}
                                      </button>
                                    ),
                                  )}
                                </div>
                              </div>
                              <textarea
                                rows={2}
                                disabled={isReadOnly}
                                value={getBandRuleText(
                                  item.scaffolding_rules || {},
                                  itemBand,
                                )}
                                onChange={(e) =>
                                  updateItem(uIdx, iIdx, {
                                    scaffolding_rules: {
                                      ...item.scaffolding_rules,
                                      [itemBand]: e.target.value,
                                    },
                                  })
                                }
                                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white resize-none"
                              />
                            </div>

                            {/* Recycles item codes */}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px]">
                              <div>
                                <span className="font-bold text-slate-600 block mb-1">
                                  Recycles previous items (SRS)
                                </span>
                                <div className="flex flex-wrap gap-1 mb-1">
                                  {item.recycles_item_codes.map((rc) => (
                                    <span
                                      key={rc}
                                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-800 border border-indigo-200 font-mono text-[10px]"
                                    >
                                      {rc}
                                      {!isReadOnly && (
                                        <button
                                          type="button"
                                          onClick={() =>
                                            updateItem(uIdx, iIdx, {
                                              recycles_item_codes:
                                                item.recycles_item_codes.filter(
                                                  (c) => c !== rc,
                                                ),
                                            })
                                          }
                                          className="cursor-pointer"
                                        >
                                          <X className="w-2.5 h-2.5" />
                                        </button>
                                      )}
                                    </span>
                                  ))}
                                </div>
                                {!isReadOnly && (
                                  <select
                                    value=""
                                    onChange={(e) => {
                                      const val = e.target.value;
                                      if (
                                        val &&
                                        !item.recycles_item_codes.includes(val)
                                      ) {
                                        updateItem(uIdx, iIdx, {
                                          recycles_item_codes: [
                                            ...item.recycles_item_codes,
                                            val,
                                          ],
                                        });
                                      }
                                    }}
                                    className="w-full rounded-lg border border-slate-300 px-2 py-1 text-xs bg-white"
                                  >
                                    <option value="">
                                      + Add recycled code...
                                    </option>
                                    {allItemCodes
                                      .filter(
                                        (c) =>
                                          c !== item.code &&
                                          !item.recycles_item_codes.includes(c),
                                      )
                                      .map((c) => (
                                        <option key={c} value={c}>
                                          {c}
                                        </option>
                                      ))}
                                  </select>
                                )}
                              </div>
                              <div>
                                <span className="font-bold text-slate-600 block mb-1">
                                  Reference examples ({item.few_shot_examples.length})
                                </span>
                                <div className="rounded-lg bg-white border border-slate-200 p-2 max-h-24 overflow-y-auto font-mono text-[10px] text-slate-600">
                                  {item.few_shot_examples.length > 0
                                    ? JSON.stringify(item.few_shot_examples[0])
                                    : 'No examples (add one in Advanced JSON or leave empty).'}
                                </div>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          {!isReadOnly && (
            <button
              type="button"
              onClick={addUnit}
              className="w-full py-3 rounded-2xl border-2 border-dashed border-slate-300 hover:border-[#0d3471] text-xs font-bold text-slate-600 hover:text-[#0d3471] flex items-center justify-center gap-2 transition-colors cursor-pointer"
            >
              <Plus className="w-4 h-4" />
              Add new unit to draft
            </button>
          )}
        </div>
      ) : (
        /* Tab 2: Advanced JSON */
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-3">
          {jsonSyntaxError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {jsonSyntaxError}
            </div>
          )}
          <textarea
            rows={24}
            disabled={isReadOnly}
            value={rawJsonText}
            onChange={(e) => {
              const text = e.target.value;
              setRawJsonText(text);
              try {
                const parsed = JSON.parse(text) as CurriculumSeed;
                setDraft(parsed);
                setJsonSyntaxError(null);
                setDirty(true);
              } catch (err) {
                setJsonSyntaxError(
                  `Invalid JSON: ${err instanceof Error ? err.message : 'syntax error'}`,
                );
              }
            }}
            className="w-full rounded-xl border border-slate-300 p-3 font-mono text-xs text-slate-800 bg-slate-50 focus:bg-white focus:border-[#0d3471] focus:outline-none"
          />
        </div>
      )}

      {/* Sticky Bottom Action Bar */}
      <div className="sticky bottom-3 z-20 rounded-2xl bg-[#061734] text-white p-4 shadow-xl border border-white/10 flex flex-wrap items-center justify-between gap-3">
        <div className="text-xs text-sky-200">
          <span className="font-bold text-white">{draft.profile.code}</span> ·{' '}
          {draft.units.length} units · {allItemCodes.length} items
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleDownloadJson}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-white/10 hover:bg-white/20 text-white cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Download JSON
          </button>

          {!isReadOnly && (
            <>
              <button
                type="button"
                disabled={isSaving || Boolean(jsonSyntaxError)}
                onClick={() => void handleSave()}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-sky-500 hover:bg-sky-400 text-slate-950 disabled:opacity-50 cursor-pointer"
              >
                <Save className="w-3.5 h-3.5" />
                {isSaving ? 'Saving...' : 'Save draft'}
              </button>

              <button
                type="button"
                disabled={isSaving || isPublishing || hasValidationErrors}
                onClick={() => void handleOpenPublishModal()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-emerald-500 hover:bg-emerald-400 text-slate-950 disabled:opacity-50 cursor-pointer"
              >
                <Rocket className="w-3.5 h-3.5" />
                Publish curriculum to platform
              </button>
            </>
          )}
        </div>
      </div>

      {/* Publish Confirmation Modal with Live Diff */}
      {showPublishModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs"
            onClick={() => setShowPublishModal(false)}
          />
          <div className="relative z-10 w-full max-w-lg rounded-2xl bg-white shadow-2xl border border-slate-200 p-6 space-y-4">
            <h3 className="text-base font-bold text-slate-900">
              Confirm publication of {draft.profile.code}
            </h3>
            <p className="text-xs text-slate-600 leading-relaxed">
              This action runs a safe, idempotent import (
              <code className="font-mono">load_curriculum_seed</code>): it never
              deletes existing units or items, preserves all UUIDs, and only
              bumps the version of modified items.
            </p>
            {courseContext && (
              <div className="rounded-xl bg-sky-50 border border-sky-200 px-3.5 py-2.5 text-xs text-sky-900">
                In addition, profile{' '}
                <strong className="font-mono">{draft.profile.code}</strong> will
                be automatically linked to course{' '}
                <strong>
                  {courseContext.name} ({courseContext.code})
                </strong>
                .
              </div>
            )}

            {job.diff_preview && (
              <div className="grid grid-cols-3 gap-2.5 text-xs">
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                  <span className="text-[11px] text-slate-500 block">Profile</span>
                  <strong className="text-slate-900 capitalize">
                    {job.diff_preview.profile_action}
                  </strong>
                </div>
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3">
                  <span className="text-[11px] text-emerald-700 block">
                    Units
                  </span>
                  <strong className="text-emerald-950">
                    +{job.diff_preview.units_to_create} ~
                    {job.diff_preview.units_to_update} =
                    {job.diff_preview.units_unchanged}
                  </strong>
                </div>
                <div className="rounded-xl bg-sky-50 border border-sky-200 p-3">
                  <span className="text-[11px] text-sky-700 block">Items</span>
                  <strong className="text-sky-950">
                    +{job.diff_preview.items_to_create} ~
                    {job.diff_preview.items_to_update} =
                    {job.diff_preview.items_unchanged}
                  </strong>
                </div>
              </div>
            )}

            <div className="pt-3 border-t border-slate-200 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowPublishModal(false)}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={isPublishing}
                onClick={() => void handleConfirmPublish()}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-emerald-600 hover:bg-emerald-700 text-white disabled:opacity-50 cursor-pointer"
              >
                <Rocket className="w-3.5 h-3.5" />
                {isPublishing
                  ? 'Publishing...'
                  : courseContext
                    ? 'Yes, publish and link to course'
                    : 'Yes, publish to DB'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
