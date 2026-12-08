import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2 } from 'lucide-react';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentShortTextClozePublic,
} from '../../types/studentSession';

interface ShortTextClozeCardProps {
  exercise: StudentShortTextClozePublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

function countWords(value: string): number {
  const cleaned = value.trim();
  if (!cleaned) {
    return 0;
  }
  return cleaned.split(/\s+/).filter(Boolean).length;
}

export const ShortTextClozeCard: React.FC<ShortTextClozeCardProps> = ({
  exercise,
  theme,
  disabled,
  submitting,
  result,
  onSubmit,
}) => {
  const [gapAnswers, setGapAnswers] = useState<Record<string, string>>({});

  useEffect(() => {
    setGapAnswers({});
  }, [exercise.exercise_id]);

  const isPrimary = theme === 'primary';
  const gradeByGap = new Map(
    (result?.gap_results ?? []).map((g) => [g.gap_number, g]),
  );

  const allFilled = exercise.gaps.every(
    (gap) => (gapAnswers[String(gap.gap_number)] ?? '').trim().length > 0,
  );

  const handleGapChange = (gapNumber: number, value: string) => {
    if (disabled || submitting) {
      return;
    }
    setGapAnswers((prev) => ({ ...prev, [String(gapNumber)]: value }));
  };

  const handleConfirm = () => {
    if (!allFilled || disabled || submitting) {
      return;
    }
    const cleaned: Record<string, string> = {};
    for (const gap of exercise.gaps) {
      cleaned[String(gap.gap_number)] = (
        gapAnswers[String(gap.gap_number)] ?? ''
      ).trim();
    }
    onSubmit({ gap_answers: cleaned });
  };

  // Split reading text around [1], [2], ... markers for clear inline preview
  const segments = exercise.text.split(/(\[\d+\])/g);

  return (
    <div className="space-y-5">
      <h2
        className={
          isPrimary
            ? 'text-xl sm:text-2xl font-extrabold text-slate-900 leading-snug'
            : 'text-lg sm:text-xl font-semibold text-slate-900 leading-snug'
        }
      >
        {exercise.prompt}
      </h2>

      {/* Reading passage with inline highlighted numbered badges */}
      <div
        className={`border-2 p-4 sm:p-5 leading-relaxed ${
          isPrimary
            ? 'rounded-3xl bg-amber-50/60 border-amber-200 text-base sm:text-lg font-medium text-slate-900'
            : 'rounded-2xl bg-slate-50 border-slate-200 text-sm sm:text-base text-slate-800'
        }`}
      >
        {segments.map((seg, idx) => {
          const match = /^\[(\d+)\]$/.exec(seg);
          if (!match) {
            return <React.Fragment key={`seg-${idx}`}>{seg}</React.Fragment>;
          }
          const num = Number(match[1]);
          const val = (gapAnswers[String(num)] ?? '').trim();
          const grade = gradeByGap.get(num);
          return (
            <span
              key={`gap-badge-${num}-${idx}`}
              className={`inline-flex items-center gap-1 mx-1 px-2.5 py-0.5 rounded-lg border font-bold align-baseline ${
                grade
                  ? grade.is_correct
                    ? 'bg-emerald-100 border-emerald-400 text-emerald-900'
                    : 'bg-amber-100 border-amber-400 text-amber-900'
                  : val
                    ? 'bg-sky-100 border-sky-400 text-sky-950'
                    : 'bg-white border-dashed border-slate-400 text-slate-500'
              }`}
            >
              <span className="text-[11px] opacity-75">[{num}]</span>
              <span>{val || '___'}</span>
            </span>
          );
        })}
      </div>

      {/* Interactive controls per gap (Part 4 chips vs Part 5 1-3 word short input) */}
      <div className="space-y-3.5">
        {exercise.gaps.map((gap) => {
          const key = String(gap.gap_number);
          const currentVal = gapAnswers[key] ?? '';
          const grade = gradeByGap.get(gap.gap_number);
          const wordCount = countWords(currentVal);
          const overLimit = gap.options === null && wordCount > gap.max_words;

          return (
            <div
              key={`${exercise.exercise_id}-gap-${gap.gap_number}`}
              className={`border-2 p-3.5 ${
                isPrimary ? 'rounded-2xl' : 'rounded-xl'
              } ${
                grade
                  ? grade.is_correct
                    ? 'border-emerald-400 bg-emerald-50/50'
                    : 'border-amber-400 bg-amber-50/50'
                  : 'border-slate-200 bg-white'
              }`}
            >
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="text-xs font-extrabold uppercase tracking-wider text-slate-600">
                  Hueco [{gap.gap_number}]
                </span>
                {gap.options === null && (
                  <span
                    className={`text-xs font-bold ${
                      overLimit ? 'text-rose-600' : 'text-slate-500'
                    }`}
                  >
                    {wordCount} / {gap.max_words}{' '}
                    {gap.max_words === 1 ? 'palabra' : 'palabras'}
                  </span>
                )}
                {grade?.is_correct && (
                  <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                )}
              </div>

              {gap.options !== null ? (
                <div className="flex flex-wrap gap-2">
                  {gap.options.map((opt) => {
                    const isSelected = currentVal === opt;
                    return (
                      <button
                        key={`g-${gap.gap_number}-opt-${opt}`}
                        type="button"
                        disabled={disabled || submitting}
                        aria-pressed={isSelected}
                        onClick={() => handleGapChange(gap.gap_number, opt)}
                        className={`border-2 font-bold transition-all ${
                          isPrimary
                            ? 'min-h-[46px] px-4 py-2 rounded-xl text-sm'
                            : 'min-h-[40px] px-3.5 py-1.5 rounded-lg text-xs'
                        } ${
                          isSelected
                            ? isPrimary
                              ? 'border-sky-600 bg-sky-600 text-white'
                              : 'border-[#0d3471] bg-[#0d3471] text-white'
                            : 'border-slate-200 bg-slate-50 text-slate-800 hover:border-sky-400 hover:bg-sky-50'
                        } disabled:opacity-75 disabled:cursor-not-allowed`}
                      >
                        {opt}
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="space-y-1.5">
                  <input
                    id={`cloze-gap-${exercise.exercise_id}-${gap.gap_number}`}
                    type="text"
                    maxLength={50}
                    autoComplete="off"
                    spellCheck={false}
                    disabled={disabled || submitting}
                    value={currentVal}
                    onChange={(e) =>
                      handleGapChange(gap.gap_number, e.target.value)
                    }
                    placeholder={`Escribe entre 1 y ${gap.max_words} palabras...`}
                    className={`w-full border-2 px-3.5 focus:outline-none ${
                      isPrimary
                        ? 'min-h-[48px] rounded-xl text-base font-bold'
                        : 'min-h-[42px] rounded-lg text-sm font-medium'
                    } ${
                      overLimit
                        ? 'border-rose-400 focus:border-rose-500'
                        : 'border-slate-200 focus:border-sky-500'
                    } bg-white text-slate-900 disabled:bg-slate-100`}
                  />
                  {(overLimit || grade?.exceeded_max_words) && (
                    <p className="inline-flex items-center gap-1 text-xs font-semibold text-rose-600">
                      <AlertCircle className="w-3.5 h-3.5" />
                      Recuerda usar máximo {gap.max_words} palabras (Cambridge Movers Part 5).
                    </p>
                  )}
                </div>
              )}

              {grade &&
                !grade.is_correct &&
                grade.expected_answers &&
                grade.expected_answers.length > 0 && (
                  <p className="mt-2 text-xs font-semibold text-emerald-800">
                    Respuesta aceptada: {grade.expected_answers[0]}
                  </p>
                )}
            </div>
          );
        })}
      </div>

      {!disabled && (
        <button
          type="button"
          onClick={handleConfirm}
          disabled={!allFilled || submitting}
          className={`w-full font-bold transition-all ${
            isPrimary
              ? 'min-h-[54px] rounded-2xl text-base bg-sky-600 hover:bg-sky-700 text-white shadow-sm'
              : 'min-h-[46px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
          } disabled:opacity-40 disabled:cursor-not-allowed`}
        >
          {submitting ? 'Comprobando...' : 'Comprobar lectura'}
        </button>
      )}
    </div>
  );
};
