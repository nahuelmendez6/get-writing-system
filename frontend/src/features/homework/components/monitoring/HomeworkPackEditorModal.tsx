import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  Code2,
  Layers,
  Plus,
  Save,
  Shuffle,
  Trash2,
  Users,
  X,
} from 'lucide-react';
import type {
  HomeworkPackUpdatePayload,
  HomeworkPackUpdateResponse,
  MirrorExerciseRaw,
} from '../../types/monitoring';

export interface EditablePackSummary {
  id: string;
  pack_title: string;
  estimated_minutes: number;
  day_index: number;
  target_date: string;
  pack_type: string;
  band_snapshot: string;
  status: string;
  student_full_name?: string;
  weekly_log_id?: string | null;
  exercises_json: MirrorExerciseRaw[];
}

export interface HomeworkPackEditorModalProps {
  isOpen: boolean;
  pack: EditablePackSummary | null;
  defaultApplyToBand?: boolean;
  onClose: () => void;
  onSave: (
    packId: string,
    payload: HomeworkPackUpdatePayload,
  ) => Promise<HomeworkPackUpdateResponse>;
}

const ARCHETYPE_LABELS: Record<string, string> = {
  multiple_choice: 'Multiple choice',
  dialogue_response: 'Dialogue response',
  fill_blank_bank: 'Fill in the blank (bank/typing)',
  word_unscramble: 'Word unscramble',
  bucket_sort: 'Sort into columns (A/B)',
  short_text_cloze: 'Short text cloze [1]..[n]',
  phonics_sound_match: 'Phonics (sound)',
};

const DAY_NAMES = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];

function toStringArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((v) => String(v));
}

function toBucketItems(
  value: unknown,
): Array<{ text: string; correct_bucket: 'A' | 'B' }> {
  if (!Array.isArray(value)) return [];
  return value.map((raw) => {
    const obj = (raw ?? {}) as Record<string, unknown>;
    return {
      text: typeof obj.text === 'string' ? obj.text : '',
      correct_bucket: obj.correct_bucket === 'B' ? 'B' : 'A',
    };
  });
}

interface ClozeGapEditable {
  gap_number: number;
  options: string[] | null;
  accepted_answers: string[];
  max_words: number;
}

function toClozeGaps(value: unknown): ClozeGapEditable[] {
  if (!Array.isArray(value)) return [];
  return value.map((raw, idx) => {
    const obj = (raw ?? {}) as Record<string, unknown>;
    return {
      gap_number: typeof obj.gap_number === 'number' ? obj.gap_number : idx + 1,
      options: Array.isArray(obj.options) ? obj.options.map(String) : null,
      accepted_answers: Array.isArray(obj.accepted_answers)
        ? obj.accepted_answers.map(String)
        : [''],
      max_words: typeof obj.max_words === 'number' ? obj.max_words : 3,
    };
  });
}

function createDefaultExercise(
  archetype: string,
  index: number,
  curriculumCode: string,
  band: string,
): MirrorExerciseRaw {
  const base: MirrorExerciseRaw = {
    exercise_id: `ex_manual_${Date.now()}_${index + 1}`,
    archetype,
    curriculum_item_code: curriculumCode || 'CURR-ITEM-1',
    difficulty_band: band || 'core',
    prompt: 'Choose the correct option.',
    hint: 'Read the sentence carefully before choosing.',
    explanation: 'Review the key vocabulary or grammar rule from class.',
    instruction_es: null,
    positive_feedback: 'Great job!',
    audio_text: null,
  };

  switch (archetype) {
    case 'dialogue_response':
      return {
        ...base,
        speaker_name: 'Teacher',
        speaker_line: 'How are you today?',
        options: ['I am fine, thank you.', 'I am ten years.', 'Yesterday.'],
        correct_option_index: 0,
      };
    case 'fill_blank_bank':
      return {
        ...base,
        prompt: 'Complete the sentence with the correct word.',
        sentence_template: 'She ___ to school every day.',
        word_bank: ['goes', 'go', 'going'],
        accepted_answers: ['goes'],
        allow_free_typing: false,
      };
    case 'word_unscramble':
      return {
        ...base,
        prompt: 'Put the words in the correct order.',
        scrambled_tokens: ['like', 'I', 'apples'],
        accepted_sentences: ['I like apples.'],
      };
    case 'bucket_sort':
      return {
        ...base,
        prompt: 'Sort each word into the right box.',
        bucket_a_label: 'Group A',
        bucket_b_label: 'Group B',
        items: [
          { text: 'apple', correct_bucket: 'A' },
          { text: 'banana', correct_bucket: 'A' },
          { text: 'dog', correct_bucket: 'B' },
        ],
      };
    case 'short_text_cloze':
      return {
        ...base,
        prompt: 'Read the short text and complete the gaps.',
        text: 'Tom [1] to the park every Sunday.',
        gaps: [
          {
            gap_number: 1,
            options: ['goes', 'go', 'going'],
            accepted_answers: ['goes'],
            max_words: 3,
          },
        ],
      };
    case 'phonics_sound_match':
      return {
        ...base,
        prompt: 'Choose the word with the target sound.',
        target_phoneme: 'sh',
        audio_asset_key: 'phoneme_sh',
        options: ['ship', 'cat', 'dog'],
        correct_option_index: 0,
      };
    case 'multiple_choice':
    default:
      return {
        ...base,
        options: ['Option A', 'Option B', 'Option C'],
        correct_option_index: 0,
      };
  }
}

export const HomeworkPackEditorModal: React.FC<HomeworkPackEditorModalProps> = ({
  isOpen,
  pack,
  defaultApplyToBand = true,
  onClose,
  onSave,
}) => {
  const [packTitle, setPackTitle] = useState('');
  const [estimatedMinutes, setEstimatedMinutes] = useState(10);
  const [exercises, setExercises] = useState<MirrorExerciseRaw[]>([]);
  const [applyToBand, setApplyToBand] = useState(defaultApplyToBand);
  const [activeTab, setActiveTab] = useState<'visual' | 'json'>('visual');
  const [rawJson, setRawJson] = useState('');
  const [jsonError, setJsonError] = useState<string | null>(null);
  const [newArchetype, setNewArchetype] = useState('multiple_choice');
  const [isSaving, setIsSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen && pack) {
      const cloned = pack.exercises_json.map((ex) =>
        JSON.parse(JSON.stringify(ex)),
      ) as MirrorExerciseRaw[];
      setPackTitle(pack.pack_title || '');
      setEstimatedMinutes(pack.estimated_minutes || 10);
      setExercises(cloned);
      setRawJson(JSON.stringify(cloned, null, 2));
      setApplyToBand(defaultApplyToBand && Boolean(pack.weekly_log_id));
      setActiveTab('visual');
      setJsonError(null);
      setSaveError(null);
    }
  }, [isOpen, pack, defaultApplyToBand]);

  if (!isOpen || !pack) {
    return null;
  }

  const updateExercises = (
    updater: (prev: MirrorExerciseRaw[]) => MirrorExerciseRaw[],
  ) => {
    setExercises((prev) => {
      const next = updater(prev);
      setRawJson(JSON.stringify(next, null, 2));
      setJsonError(null);
      setSaveError(null);
      return next;
    });
  };

  const updateExerciseAt = (
    idx: number,
    patch: Partial<MirrorExerciseRaw>,
  ) => {
    updateExercises((prev) =>
      prev.map((ex, i) => (i === idx ? { ...ex, ...patch } : ex)),
    );
  };

  const moveExercise = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= exercises.length) return;
    updateExercises((prev) => {
      const next = [...prev];
      const [moved] = next.splice(idx, 1);
      next.splice(target, 0, moved);
      return next;
    });
  };

  const deleteExercise = (idx: number) => {
    if (exercises.length <= 1) {
      setSaveError('The pack must keep at least 1 exercise.');
      return;
    }
    updateExercises((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleAddExercise = () => {
    const refCode = exercises[0]?.curriculum_item_code ?? 'CURR-ITEM-1';
    const created = createDefaultExercise(
      newArchetype,
      exercises.length,
      refCode,
      pack.band_snapshot,
    );
    updateExercises((prev) => [...prev, created]);
  };

  const handleRawJsonChange = (text: string) => {
    setRawJson(text);
    setSaveError(null);
    try {
      const parsed = JSON.parse(text);
      if (!Array.isArray(parsed) || parsed.length === 0) {
        setJsonError('JSON must be a non-empty list of exercises.');
        return;
      }
      setExercises(parsed as MirrorExerciseRaw[]);
      setJsonError(null);
    } catch (err) {
      setJsonError(err instanceof Error ? err.message : 'Invalid JSON');
    }
  };

  const handleSubmit = async () => {
    if (jsonError) {
      setSaveError('Fix the JSON before saving.');
      return;
    }
    setIsSaving(true);
    setSaveError(null);
    try {
      await onSave(pack.id, {
        pack_title: packTitle.trim() || pack.pack_title || 'Practice pack',
        estimated_minutes: Math.max(1, Math.min(120, estimatedMinutes)),
        exercises,
        apply_to_matching_band: Boolean(pack.weekly_log_id) && applyToBand,
      });
      onClose();
    } catch (err) {
      setSaveError(
        err instanceof Error
          ? err.message
          : 'Could not save changes to the pack.',
      );
    } finally {
      setIsSaving(false);
    }
  };

  const dayLabel = DAY_NAMES[pack.day_index - 1] ?? `Day ${pack.day_index}`;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/55 backdrop-blur-xs p-3 sm:p-5"
      role="dialog"
      aria-modal="true"
      aria-label="Edit generated exercises"
    >
      <div className="w-full max-w-4xl max-h-[92vh] bg-white rounded-2xl shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-200 bg-slate-50 flex items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#0d3471] text-white">
                {dayLabel}
              </span>
              <span className="px-2 py-0.5 rounded-md text-[11px] font-bold uppercase bg-sky-100 text-sky-900">
                Band {pack.band_snapshot}
              </span>
              {pack.student_full_name && (
                <span className="text-xs font-semibold text-slate-600">
                  · {pack.student_full_name}
                </span>
              )}
            </div>
            <h2 className="text-base font-extrabold text-slate-900 mt-1">
              Review & edit generated exercises ({exercises.length})
            </h2>
          </div>
          <button
            type="button"
            disabled={isSaving}
            onClick={onClose}
            aria-label="Close exercise editor"
            className="p-2 rounded-xl text-slate-500 hover:bg-slate-200/70 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {/* Pack metadata */}
          <div className="grid grid-cols-1 sm:grid-cols-12 gap-3 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
            <div className="sm:col-span-9">
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Pack title
              </label>
              <input
                type="text"
                value={packTitle}
                onChange={(e) => setPackTitle(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 focus:border-[#0d3471] focus:outline-none"
              />
            </div>
            <div className="sm:col-span-3">
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Estimated minutes
              </label>
              <input
                type="number"
                min={1}
                max={60}
                value={estimatedMinutes}
                onChange={(e) =>
                  setEstimatedMinutes(Math.max(1, Number(e.target.value) || 10))
                }
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900"
              />
            </div>
          </div>

          {/* Mode Tabs + Add Exercise */}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="inline-flex rounded-xl bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => setActiveTab('visual')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                  activeTab === 'visual'
                    ? 'bg-white text-[#0d3471] shadow-2xs'
                    : 'text-slate-600'
                }`}
              >
                <Layers className="w-3.5 h-3.5" />
                Visual editor
              </button>
              <button
                type="button"
                onClick={() => setActiveTab('json')}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                  activeTab === 'json'
                    ? 'bg-white text-[#0d3471] shadow-2xs'
                    : 'text-slate-600'
                }`}
              >
                <Code2 className="w-3.5 h-3.5" />
                Advanced JSON
              </button>
            </div>

            {activeTab === 'visual' && exercises.length < 15 && (
              <div className="flex items-center gap-1.5">
                <select
                  value={newArchetype}
                  onChange={(e) => setNewArchetype(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700"
                >
                  {Object.entries(ARCHETYPE_LABELS).map(([key, label]) => (
                    <option key={key} value={key}>
                      {label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={handleAddExercise}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold bg-[#0d3471]/10 text-[#0d3471] hover:bg-[#0d3471]/15 cursor-pointer"
                >
                  <Plus className="w-3.5 h-3.5" />
                  Add exercise
                </button>
              </div>
            )}
          </div>

          {saveError && (
            <div
              role="alert"
              className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 font-semibold flex items-start gap-2"
            >
              <AlertTriangle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              <span>{saveError}</span>
            </div>
          )}

          {activeTab === 'json' ? (
            <div className="space-y-2">
              {jsonError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                  <strong>JSON Error:</strong> {jsonError}
                </div>
              )}
              <textarea
                rows={18}
                spellCheck={false}
                value={rawJson}
                onChange={(e) => handleRawJsonChange(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-slate-950 text-emerald-200 font-mono text-xs p-4"
              />
            </div>
          ) : (
            <div className="space-y-4">
              {exercises.map((ex, idx) => {
                const archetypeLabel =
                  ARCHETYPE_LABELS[ex.archetype] ?? ex.archetype;
                const options = toStringArray(ex.options);
                const correctIdx =
                  typeof ex.correct_option_index === 'number'
                    ? ex.correct_option_index
                    : 0;
                const wordBank = toStringArray(ex.word_bank);
                const acceptedAnswers = toStringArray(ex.accepted_answers);
                const scrambledTokens = toStringArray(ex.scrambled_tokens);
                const acceptedSentences = toStringArray(ex.accepted_sentences);
                const bucketItems = toBucketItems(ex.items);
                const clozeGaps = toClozeGaps(ex.gaps);

                return (
                  <div
                    key={`${ex.exercise_id}-${idx}`}
                    className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-2xs"
                  >
                    {/* Exercise Header */}
                    <div className="px-4 py-2.5 bg-slate-50 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="w-6 h-6 rounded-lg bg-[#0d3471] text-white text-xs font-extrabold flex items-center justify-center">
                          {idx + 1}
                        </span>
                        <span className="text-xs font-bold text-slate-800">
                          {archetypeLabel}
                        </span>
                        <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-slate-200/70 text-slate-600">
                          {ex.curriculum_item_code}
                        </span>
                      </div>
                      <div className="flex items-center gap-1">
                        <button
                          type="button"
                          disabled={idx === 0}
                          onClick={() => moveExercise(idx, -1)}
                          aria-label="Move exercise up"
                          className="p-1 rounded hover:bg-slate-200 text-slate-500 disabled:opacity-30 cursor-pointer"
                        >
                          <ArrowUp className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={idx === exercises.length - 1}
                          onClick={() => moveExercise(idx, 1)}
                          aria-label="Move exercise down"
                          className="p-1 rounded hover:bg-slate-200 text-slate-500 disabled:opacity-30 cursor-pointer"
                        >
                          <ArrowDown className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => deleteExercise(idx)}
                          aria-label="Delete exercise"
                          className="p-1 rounded hover:bg-rose-100 text-slate-500 hover:text-rose-700 cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Exercise Fields */}
                    <div className="p-4 space-y-3">
                      <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
                        <div className="md:col-span-9">
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Prompt
                          </label>
                          <textarea
                            rows={2}
                            value={ex.prompt}
                            onChange={(e) =>
                              updateExerciseAt(idx, { prompt: e.target.value })
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-900 focus:border-[#0d3471] focus:outline-none"
                          />
                        </div>
                        <div className="md:col-span-3">
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Curriculum code
                          </label>
                          <input
                            type="text"
                            value={ex.curriculum_item_code}
                            onChange={(e) =>
                              updateExerciseAt(idx, {
                                curriculum_item_code: e.target.value,
                              })
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono"
                          />
                        </div>
                      </div>

                      {/* Archetype-specific controls */}
                      {(ex.archetype === 'multiple_choice' ||
                        ex.archetype === 'dialogue_response' ||
                        ex.archetype === 'phonics_sound_match') && (
                        <div className="space-y-2.5 rounded-xl bg-slate-50 border border-slate-200/80 p-3">
                          {ex.archetype === 'dialogue_response' && (
                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                              <div>
                                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                  Speaker
                                </label>
                                <input
                                  type="text"
                                  value={String(ex.speaker_name ?? '')}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      speaker_name: e.target.value,
                                    })
                                  }
                                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                                />
                              </div>
                              <div className="sm:col-span-2">
                                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                  Speaker line
                                </label>
                                <input
                                  type="text"
                                  value={String(ex.speaker_line ?? '')}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      speaker_line: e.target.value,
                                    })
                                  }
                                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                                />
                              </div>
                            </div>
                          )}

                          {ex.archetype === 'phonics_sound_match' && (
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                              <div>
                                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                  Target phoneme / grapheme
                                </label>
                                <input
                                  type="text"
                                  value={String(ex.target_phoneme ?? '')}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      target_phoneme: e.target.value,
                                    })
                                  }
                                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                                />
                              </div>
                              <div>
                                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                  Audio key (audio_asset_key)
                                </label>
                                <input
                                  type="text"
                                  value={String(ex.audio_asset_key ?? '')}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      audio_asset_key: e.target.value,
                                    })
                                  }
                                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono"
                                />
                              </div>
                            </div>
                          )}

                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-bold text-slate-600">
                              Options (select the correct answer)
                            </span>
                            {options.length < 4 && (
                              <button
                                type="button"
                                onClick={() =>
                                  updateExerciseAt(idx, {
                                    options: [
                                      ...options,
                                      `Option ${options.length + 1}`,
                                    ],
                                  })
                                }
                                className="text-[11px] font-bold text-[#0d3471] hover:underline cursor-pointer"
                              >
                                + Add option
                              </button>
                            )}
                          </div>
                          <div className="space-y-1.5">
                            {options.map((opt, oIdx) => (
                              <div
                                key={oIdx}
                                className="flex items-center gap-2"
                              >
                                <input
                                  type="radio"
                                  name={`correct-${ex.exercise_id}-${idx}`}
                                  checked={correctIdx === oIdx}
                                  onChange={() =>
                                    updateExerciseAt(idx, {
                                      correct_option_index: oIdx,
                                    })
                                  }
                                  className="accent-emerald-600 cursor-pointer"
                                  title="Mark as correct answer"
                                />
                                <input
                                  type="text"
                                  value={opt}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      options: options.map((val, i) =>
                                        i === oIdx ? e.target.value : val,
                                      ),
                                    })
                                  }
                                  className={`flex-1 rounded-lg border px-2.5 py-1.5 text-xs ${
                                    correctIdx === oIdx
                                      ? 'border-emerald-400 bg-emerald-50/70 font-semibold text-emerald-950'
                                      : 'border-slate-300 bg-white text-slate-800'
                                  }`}
                                />
                                {options.length > 2 && (
                                  <button
                                    type="button"
                                    onClick={() => {
                                      const nextOpts = options.filter(
                                        (_, i) => i !== oIdx,
                                      );
                                      const nextCorrect =
                                        correctIdx >= nextOpts.length
                                          ? 0
                                          : correctIdx > oIdx
                                            ? correctIdx - 1
                                            : correctIdx;
                                      updateExerciseAt(idx, {
                                        options: nextOpts,
                                        correct_option_index: nextCorrect,
                                      });
                                    }}
                                    className="p-1 text-slate-400 hover:text-rose-600 cursor-pointer"
                                    aria-label="Remove option"
                                  >
                                    <X className="w-3.5 h-3.5" />
                                  </button>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {ex.archetype === 'fill_blank_bank' && (
                        <div className="space-y-2.5 rounded-xl bg-slate-50 border border-slate-200/80 p-3">
                          <div>
                            <label className="block text-[11px] font-bold text-slate-600 mb-1">
                              Sentence template (must contain <code>___</code>)
                            </label>
                            <input
                              type="text"
                              value={String(ex.sentence_template ?? '')}
                              onChange={(e) =>
                                updateExerciseAt(idx, {
                                  sentence_template: e.target.value,
                                })
                              }
                              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                            />
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                            <div>
                              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                Word bank (comma-separated)
                              </label>
                              <input
                                type="text"
                                value={wordBank.join(', ')}
                                onChange={(e) =>
                                  updateExerciseAt(idx, {
                                    word_bank: e.target.value
                                      .split(',')
                                      .map((s) => s.trim())
                                      .filter(Boolean),
                                  })
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                              />
                            </div>
                            <div>
                              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                Accepted answers (comma-separated)
                              </label>
                              <input
                                type="text"
                                value={acceptedAnswers.join(', ')}
                                onChange={(e) =>
                                  updateExerciseAt(idx, {
                                    accepted_answers: e.target.value
                                      .split(',')
                                      .map((s) => s.trim())
                                      .filter(Boolean),
                                  })
                                }
                                className="w-full rounded-lg border border-emerald-300 bg-emerald-50/40 px-2.5 py-1.5 text-xs font-semibold"
                              />
                            </div>
                          </div>
                          <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={Boolean(ex.allow_free_typing)}
                              onChange={(e) =>
                                updateExerciseAt(idx, {
                                  allow_free_typing: e.target.checked,
                                })
                              }
                              className="accent-[#0d3471]"
                            />
                            Allow free typing (word bank optional)
                          </label>
                        </div>
                      )}

                      {ex.archetype === 'word_unscramble' && (
                        <div className="space-y-2.5 rounded-xl bg-slate-50 border border-slate-200/80 p-3">
                          <div>
                            <div className="flex items-center justify-between mb-1">
                              <label className="text-[11px] font-bold text-slate-600">
                                Accepted sentence(s) (one per line)
                              </label>
                              <button
                                type="button"
                                onClick={() => {
                                  const firstSentence =
                                    acceptedSentences[0] ?? '';
                                  const tokens = firstSentence
                                    .replace(/[.!?]+$/g, '')
                                    .split(/\s+/)
                                    .filter(Boolean);
                                  const reversed = [...tokens].reverse();
                                  updateExerciseAt(idx, {
                                    scrambled_tokens: reversed,
                                  });
                                }}
                                className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0d3471] hover:underline cursor-pointer"
                              >
                                <Shuffle className="w-3 h-3" />
                                Sync tiles from sentence
                              </button>
                            </div>
                            <textarea
                              rows={2}
                              value={acceptedSentences.join('\n')}
                              onChange={(e) =>
                                updateExerciseAt(idx, {
                                  accepted_sentences: e.target.value
                                    .split('\n')
                                    .map((s) => s.trim())
                                    .filter(Boolean),
                                })
                              }
                              className="w-full rounded-lg border border-emerald-300 bg-emerald-50/40 px-2.5 py-1.5 text-xs font-semibold"
                            />
                          </div>
                          <div>
                            <label className="block text-[11px] font-bold text-slate-600 mb-1">
                              Scrambled tiles (comma-separated)
                            </label>
                            <input
                              type="text"
                              value={scrambledTokens.join(', ')}
                              onChange={(e) =>
                                updateExerciseAt(idx, {
                                  scrambled_tokens: e.target.value
                                    .split(',')
                                    .map((s) => s.trim())
                                    .filter(Boolean),
                                })
                              }
                              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                            />
                          </div>
                        </div>
                      )}

                      {ex.archetype === 'bucket_sort' && (
                        <div className="space-y-2.5 rounded-xl bg-slate-50 border border-slate-200/80 p-3">
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                            <div>
                              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                Bucket A label
                              </label>
                              <input
                                type="text"
                                value={String(ex.bucket_a_label ?? '')}
                                onChange={(e) =>
                                  updateExerciseAt(idx, {
                                    bucket_a_label: e.target.value,
                                  })
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                              />
                            </div>
                            <div>
                              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                Bucket B label
                              </label>
                              <input
                                type="text"
                                value={String(ex.bucket_b_label ?? '')}
                                onChange={(e) =>
                                  updateExerciseAt(idx, {
                                    bucket_b_label: e.target.value,
                                  })
                                }
                                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                              />
                            </div>
                          </div>
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-bold text-slate-600">
                              Cards to sort (3–6)
                            </span>
                            {bucketItems.length < 6 && (
                              <button
                                type="button"
                                onClick={() =>
                                  updateExerciseAt(idx, {
                                    items: [
                                      ...bucketItems,
                                      { text: 'new item', correct_bucket: 'A' },
                                    ],
                                  })
                                }
                                className="text-[11px] font-bold text-[#0d3471] hover:underline cursor-pointer"
                              >
                                + Add card
                              </button>
                            )}
                          </div>
                          <div className="space-y-1.5">
                            {bucketItems.map((bItem, bIdx) => (
                              <div
                                key={bIdx}
                                className="flex items-center gap-2"
                              >
                                <input
                                  type="text"
                                  value={bItem.text}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      items: bucketItems.map((it, i) =>
                                        i === bIdx
                                          ? { ...it, text: e.target.value }
                                          : it,
                                      ),
                                    })
                                  }
                                  className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                                />
                                <select
                                  value={bItem.correct_bucket}
                                  onChange={(e) =>
                                    updateExerciseAt(idx, {
                                      items: bucketItems.map((it, i) =>
                                        i === bIdx
                                          ? {
                                              ...it,
                                              correct_bucket:
                                                e.target.value === 'B'
                                                  ? 'B'
                                                  : 'A',
                                            }
                                          : it,
                                      ),
                                    })
                                  }
                                  className="rounded-lg border border-emerald-300 bg-emerald-50 px-2 py-1.5 text-xs font-bold text-emerald-900"
                                >
                                  <option value="A">Bucket A</option>
                                  <option value="B">Bucket B</option>
                                </select>
                                {bucketItems.length > 3 && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      updateExerciseAt(idx, {
                                        items: bucketItems.filter(
                                          (_, i) => i !== bIdx,
                                        ),
                                      })
                                    }
                                    className="p-1 text-slate-400 hover:text-rose-600 cursor-pointer"
                                  >
                                    <X className="w-3.5 h-3.5" />
                                  </button>
                                )}
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {ex.archetype === 'short_text_cloze' && (
                        <div className="space-y-2.5 rounded-xl bg-slate-50 border border-slate-200/80 p-3">
                          <div>
                            <label className="block text-[11px] font-bold text-slate-600 mb-1">
                              Text with markers [1], [2]...
                            </label>
                            <textarea
                              rows={3}
                              value={String(ex.text ?? '')}
                              onChange={(e) =>
                                updateExerciseAt(idx, { text: e.target.value })
                              }
                              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                            />
                          </div>
                          <div className="space-y-2">
                            {clozeGaps.map((gap, gIdx) => (
                              <div
                                key={gap.gap_number}
                                className="rounded-lg border border-slate-200 bg-white p-2.5 grid grid-cols-1 sm:grid-cols-2 gap-2"
                              >
                                <div>
                                  <label className="block text-[10px] font-bold text-slate-600 mb-1">
                                    Gap [{gap.gap_number}] — Options
                                    (optional, 2–4 comma-separated)
                                  </label>
                                  <input
                                    type="text"
                                    value={(gap.options ?? []).join(', ')}
                                    placeholder="Empty = open 1–3 word answer"
                                    onChange={(e) => {
                                      const parts = e.target.value
                                        .split(',')
                                        .map((s) => s.trim())
                                        .filter(Boolean);
                                      updateExerciseAt(idx, {
                                        gaps: clozeGaps.map((g, i) =>
                                          i === gIdx
                                            ? {
                                                ...g,
                                                options:
                                                  parts.length > 0
                                                    ? parts
                                                    : null,
                                              }
                                            : g,
                                        ),
                                      });
                                    }}
                                    className="w-full rounded-lg border border-slate-300 px-2 py-1 text-xs"
                                  />
                                </div>
                                <div>
                                  <label className="block text-[10px] font-bold text-slate-600 mb-1">
                                    Gap [{gap.gap_number}] — Accepted answers
                                    (comma-separated)
                                  </label>
                                  <input
                                    type="text"
                                    value={gap.accepted_answers.join(', ')}
                                    onChange={(e) =>
                                      updateExerciseAt(idx, {
                                        gaps: clozeGaps.map((g, i) =>
                                          i === gIdx
                                            ? {
                                                ...g,
                                                accepted_answers: e.target.value
                                                  .split(',')
                                                  .map((s) => s.trim())
                                                  .filter(Boolean),
                                              }
                                            : g,
                                        ),
                                      })
                                    }
                                    className="w-full rounded-lg border border-emerald-300 bg-emerald-50/40 px-2 py-1 text-xs font-semibold"
                                  />
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      {/* Pedagogical Hint, Explanation & Feedback */}
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5 pt-1">
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Hint (after 1st mistake)
                          </label>
                          <input
                            type="text"
                            value={String(ex.hint ?? '')}
                            onChange={(e) =>
                              updateExerciseAt(idx, { hint: e.target.value })
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Final explanation (optional)
                          </label>
                          <input
                            type="text"
                            value={String(ex.explanation ?? '')}
                            onChange={(e) =>
                              updateExerciseAt(idx, {
                                explanation: e.target.value || null,
                              })
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Positive feedback message
                          </label>
                          <input
                            type="text"
                            value={String(ex.positive_feedback ?? '')}
                            onChange={(e) =>
                              updateExerciseAt(idx, {
                                positive_feedback: e.target.value,
                              })
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3.5 border-t border-slate-200 bg-slate-50 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          {pack.weekly_log_id ? (
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={applyToBand}
                onChange={(e) => setApplyToBand(e.target.checked)}
                className="accent-[#0d3471]"
              />
              <Users className="w-3.5 h-3.5 text-[#0d3471] flex-shrink-0" />
              <span>
                Also apply to all students in band{' '}
                <strong className="uppercase">{pack.band_snapshot}</strong> on{' '}
                <strong>{dayLabel}</strong> who have not started yet
              </span>
            </label>
          ) : (
            <span className="text-xs text-slate-500">
              Individual pack edit.
            </span>
          )}

          <div className="flex items-center justify-end gap-2 flex-shrink-0">
            <button
              type="button"
              disabled={isSaving}
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-bold border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={isSaving || Boolean(jsonError)}
              onClick={() => void handleSubmit()}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] disabled:opacity-50 shadow-sm cursor-pointer"
            >
              {isSaving ? (
                'Saving...'
              ) : (
                <>
                  <Save className="w-3.5 h-3.5" />
                  Save exercises
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

export const ExerciseTeacherPreview: React.FC<{
  exercise: MirrorExerciseRaw;
  index: number;
}> = ({ exercise, index }) => {
  const options = toStringArray(exercise.options);
  const correctIdx =
    typeof exercise.correct_option_index === 'number'
      ? exercise.correct_option_index
      : -1;
  const wordBank = toStringArray(exercise.word_bank);
  const acceptedAnswers = toStringArray(exercise.accepted_answers);
  const scrambledTokens = toStringArray(exercise.scrambled_tokens);
  const acceptedSentences = toStringArray(exercise.accepted_sentences);
  const bucketItems = toBucketItems(exercise.items);
  const clozeGaps = toClozeGaps(exercise.gaps);

  return (
    <div className="space-y-2">
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-semibold text-slate-900">
          {index + 1}. {exercise.prompt}
        </p>
        <div className="flex items-center gap-1.5 flex-shrink-0">
          <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 text-[10px] font-bold uppercase">
            {ARCHETYPE_LABELS[exercise.archetype] ?? exercise.archetype}
          </span>
        </div>
      </div>

      {exercise.archetype === 'dialogue_response' && exercise.speaker_line && (
        <p className="text-xs bg-indigo-50/70 border border-indigo-100 rounded-lg px-2.5 py-1.5 text-indigo-950">
          <strong>{String(exercise.speaker_name ?? 'Speaker')}:</strong> “
          {String(exercise.speaker_line)}”
        </p>
      )}

      {options.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {options.map((opt, oIdx) => (
            <span
              key={oIdx}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs border ${
                oIdx === correctIdx
                  ? 'bg-emerald-50 border-emerald-300 text-emerald-900 font-bold'
                  : 'bg-slate-50 border-slate-200 text-slate-700'
              }`}
            >
              {oIdx === correctIdx && (
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600" />
              )}
              {opt}
            </span>
          ))}
        </div>
      )}

      {exercise.archetype === 'fill_blank_bank' && exercise.sentence_template && (
        <div className="text-xs space-y-1">
          <p className="font-medium text-slate-800 bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5">
            {String(exercise.sentence_template)}
          </p>
          <p className="text-emerald-800 font-semibold">
            Answer(s): {acceptedAnswers.join(' / ')}
            {wordBank.length > 0 && (
              <span className="text-slate-500 font-normal">
                {' '}
                · Bank: {wordBank.join(', ')}
              </span>
            )}
          </p>
        </div>
      )}

      {exercise.archetype === 'word_unscramble' && (
        <div className="text-xs space-y-1">
          <p className="text-slate-600">
            Tiles: <span className="font-mono">{scrambledTokens.join(' · ')}</span>
          </p>
          <p className="text-emerald-800 font-semibold">
            Correct: {acceptedSentences.join(' / ')}
          </p>
        </div>
      )}

      {exercise.archetype === 'bucket_sort' && bucketItems.length > 0 && (
        <div className="text-xs flex flex-wrap gap-1.5">
          {bucketItems.map((it, bIdx) => (
            <span
              key={bIdx}
              className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200 text-slate-700"
            >
              {it.text} →{' '}
              <strong className="text-emerald-800">
                {it.correct_bucket === 'A'
                  ? String(exercise.bucket_a_label ?? 'A')
                  : String(exercise.bucket_b_label ?? 'B')}
              </strong>
            </span>
          ))}
        </div>
      )}

      {exercise.archetype === 'short_text_cloze' && exercise.text && (
        <div className="text-xs space-y-1">
          <p className="bg-slate-50 border border-slate-200 rounded-lg px-2.5 py-1.5 text-slate-800">
            {String(exercise.text)}
          </p>
          <div className="flex flex-wrap gap-2 text-emerald-800 font-semibold">
            {clozeGaps.map((g) => (
              <span key={g.gap_number}>
                [{g.gap_number}] {g.accepted_answers.join('/')}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
