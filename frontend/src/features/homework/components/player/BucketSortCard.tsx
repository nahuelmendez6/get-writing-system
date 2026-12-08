import React, { useEffect, useState } from 'react';
import { CheckCircle2, XCircle } from 'lucide-react';
import type { BucketKey } from '../../types/exercises';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentBucketSortPublic,
} from '../../types/studentSession';

interface BucketSortCardProps {
  exercise: StudentBucketSortPublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

export const BucketSortCard: React.FC<BucketSortCardProps> = ({
  exercise,
  theme,
  disabled,
  submitting,
  result,
  onSubmit,
}) => {
  const [assignments, setAssignments] = useState<Record<string, BucketKey>>({});

  useEffect(() => {
    setAssignments({});
  }, [exercise.exercise_id]);

  const isPrimary = theme === 'primary';
  const allAssigned = exercise.items.every(
    (item) => assignments[item.text] === 'A' || assignments[item.text] === 'B',
  );

  const gradeByText = new Map(
    (result?.item_results ?? []).map((itemGrade) => [itemGrade.text, itemGrade]),
  );

  const handleAssign = (itemText: string, bucket: BucketKey) => {
    if (disabled || submitting) {
      return;
    }
    setAssignments((prev) => ({ ...prev, [itemText]: bucket }));
  };

  const handleConfirm = () => {
    if (!allAssigned || disabled || submitting) {
      return;
    }
    onSubmit({ assignments: { ...assignments } });
  };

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

      {/* Bucket legend header */}
      <div className="grid grid-cols-2 gap-2.5">
        <div
          className={`p-3 border-2 text-center ${
            isPrimary
              ? 'rounded-2xl bg-indigo-50 border-indigo-200 text-indigo-950'
              : 'rounded-xl bg-slate-50 border-slate-200 text-slate-900'
          }`}
        >
          <span className="block text-[11px] font-extrabold uppercase tracking-wider text-indigo-600">
            Caja A
          </span>
          <span className="text-sm font-bold leading-snug">
            {exercise.bucket_a_label}
          </span>
        </div>
        <div
          className={`p-3 border-2 text-center ${
            isPrimary
              ? 'rounded-2xl bg-teal-50 border-teal-200 text-teal-950'
              : 'rounded-xl bg-slate-50 border-slate-200 text-slate-900'
          }`}
        >
          <span className="block text-[11px] font-extrabold uppercase tracking-wider text-teal-600">
            Caja B
          </span>
          <span className="text-sm font-bold leading-snug">
            {exercise.bucket_b_label}
          </span>
        </div>
      </div>

      {/* Cards to sort into A or B */}
      <div className="space-y-3">
        {exercise.items.map((item) => {
          const chosen = assignments[item.text] ?? null;
          const itemGrade = gradeByText.get(item.text);

          let rowBorder = 'border-slate-200 bg-white';
          if (itemGrade) {
            rowBorder = itemGrade.is_correct
              ? 'border-emerald-400 bg-emerald-50/70'
              : 'border-amber-400 bg-amber-50/70';
          }

          return (
            <div
              key={`${exercise.exercise_id}-bs-${item.text}`}
              className={`border-2 p-3.5 transition-colors ${
                isPrimary ? 'rounded-2xl' : 'rounded-xl'
              } ${rowBorder}`}
            >
              <div className="flex items-center justify-between gap-2 mb-2.5">
                <span
                  className={
                    isPrimary
                      ? 'text-base font-extrabold text-slate-900'
                      : 'text-sm font-semibold text-slate-900'
                  }
                >
                  {item.text}
                </span>
                {itemGrade &&
                  (itemGrade.is_correct ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
                  ) : (
                    <XCircle className="w-5 h-5 text-amber-600 flex-shrink-0" />
                  ))}
              </div>

              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  disabled={disabled || submitting}
                  aria-pressed={chosen === 'A'}
                  onClick={() => handleAssign(item.text, 'A')}
                  className={`border-2 font-bold transition-all ${
                    isPrimary
                      ? 'min-h-[46px] px-3 py-2 rounded-xl text-sm'
                      : 'min-h-[40px] px-3 py-1.5 rounded-lg text-xs'
                  } ${
                    chosen === 'A'
                      ? 'border-indigo-600 bg-indigo-600 text-white shadow-xs'
                      : 'border-indigo-200 bg-indigo-50/40 text-indigo-900 hover:bg-indigo-100'
                  } disabled:opacity-75 disabled:cursor-not-allowed`}
                >
                  A · {exercise.bucket_a_label}
                </button>
                <button
                  type="button"
                  disabled={disabled || submitting}
                  aria-pressed={chosen === 'B'}
                  onClick={() => handleAssign(item.text, 'B')}
                  className={`border-2 font-bold transition-all ${
                    isPrimary
                      ? 'min-h-[46px] px-3 py-2 rounded-xl text-sm'
                      : 'min-h-[40px] px-3 py-1.5 rounded-lg text-xs'
                  } ${
                    chosen === 'B'
                      ? 'border-teal-600 bg-teal-600 text-white shadow-xs'
                      : 'border-teal-200 bg-teal-50/40 text-teal-900 hover:bg-teal-100'
                  } disabled:opacity-75 disabled:cursor-not-allowed`}
                >
                  B · {exercise.bucket_b_label}
                </button>
              </div>

              {itemGrade && !itemGrade.is_correct && itemGrade.expected_bucket && (
                <p className="mt-2 text-xs font-semibold text-emerald-800">
                  Caja correcta: Caja {itemGrade.expected_bucket} (
                  {itemGrade.expected_bucket === 'A'
                    ? exercise.bucket_a_label
                    : exercise.bucket_b_label}
                  )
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
          disabled={!allAssigned || submitting}
          className={`w-full font-bold transition-all ${
            isPrimary
              ? 'min-h-[54px] rounded-2xl text-base bg-sky-600 hover:bg-sky-700 text-white shadow-sm'
              : 'min-h-[46px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
          } disabled:opacity-40 disabled:cursor-not-allowed`}
        >
          {submitting ? 'Comprobando...' : 'Comprobar clasificación'}
        </button>
      )}
    </div>
  );
};
