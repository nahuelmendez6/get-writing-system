import React, { useEffect, useState } from 'react';
import { CheckCircle2 } from 'lucide-react';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentMultipleChoicePublic,
} from '../../types/studentSession';

interface MultipleChoiceCardProps {
  exercise: StudentMultipleChoicePublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

const OPTION_LETTERS = ['A', 'B', 'C', 'D'] as const;

export const MultipleChoiceCard: React.FC<MultipleChoiceCardProps> = ({
  exercise,
  theme,
  disabled,
  submitting,
  result,
  onSubmit,
}) => {
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);
  const [failedIndices, setFailedIndices] = useState<number[]>([]);

  useEffect(() => {
    setSelectedIndex(null);
    setFailedIndices([]);
  }, [exercise.exercise_id]);

  useEffect(() => {
    if (result && !result.is_correct && result.allow_retry && selectedIndex !== null) {
      setFailedIndices((prev) =>
        prev.includes(selectedIndex) ? prev : [...prev, selectedIndex],
      );
      setSelectedIndex(null);
    }
  }, [result, selectedIndex]);

  const isPrimary = theme === 'primary';
  const revealedCorrectIndex =
    typeof result?.correct_answer?.correct_option_index === 'number'
      ? result.correct_answer.correct_option_index
      : null;

  const handleConfirm = () => {
    if (selectedIndex === null || disabled || submitting) {
      return;
    }
    onSubmit({ selected_option_index: selectedIndex });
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

      <div className="grid grid-cols-1 gap-3" role="radiogroup" aria-label="Opciones de respuesta">
        {exercise.options.map((option, idx) => {
          const isSelected = selectedIndex === idx;
          const isPreviouslyFailed = failedIndices.includes(idx);
          const isRevealedCorrect = revealedCorrectIndex === idx;
          const isConfirmedCorrect = Boolean(result?.is_correct && isSelected);
          const isConfirmedWrong = Boolean(
            isPreviouslyFailed || (result && !result.is_correct && isSelected),
          );

          let cardStyle = isPrimary
            ? 'border-sky-200 bg-white hover:border-sky-400 hover:bg-sky-50/70 text-slate-800'
            : 'border-slate-200 bg-white hover:border-[#0d3471] hover:bg-slate-50 text-slate-800';

          if (isConfirmedCorrect || isRevealedCorrect) {
            cardStyle = 'border-emerald-500 bg-emerald-50 text-emerald-950 ring-2 ring-emerald-200';
          } else if (isConfirmedWrong) {
            cardStyle = 'border-amber-300 bg-amber-50/60 text-amber-800/70 line-through';
          } else if (isSelected) {
            cardStyle = isPrimary
              ? 'border-sky-600 bg-sky-50 text-sky-950 ring-2 ring-sky-200'
              : 'border-[#0d3471] bg-[#0d3471]/5 text-[#0d3471] ring-2 ring-[#0d3471]/15';
          }

          return (
            <button
              key={`${exercise.exercise_id}-opt-${idx}`}
              type="button"
              disabled={disabled || submitting || isPreviouslyFailed}
              aria-pressed={isSelected}
              onClick={() => setSelectedIndex(idx)}
              className={`w-full flex items-center gap-3.5 text-left transition-all border-2 ${
                isPrimary
                  ? 'min-h-[58px] px-4 py-3.5 rounded-2xl text-base sm:text-lg font-bold shadow-xs'
                  : 'min-h-[48px] px-4 py-3 rounded-xl text-sm sm:text-base font-medium'
              } ${cardStyle} disabled:opacity-75 disabled:cursor-not-allowed`}
            >
              <span
                className={`flex-shrink-0 flex items-center justify-center font-extrabold ${
                  isPrimary ? 'w-9 h-9 rounded-xl text-sm' : 'w-7 h-7 rounded-lg text-xs'
                } ${
                  isSelected || isRevealedCorrect
                    ? isPrimary
                      ? 'bg-sky-600 text-white'
                      : 'bg-[#0d3471] text-white'
                    : 'bg-slate-100 text-slate-600'
                }`}
              >
                {OPTION_LETTERS[idx] ?? String(idx + 1)}
              </span>
              <span className="flex-1 leading-snug">{option}</span>
              {(isConfirmedCorrect || isRevealedCorrect) && (
                <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
              )}
            </button>
          );
        })}
      </div>

      {!disabled && (
        <button
          type="button"
          onClick={handleConfirm}
          disabled={selectedIndex === null || submitting}
          className={`w-full font-bold transition-all ${
            isPrimary
              ? 'min-h-[54px] rounded-2xl text-base bg-sky-600 hover:bg-sky-700 text-white shadow-sm'
              : 'min-h-[46px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
          } disabled:opacity-40 disabled:cursor-not-allowed`}
        >
          {submitting ? 'Comprobando...' : 'Comprobar respuesta'}
        </button>
      )}
    </div>
  );
};
