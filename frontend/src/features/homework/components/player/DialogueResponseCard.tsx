import React, { useEffect, useState } from 'react';
import { CheckCircle2, MessageCircle } from 'lucide-react';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentDialogueResponsePublic,
} from '../../types/studentSession';

interface DialogueResponseCardProps {
  exercise: StudentDialogueResponsePublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

export const DialogueResponseCard: React.FC<DialogueResponseCardProps> = ({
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

      {/* Character speech bubble */}
      <div
        className={`relative border-2 p-4 sm:p-5 ${
          isPrimary
            ? 'rounded-3xl bg-amber-50/90 border-amber-200'
            : 'rounded-2xl bg-slate-50 border-slate-200'
        }`}
      >
        <div className="flex items-center gap-2 mb-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold uppercase tracking-wide ${
              isPrimary
                ? 'bg-amber-400/30 text-amber-900'
                : 'bg-[#0d3471]/10 text-[#0d3471]'
            }`}
          >
            <MessageCircle className="w-3.5 h-3.5" />
            {exercise.speaker_name}
          </span>
        </div>
        <p
          className={
            isPrimary
              ? 'text-lg sm:text-xl font-bold text-slate-900 leading-relaxed'
              : 'text-base sm:text-lg font-medium text-slate-900 leading-relaxed'
          }
        >
          “{exercise.speaker_line}”
        </p>
      </div>

      {/* Functional reply options */}
      <div className="space-y-2.5">
        <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Elige tu respuesta
        </p>
        <div className="grid grid-cols-1 gap-3" role="radiogroup" aria-label="Respuestas de diálogo">
          {exercise.options.map((option, idx) => {
            const isSelected = selectedIndex === idx;
            const isPreviouslyFailed = failedIndices.includes(idx);
            const isRevealedCorrect = revealedCorrectIndex === idx;
            const isConfirmedCorrect = Boolean(result?.is_correct && isSelected);
            const isConfirmedWrong = Boolean(
              isPreviouslyFailed || (result && !result.is_correct && isSelected),
            );

            let cardStyle = isPrimary
              ? 'border-sky-200 bg-white hover:border-sky-400 hover:bg-sky-50/60 text-slate-800'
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
                key={`${exercise.exercise_id}-dlg-${idx}`}
                type="button"
                disabled={disabled || submitting || isPreviouslyFailed}
                aria-pressed={isSelected}
                onClick={() => setSelectedIndex(idx)}
                className={`w-full flex items-center justify-between gap-3 text-left transition-all border-2 ${
                  isPrimary
                    ? 'min-h-[58px] px-4 py-3.5 rounded-2xl text-base font-bold shadow-xs'
                    : 'min-h-[48px] px-4 py-3 rounded-xl text-sm sm:text-base font-medium'
                } ${cardStyle} disabled:opacity-75 disabled:cursor-not-allowed`}
              >
                <span className="leading-snug">{option}</span>
                {(isConfirmedCorrect || isRevealedCorrect) && (
                  <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
                )}
              </button>
            );
          })}
        </div>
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
          {submitting ? 'Comprobando...' : 'Responder'}
        </button>
      )}
    </div>
  );
};
