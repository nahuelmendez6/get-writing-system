import React, { useEffect, useState } from 'react';
import type {
  HomeworkAnswerResultResponse,
  PlayerThemeMode,
  StudentAnswerPayload,
  StudentFillBlankBankPublic,
} from '../../types/studentSession';

interface FillBlankBankCardProps {
  exercise: StudentFillBlankBankPublic;
  theme: PlayerThemeMode;
  disabled: boolean;
  submitting: boolean;
  result: HomeworkAnswerResultResponse | null;
  onSubmit: (answer: StudentAnswerPayload) => void;
}

export const FillBlankBankCard: React.FC<FillBlankBankCardProps> = ({
  exercise,
  theme,
  disabled,
  submitting,
  result,
  onSubmit,
}) => {
  const [answerText, setAnswerText] = useState<string>('');

  useEffect(() => {
    setAnswerText('');
  }, [exercise.exercise_id]);

  const isPrimary = theme === 'primary';
  const parts = exercise.sentence_template.split('___');
  const beforeBlank = parts[0] ?? exercise.sentence_template;
  const afterBlank = parts.slice(1).join('___');

  const canSubmit = answerText.trim().length > 0 && !disabled && !submitting;

  const handleConfirm = () => {
    if (!canSubmit) {
      return;
    }
    onSubmit({ answer_text: answerText.trim() });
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

      {/* Sentence with highlighted interactive blank */}
      <div
        className={`border-2 p-5 text-center leading-loose ${
          isPrimary
            ? 'rounded-3xl bg-sky-50/70 border-sky-200 text-lg sm:text-xl font-bold text-slate-900'
            : 'rounded-2xl bg-slate-50 border-slate-200 text-base sm:text-lg font-medium text-slate-900'
        }`}
      >
        <span>{beforeBlank}</span>
        <span
          className={`inline-block mx-1.5 px-3.5 py-1 align-middle border-b-2 transition-colors ${
            answerText.trim()
              ? result?.is_correct
                ? 'rounded-xl bg-emerald-100 border-emerald-500 text-emerald-900 font-extrabold'
                : 'rounded-xl bg-sky-600 border-sky-700 text-white font-extrabold'
              : 'rounded-xl bg-white border-dashed border-sky-400 text-slate-400 min-w-[96px]'
          }`}
        >
          {answerText.trim() || '______'}
        </span>
        <span>{afterBlank}</span>
      </div>

      {/* Touchable word bank chips */}
      {exercise.word_bank.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
            Toca una palabra del banco
          </p>
          <div className="flex flex-wrap gap-2.5">
            {exercise.word_bank.map((word) => {
              const isChosen =
                answerText.trim().toLowerCase() === word.trim().toLowerCase();
              return (
                <button
                  key={`${exercise.exercise_id}-wb-${word}`}
                  type="button"
                  disabled={disabled || submitting}
                  aria-pressed={isChosen}
                  onClick={() => setAnswerText(word)}
                  className={`border-2 transition-all ${
                    isPrimary
                      ? 'min-h-[50px] px-5 py-2.5 rounded-2xl text-base font-extrabold'
                      : 'min-h-[42px] px-4 py-2 rounded-xl text-sm font-semibold'
                  } ${
                    isChosen
                      ? isPrimary
                        ? 'border-sky-600 bg-sky-600 text-white shadow-sm'
                        : 'border-[#0d3471] bg-[#0d3471] text-white'
                      : 'border-slate-200 bg-white text-slate-800 hover:border-sky-400 hover:bg-sky-50'
                  } disabled:opacity-70 disabled:cursor-not-allowed`}
                >
                  {word}
                </button>
              );
            })}
          </div>
        </div>
      )}

      {/* Controlled short text input ONLY when allow_free_typing=true (never free chat) */}
      {exercise.allow_free_typing && (
        <div className="space-y-1.5">
          <label
            htmlFor={`fill-input-${exercise.exercise_id}`}
            className="block text-xs font-bold uppercase tracking-wider text-slate-500"
          >
            Escribe la palabra o expresión (máx. 1–3 palabras)
          </label>
          <input
            id={`fill-input-${exercise.exercise_id}`}
            type="text"
            maxLength={60}
            autoComplete="off"
            spellCheck={false}
            disabled={disabled || submitting}
            value={answerText}
            onChange={(e) => setAnswerText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                handleConfirm();
              }
            }}
            placeholder="Escribe aquí..."
            className={`w-full border-2 px-4 focus:outline-none ${
              isPrimary
                ? 'min-h-[52px] rounded-2xl text-base font-bold border-sky-200 focus:border-sky-500'
                : 'min-h-[44px] rounded-xl text-sm font-medium border-slate-300 focus:border-[#0d3471]'
            } bg-white text-slate-900 disabled:bg-slate-100`}
          />
        </div>
      )}

      {!disabled && (
        <button
          type="button"
          onClick={handleConfirm}
          disabled={!canSubmit}
          className={`w-full font-bold transition-all ${
            isPrimary
              ? 'min-h-[54px] rounded-2xl text-base bg-sky-600 hover:bg-sky-700 text-white shadow-sm'
              : 'min-h-[46px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
          } disabled:opacity-40 disabled:cursor-not-allowed`}
        >
          {submitting ? 'Comprobando...' : 'Comprobar frase'}
        </button>
      )}
    </div>
  );
};
