import React, { useEffect, useState } from 'react';
import { RotateCcw } from 'lucide-react';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentWordUnscramblePublic,
} from '../../types/studentSession';

interface WordUnscrambleCardProps {
  exercise: StudentWordUnscramblePublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

export const WordUnscrambleCard: React.FC<WordUnscrambleCardProps> = ({
  exercise,
  theme,
  disabled,
  submitting,
  result,
  onSubmit,
}) => {
  // Store selected token indices (supports duplicate words cleanly!)
  const [selectedIndices, setSelectedIndices] = useState<number[]>([]);

  useEffect(() => {
    setSelectedIndices([]);
  }, [exercise.exercise_id]);

  const isPrimary = theme === 'primary';
  const allPlaced = selectedIndices.length === exercise.scrambled_tokens.length;

  const handleAddToken = (tokenIdx: number) => {
    if (disabled || submitting || selectedIndices.includes(tokenIdx)) {
      return;
    }
    setSelectedIndices((prev) => [...prev, tokenIdx]);
  };

  const handleRemovePosition = (posIdx: number) => {
    if (disabled || submitting) {
      return;
    }
    setSelectedIndices((prev) => prev.filter((_, idx) => idx !== posIdx));
  };

  const handleReset = () => {
    if (disabled || submitting) {
      return;
    }
    setSelectedIndices([]);
  };

  const handleConfirm = () => {
    if (!allPlaced || disabled || submitting) {
      return;
    }
    const orderedTokens = selectedIndices.map(
      (idx) => exercise.scrambled_tokens[idx],
    );
    onSubmit({ ordered_tokens: orderedTokens });
  };

  return (
    <div className="space-y-5">
      <div className="flex items-start justify-between gap-3">
        <h2
          className={
            isPrimary
              ? 'text-xl sm:text-2xl font-extrabold text-slate-900 leading-snug'
              : 'text-lg sm:text-xl font-semibold text-slate-900 leading-snug'
          }
        >
          {exercise.prompt}
        </h2>
        {!disabled && selectedIndices.length > 0 && (
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold text-slate-600 bg-slate-100 hover:bg-slate-200 flex-shrink-0"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            Reiniciar
          </button>
        )}
      </div>

      {/* Assembled sentence tray (tap a placed chip to remove) */}
      <div
        className={`min-h-[84px] p-4 border-2 border-dashed flex flex-wrap items-center gap-2 transition-colors ${
          isPrimary ? 'rounded-3xl' : 'rounded-2xl'
        } ${
          result?.is_correct
            ? 'border-emerald-400 bg-emerald-50/70'
            : selectedIndices.length > 0
              ? 'border-sky-300 bg-sky-50/50'
              : 'border-slate-300 bg-slate-50/70'
        }`}
        aria-label="Frase construida"
      >
        {selectedIndices.length === 0 ? (
          <span className="text-sm font-medium text-slate-400">
            Toca las fichas de abajo en el orden correcto...
          </span>
        ) : (
          selectedIndices.map((tokenIdx, posIdx) => (
            <button
              key={`placed-${posIdx}-${tokenIdx}`}
              type="button"
              disabled={disabled || submitting}
              onClick={() => handleRemovePosition(posIdx)}
              title="Tocar para quitar"
              className={`border-2 transition-all ${
                isPrimary
                  ? 'min-h-[46px] px-4 py-2 rounded-2xl text-base font-extrabold'
                  : 'min-h-[38px] px-3.5 py-1.5 rounded-xl text-sm font-semibold'
              } ${
                result?.is_correct
                  ? 'border-emerald-500 bg-emerald-600 text-white'
                  : isPrimary
                    ? 'border-sky-600 bg-sky-600 text-white hover:bg-sky-700'
                    : 'border-[#0d3471] bg-[#0d3471] text-white hover:bg-[#092654]'
              } disabled:cursor-not-allowed`}
            >
              {exercise.scrambled_tokens[tokenIdx]}
            </button>
          ))
        )}
      </div>

      {/* Source token chips (tap to place) */}
      <div className="space-y-2">
        <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
          Fichas disponibles
        </p>
        <div className="flex flex-wrap gap-2.5">
          {exercise.scrambled_tokens.map((token, idx) => {
            const isUsed = selectedIndices.includes(idx);
            return (
              <button
                key={`${exercise.exercise_id}-tok-${idx}`}
                type="button"
                disabled={disabled || submitting || isUsed}
                onClick={() => handleAddToken(idx)}
                className={`border-2 transition-all ${
                  isPrimary
                    ? 'min-h-[50px] px-4 py-2.5 rounded-2xl text-base font-extrabold'
                    : 'min-h-[42px] px-3.5 py-2 rounded-xl text-sm font-semibold'
                } ${
                  isUsed
                    ? 'border-slate-200 bg-slate-100 text-slate-300 cursor-default'
                    : 'border-slate-200 bg-white text-slate-800 hover:border-sky-400 hover:bg-sky-50 shadow-2xs'
                }`}
              >
                {token}
              </button>
            );
          })}
        </div>
      </div>

      {!disabled && (
        <button
          type="button"
          onClick={handleConfirm}
          disabled={!allPlaced || submitting}
          className={`w-full font-bold transition-all ${
            isPrimary
              ? 'min-h-[54px] rounded-2xl text-base bg-sky-600 hover:bg-sky-700 text-white shadow-sm'
              : 'min-h-[46px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
          } disabled:opacity-40 disabled:cursor-not-allowed`}
        >
          {submitting ? 'Comprobando...' : 'Comprobar orden'}
        </button>
      )}
    </div>
  );
};
