import React, { useEffect, useState } from 'react';
import { CheckCircle2, Volume2 } from 'lucide-react';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentPhonicsSoundMatchPublic,
} from '../../types/studentSession';

interface PhonicsSoundMatchCardProps {
  exercise: StudentPhonicsSoundMatchPublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

export const PhonicsSoundMatchCard: React.FC<PhonicsSoundMatchCardProps> = ({
  exercise,
  theme,
  disabled,
  submitting,
  result,
  onSubmit,
}) => {
  const [selectedIndex, setSelectedIndex] = useState<number | null>(null);

  useEffect(() => {
    setSelectedIndex(null);
  }, [exercise.exercise_id]);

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

      <div className="flex items-center justify-center gap-3 p-4 rounded-3xl bg-violet-50 border-2 border-violet-200 text-violet-900">
        <Volume2 className="w-6 h-6 text-violet-600" />
        <span className="text-xl font-black tracking-wide">
          {exercise.target_phoneme}
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        {exercise.options.map((option, idx) => {
          const isSelected = selectedIndex === idx;
          const isRevealedCorrect = revealedCorrectIndex === idx;
          const isConfirmedCorrect = Boolean(result?.is_correct && isSelected);

          let style = 'border-violet-200 bg-white text-slate-900 hover:bg-violet-50';
          if (isConfirmedCorrect || isRevealedCorrect) {
            style = 'border-emerald-500 bg-emerald-50 text-emerald-950';
          } else if (isSelected) {
            style = 'border-violet-600 bg-violet-600 text-white';
          }

          return (
            <button
              key={`${exercise.exercise_id}-ph-${idx}`}
              type="button"
              disabled={disabled || submitting}
              aria-pressed={isSelected}
              onClick={() => setSelectedIndex(idx)}
              className={`min-h-[58px] px-4 py-3 rounded-2xl border-2 text-lg font-extrabold flex items-center justify-center gap-2 transition-all ${style} disabled:opacity-75`}
            >
              <span>{option}</span>
              {(isConfirmedCorrect || isRevealedCorrect) && (
                <CheckCircle2 className="w-5 h-5 text-emerald-600" />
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
          className="w-full min-h-[54px] rounded-2xl text-base font-bold bg-violet-600 hover:bg-violet-700 text-white transition-all disabled:opacity-40"
        >
          {submitting ? 'Comprobando...' : 'Comprobar sonido'}
        </button>
      )}
    </div>
  );
};
