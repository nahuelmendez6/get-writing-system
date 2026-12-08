import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Award,
  CheckCircle2,
  Clock,
  Flame,
  GraduationCap,
  Lightbulb,
  Loader2,
  RefreshCw,
  Sparkles,
  Star,
  Trophy,
} from 'lucide-react';
import { HomeworkApiError } from '../api/homeworkApi';
import {
  resolveStudentHomeworkApiClient,
  type StudentHomeworkApiClient,
} from '../api/studentHomeworkApi';
import { BucketSortCard } from '../components/player/BucketSortCard';
import { DialogueResponseCard } from '../components/player/DialogueResponseCard';
import { FillBlankBankCard } from '../components/player/FillBlankBankCard';
import { MultipleChoiceCard } from '../components/player/MultipleChoiceCard';
import { PhonicsSoundMatchCard } from '../components/player/PhonicsSoundMatchCard';
import { ShortTextClozeCard } from '../components/player/ShortTextClozeCard';
import { WordUnscrambleCard } from '../components/player/WordUnscrambleCard';
import {
  resolvePlayerTheme,
  type HomeworkAnswerResultResponse,
  type PlayerThemeMode,
  type StudentAnswerPayload,
  type StudentExercisePublic,
  type StudentHomeworkSessionResponse,
  type WeeklyDayProgress,
} from '../types/studentSession';

export const DAILY_MISSION_COMPLETE_MESSAGE =
  '¡Misión de hoy completada! Vuelve mañana para otros 10 minutos';

const WEEKDAY_SHORT_LABELS = ['L', 'M', 'X', 'J', 'V'] as const;

type PlayerStage = 'welcome' | 'playing' | 'completed';

export interface HomeworkPlayerPageProps {
  mode: 'token' | 'jwt';
  /** Optional explicit token override (useful in tests). */
  tokenOverride?: string;
  /** Optional injected API client (useful in tests). */
  apiClient?: StudentHomeworkApiClient;
  /** Optional pre-loaded session (useful for SSR/testing). */
  initialSession?: StudentHomeworkSessionResponse | null;
}

function formatRevealedAnswer(
  correctAnswer: Record<string, unknown> | null,
): string | null {
  if (!correctAnswer) {
    return null;
  }
  if (typeof correctAnswer.correct_option_text === 'string') {
    return correctAnswer.correct_option_text;
  }
  if (Array.isArray(correctAnswer.accepted_answers) && correctAnswer.accepted_answers.length > 0) {
    return String(correctAnswer.accepted_answers[0]);
  }
  if (
    Array.isArray(correctAnswer.accepted_sentences) &&
    correctAnswer.accepted_sentences.length > 0
  ) {
    return String(correctAnswer.accepted_sentences[0]);
  }
  return null;
}

const WeeklyProgressStrip: React.FC<{
  progress: WeeklyDayProgress[];
  activeDayIndex: number;
  theme: PlayerThemeMode;
}> = ({ progress, activeDayIndex, theme }) => {
  const isPrimary = theme === 'primary';
  return (
    <div
      className="grid grid-cols-5 gap-2"
      aria-label="Progreso semanal de lunes a viernes"
    >
      {progress.map((day) => {
        const label = WEEKDAY_SHORT_LABELS[day.day_index - 1] ?? `D${day.day_index}`;
        const isCompleted = day.status === 'completed';
        const isActive = day.day_index === activeDayIndex;
        const isFriday = day.day_index === 5;

        let pillClasses = 'bg-slate-100 border-slate-200 text-slate-400';
        if (isCompleted) {
          pillClasses = 'bg-emerald-500 border-emerald-500 text-white shadow-xs';
        } else if (isActive) {
          pillClasses = isPrimary
            ? 'bg-sky-100 border-sky-500 text-sky-900 ring-2 ring-sky-200'
            : 'bg-[#0d3471]/10 border-[#0d3471] text-[#0d3471]';
        }

        return (
          <div
            key={`day-${day.day_index}`}
            className={`flex flex-col items-center justify-center py-2.5 px-1 border-2 transition-all ${
              isPrimary ? 'rounded-2xl' : 'rounded-xl'
            } ${pillClasses}`}
          >
            <span className="text-xs font-extrabold uppercase">
              {label}
              {isFriday ? '★' : ''}
            </span>
            <span className="mt-1">
              {isCompleted ? (
                <CheckCircle2 className="w-4 h-4" />
              ) : isActive ? (
                <Clock className="w-4 h-4" />
              ) : (
                <span className="block w-2 h-2 rounded-full bg-current opacity-40 my-1" />
              )}
            </span>
          </div>
        );
      })}
    </div>
  );
};

export const HomeworkPlayerPage: React.FC<HomeworkPlayerPageProps> = ({
  mode,
  tokenOverride,
  apiClient: injectedClient,
  initialSession = null,
}) => {
  const params = useParams<{ token?: string }>();
  const resolvedToken = tokenOverride ?? params.token ?? '';

  const client = useMemo<StudentHomeworkApiClient>(
    () => injectedClient ?? resolveStudentHomeworkApiClient(mode, resolvedToken),
    [injectedClient, mode, resolvedToken],
  );

  const [session, setSession] = useState<StudentHomeworkSessionResponse | null>(
    initialSession,
  );
  const [loading, setLoading] = useState<boolean>(initialSession === null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [stage, setStage] = useState<PlayerStage>(() =>
    initialSession?.active_pack?.status === 'completed' ? 'completed' : 'welcome',
  );
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<HomeworkAnswerResultResponse | null>(
    null,
  );
  const [sessionStarsEarned, setSessionStarsEarned] = useState<number>(0);
  const [sessionNewBadges, setSessionNewBadges] = useState<string[]>([]);

  const exerciseStartedAtRef = useRef<number>(Date.now());

  const loadSession = useCallback(async () => {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data =
        mode === 'token'
          ? await client.getSessionByToken(resolvedToken)
          : await client.getMySession();
      setSession(data);
      setStage(
        data.active_pack?.status === 'completed' ? 'completed' : 'welcome',
      );
      setCurrentIndex(0);
      setLastResult(null);
      setSubmitError(null);
    } catch (err) {
      if (err instanceof HomeworkApiError) {
        setErrorMessage(err.message);
      } else {
        setErrorMessage(
          'No hemos podido cargar tus deberes de hoy. Inténtalo de nuevo en unos segundos.',
        );
      }
    } finally {
      setLoading(false);
    }
  }, [client, mode, resolvedToken]);

  useEffect(() => {
    if (initialSession !== null) {
      return;
    }
    void loadSession();
  }, [initialSession, loadSession]);

  const theme: PlayerThemeMode = session
    ? resolvePlayerTheme(session.age_min, session.age_max)
    : 'primary';
  const isPrimary = theme === 'primary';

  const activePack = session?.active_pack ?? null;
  const exercises = activePack?.exercises ?? [];
  const currentExercise: StudentExercisePublic | null =
    exercises[currentIndex] ?? null;

  const isExerciseLocked = Boolean(
    lastResult && (lastResult.is_correct || !lastResult.allow_retry),
  );

  const handleStartMission = () => {
    exerciseStartedAtRef.current = Date.now();
    setStage('playing');
    setCurrentIndex(0);
    setLastResult(null);
    setSubmitError(null);
  };

  const handleSubmitAnswer = async (answer: StudentAnswerPayload) => {
    if (!session || !activePack || !currentExercise || submitting) {
      return;
    }
    setSubmitting(true);
    setSubmitError(null);

    const responseTimeMs = Math.max(0, Date.now() - exerciseStartedAtRef.current);
    const payload = {
      pack_id: activePack.id,
      exercise_id: currentExercise.exercise_id,
      answer,
      response_time_ms: responseTimeMs,
    };

    try {
      const result =
        mode === 'token'
          ? await client.submitAnswerByToken(resolvedToken, payload)
          : await client.submitMyAnswer(payload);

      setLastResult(result);
      if (result.stars_earned > 0) {
        setSessionStarsEarned((prev) => prev + result.stars_earned);
      }
      if (result.newly_unlocked_badges.length > 0) {
        setSessionNewBadges((prev) => [
          ...new Set([...prev, ...result.newly_unlocked_badges]),
        ]);
      }

      setSession((prev) => {
        if (!prev) {
          return prev;
        }
        const updatedProgress = prev.weekly_progress.map((day) =>
          day.day_index === activePack.day_index
            ? {
                ...day,
                status: result.pack_status,
                completed_at: result.pack_completed
                  ? new Date().toISOString()
                  : day.completed_at,
              }
            : day,
        );
        return {
          ...prev,
          gamification: result.gamification,
          weekly_progress: updatedProgress,
          active_pack: prev.active_pack
            ? {
                ...prev.active_pack,
                status: result.pack_status,
              }
            : null,
        };
      });
    } catch (err) {
      if (err instanceof HomeworkApiError) {
        setSubmitError(err.message);
      } else {
        setSubmitError(
          'No se pudo comprobar tu respuesta ahora mismo. Inténtalo otra vez.',
        );
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleNextExercise = () => {
    const isLast = currentIndex + 1 >= exercises.length;
    if (isLast || lastResult?.pack_completed) {
      setStage('completed');
      setLastResult(null);
      return;
    }
    setCurrentIndex((prev) => prev + 1);
    setLastResult(null);
    setSubmitError(null);
    exerciseStartedAtRef.current = Date.now();
  };

  const renderExerciseCard = (exercise: StudentExercisePublic) => {
    const sharedProps = {
      theme,
      disabled: isExerciseLocked,
      submitting,
      result: lastResult,
      onSubmit: (ans: StudentAnswerPayload) => {
        void handleSubmitAnswer(ans);
      },
    };

    switch (exercise.archetype) {
      case 'multiple_choice':
        return <MultipleChoiceCard exercise={exercise} {...sharedProps} />;
      case 'dialogue_response':
        return <DialogueResponseCard exercise={exercise} {...sharedProps} />;
      case 'fill_blank_bank':
        return <FillBlankBankCard exercise={exercise} {...sharedProps} />;
      case 'word_unscramble':
        return <WordUnscrambleCard exercise={exercise} {...sharedProps} />;
      case 'bucket_sort':
        return <BucketSortCard exercise={exercise} {...sharedProps} />;
      case 'short_text_cloze':
        return <ShortTextClozeCard exercise={exercise} {...sharedProps} />;
      case 'phonics_sound_match':
        return <PhonicsSoundMatchCard exercise={exercise} {...sharedProps} />;
      default: {
        const _exhaustive: never = exercise;
        return _exhaustive;
      }
    }
  };

  const outerBg = isPrimary
    ? 'min-h-screen bg-gradient-to-b from-sky-50 via-white to-amber-50/50'
    : 'min-h-screen bg-slate-50';

  const containerPadding =
    mode === 'token'
      ? 'max-w-2xl mx-auto px-4 sm:px-6 py-5 sm:py-8'
      : 'max-w-2xl mx-auto px-2 sm:px-4 py-4 sm:py-6';

  return (
    <div className={mode === 'token' ? outerBg : 'w-full'} data-player-theme={theme}>
      <div className={containerPadding}>
        {/* Minimal safe header for public /hw/:token view */}
        {mode === 'token' && (
          <header className="flex items-center justify-between mb-5">
            <div className="flex items-center gap-2.5">
              <div
                className={`w-10 h-10 flex items-center justify-center text-white shadow-xs ${
                  isPrimary
                    ? 'rounded-2xl bg-sky-600'
                    : 'rounded-xl bg-[#0d3471]'
                }`}
              >
                <GraduationCap className="w-5 h-5" />
              </div>
              <div>
                <p className="text-sm font-extrabold text-slate-900 leading-tight">
                  Get Idiomas
                </p>
                <p className="text-[11px] font-semibold text-slate-500">
                  {session ? session.course_name : 'Deberes Inteligentes'}
                </p>
              </div>
            </div>

            {session && (
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 text-xs font-extrabold">
                  <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
                  {session.gamification.total_stars}
                </span>
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-orange-100 text-orange-900 text-xs font-extrabold">
                  <Flame className="w-3.5 h-3.5 text-orange-500" />
                  {session.gamification.current_streak}
                </span>
              </div>
            )}
          </header>
        )}

        {/* DEV preview banner (never shown in production) */}
        {client.mode === 'dev_preview' && (
          <div className="mb-4 px-3.5 py-2 rounded-xl bg-indigo-50 border border-indigo-200 text-xs font-semibold text-indigo-800 flex items-center justify-between gap-2">
            <span>Modo Preview local (datos de demostración GET 3)</span>
            <span className="uppercase tracking-wider text-[10px] font-extrabold px-2 py-0.5 rounded-full bg-indigo-200/70">
              DEV
            </span>
          </div>
        )}

        {/* Loading state */}
        {loading && (
          <div className="bg-white border border-slate-200 rounded-3xl p-8 text-center shadow-xs">
            <Loader2 className="w-10 h-10 text-sky-600 animate-spin mx-auto mb-3" />
            <p className="text-base font-bold text-slate-800">
              Preparando tus deberes de hoy...
            </p>
            <p className="text-xs text-slate-500 mt-1">Solo tardará un momento.</p>
          </div>
        )}

        {/* Error state */}
        {!loading && errorMessage && (
          <div className="bg-white border-2 border-rose-200 rounded-3xl p-6 sm:p-8 text-center shadow-xs space-y-4">
            <AlertCircle className="w-12 h-12 text-rose-500 mx-auto" />
            <div className="space-y-1">
              <h1 className="text-lg font-extrabold text-slate-900">
                No pudimos abrir tus deberes
              </h1>
              <p className="text-sm text-slate-600">{errorMessage}</p>
            </div>
            <button
              type="button"
              onClick={() => void loadSession()}
              className="inline-flex items-center gap-2 px-5 py-3 rounded-2xl bg-slate-900 text-white text-sm font-bold hover:bg-slate-800"
            >
              <RefreshCw className="w-4 h-4" />
              Intentar de nuevo
            </button>
          </div>
        )}

        {/* Pending / unavailable pack fallback state */}
        {!loading &&
          !errorMessage &&
          session &&
          (!activePack ||
            activePack.status === 'pending' ||
            activePack.status === 'failed' ||
            (activePack.status !== 'completed' && exercises.length === 0)) && (
            <div className="bg-white border-2 border-sky-200 rounded-3xl p-6 sm:p-8 text-center shadow-xs space-y-4">
              <Sparkles className="w-12 h-12 text-sky-500 mx-auto" />
              <div className="space-y-1.5">
                <h1 className="text-xl font-extrabold text-slate-900">
                  ¡Hola, {session.student_first_name}!
                </h1>
                <p className="text-sm text-slate-600">
                  Estamos terminando de preparar tus ejercicios de hoy. Pulsa el
                  botón en unos segundos para empezar.
                </p>
              </div>
              <WeeklyProgressStrip
                progress={session.weekly_progress}
                activeDayIndex={session.active_day_index}
                theme={theme}
              />
              <button
                type="button"
                onClick={() => void loadSession()}
                className="inline-flex items-center gap-2 px-5 py-3 rounded-2xl bg-sky-600 text-white text-sm font-bold hover:bg-sky-700"
              >
                <RefreshCw className="w-4 h-4" />
                Comprobar de nuevo
              </button>
            </div>
          )}

        {/* Welcome screen */}
        {!loading &&
          !errorMessage &&
          session &&
          activePack &&
          exercises.length > 0 &&
          stage === 'welcome' && (
            <section
              className={`bg-white border-2 p-6 sm:p-8 shadow-sm space-y-6 ${
                isPrimary
                  ? 'rounded-3xl border-sky-200'
                  : 'rounded-2xl border-slate-200'
              }`}
            >
              <div className="space-y-2 text-center">
                <span
                  className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-extrabold ${
                    isPrimary
                      ? 'bg-sky-100 text-sky-800'
                      : 'bg-[#0d3471]/10 text-[#0d3471]'
                  }`}
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {activePack.pack_type === 'friday_quiz'
                    ? 'Mini-Quiz del viernes'
                    : `Día ${activePack.day_index} de 5 · ${activePack.estimated_minutes} min`}
                </span>
                <h1
                  className={
                    isPrimary
                      ? 'text-2xl sm:text-3xl font-black text-slate-900'
                      : 'text-xl sm:text-2xl font-bold text-slate-900'
                  }
                >
                  ¡Hola, {session.student_first_name}!
                </h1>
                <p className="text-sm sm:text-base text-slate-600">
                  {activePack.pack_title || 'Tu práctica diaria de inglés está lista.'}
                </p>
              </div>

              {/* Streak & stars summary cards */}
              <div className="grid grid-cols-2 gap-3">
                <div
                  className={`p-4 border text-center ${
                    isPrimary
                      ? 'rounded-2xl bg-orange-50/80 border-orange-200'
                      : 'rounded-xl bg-slate-50 border-slate-200'
                  }`}
                >
                  <div className="inline-flex items-center justify-center gap-1.5 text-orange-600 font-black text-2xl">
                    <Flame className="w-6 h-6" />
                    <span>{session.gamification.current_streak}</span>
                  </div>
                  <p className="text-xs font-bold text-slate-600 mt-0.5">
                    Racha actual
                  </p>
                </div>
                <div
                  className={`p-4 border text-center ${
                    isPrimary
                      ? 'rounded-2xl bg-amber-50/80 border-amber-200'
                      : 'rounded-xl bg-slate-50 border-slate-200'
                  }`}
                >
                  <div className="inline-flex items-center justify-center gap-1.5 text-amber-600 font-black text-2xl">
                    <Star className="w-6 h-6 fill-amber-400" />
                    <span>{session.gamification.total_stars}</span>
                  </div>
                  <p className="text-xs font-bold text-slate-600 mt-0.5">
                    Estrellas totales
                  </p>
                </div>
              </div>

              {/* Weekly L-V progress */}
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500 text-center">
                  Tu semana (Lunes – Viernes)
                </p>
                <WeeklyProgressStrip
                  progress={session.weekly_progress}
                  activeDayIndex={session.active_day_index}
                  theme={theme}
                />
              </div>

              {/* Primary CTA button */}
              <button
                type="button"
                onClick={handleStartMission}
                className={`w-full flex items-center justify-center gap-2 font-extrabold transition-all shadow-sm ${
                  isPrimary
                    ? 'min-h-[60px] rounded-2xl text-lg bg-sky-600 hover:bg-sky-700 text-white'
                    : 'min-h-[50px] rounded-xl text-base bg-[#0d3471] hover:bg-[#092654] text-white'
                }`}
              >
                <span>
                  Empezar mis {session.session_minutes_target} minutos de hoy
                </span>
                <ArrowRight className="w-5 h-5" />
              </button>
            </section>
          )}

        {/* Active interactive exercise player */}
        {!loading &&
          !errorMessage &&
          session &&
          activePack &&
          currentExercise &&
          stage === 'playing' && (
            <section className="space-y-4">
              {/* Top progress bar */}
              <div
                className={`bg-white border p-3.5 sm:p-4 shadow-2xs ${
                  isPrimary
                    ? 'rounded-2xl border-sky-200'
                    : 'rounded-xl border-slate-200'
                }`}
              >
                <div className="flex items-center justify-between text-xs font-extrabold text-slate-700 mb-2">
                  <span>
                    Ejercicio {currentIndex + 1} / {exercises.length}
                  </span>
                  <div className="flex items-center gap-3">
                    <span className="inline-flex items-center gap-1 text-amber-700">
                      <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-500" />
                      {session.gamification.total_stars}
                    </span>
                    <span className="inline-flex items-center gap-1 text-orange-700">
                      <Flame className="w-3.5 h-3.5 text-orange-500" />
                      {session.gamification.current_streak}
                    </span>
                  </div>
                </div>
                <div className="w-full h-3 bg-slate-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full transition-all duration-300 rounded-full ${
                      isPrimary ? 'bg-sky-500' : 'bg-[#0d3471]'
                    }`}
                    style={{
                      width: `${Math.round(
                        ((currentIndex + (isExerciseLocked ? 1 : 0)) /
                          exercises.length) *
                          100,
                      )}%`,
                    }}
                  />
                </div>
              </div>

              {/* Exercise card */}
              <div
                className={`bg-white border-2 p-5 sm:p-7 shadow-sm ${
                  isPrimary
                    ? 'rounded-3xl border-sky-100'
                    : 'rounded-2xl border-slate-200'
                }`}
              >
                {renderExerciseCard(currentExercise)}

                {/* Submission error */}
                {submitError && (
                  <div className="mt-4 p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-sm font-semibold text-rose-800 flex items-start gap-2">
                    <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5 text-rose-500" />
                    <span>{submitError}</span>
                  </div>
                )}

                {/* Attempt 1 gentle hint (allow_retry = true) */}
                {lastResult && !lastResult.is_correct && lastResult.allow_retry && (
                  <div
                    role="status"
                    className="mt-5 p-4 rounded-2xl bg-amber-50 border-2 border-amber-300 text-amber-950 space-y-1.5"
                  >
                    <div className="flex items-center gap-2 font-extrabold text-sm text-amber-900">
                      <Lightbulb className="w-5 h-5 text-amber-500 flex-shrink-0" />
                      <span>{lastResult.feedback_message}</span>
                    </div>
                    {lastResult.hint && (
                      <p className="text-sm font-semibold text-amber-900 pl-7">
                        Pista: {lastResult.hint}
                      </p>
                    )}
                  </div>
                )}

                {/* Finalized feedback banner (correct or attempt 2 complete) */}
                {lastResult && isExerciseLocked && (
                  <div
                    role="status"
                    className={`mt-5 p-4 sm:p-5 rounded-2xl border-2 space-y-3 ${
                      lastResult.is_correct
                        ? 'bg-emerald-50 border-emerald-300 text-emerald-950'
                        : 'bg-sky-50 border-sky-300 text-sky-950'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-start gap-2.5">
                        <CheckCircle2
                          className={`w-6 h-6 flex-shrink-0 mt-0.5 ${
                            lastResult.is_correct
                              ? 'text-emerald-600'
                              : 'text-sky-600'
                          }`}
                        />
                        <div className="space-y-1">
                          <p className="font-extrabold text-base">
                            {lastResult.feedback_message}
                          </p>
                          {!lastResult.is_correct &&
                            formatRevealedAnswer(lastResult.correct_answer) && (
                              <p className="text-sm font-bold text-emerald-800">
                                Respuesta correcta:{' '}
                                {formatRevealedAnswer(lastResult.correct_answer)}
                              </p>
                            )}
                        </div>
                      </div>

                      {lastResult.stars_earned > 0 && (
                        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-100 text-amber-900 text-xs font-extrabold flex-shrink-0">
                          <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
                          +{lastResult.stars_earned}
                        </span>
                      )}
                    </div>

                    {lastResult.newly_unlocked_badges.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {lastResult.newly_unlocked_badges.map((badge) => (
                          <span
                            key={`unlocked-${badge}`}
                            className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-amber-200/80 text-amber-950 text-xs font-extrabold"
                          >
                            <Award className="w-3.5 h-3.5" />
                            ¡Insignia nueva: {badge}!
                          </span>
                        ))}
                      </div>
                    )}

                    <button
                      type="button"
                      onClick={handleNextExercise}
                      className={`w-full flex items-center justify-center gap-2 font-extrabold transition-all ${
                        isPrimary
                          ? 'min-h-[52px] rounded-2xl text-base bg-emerald-600 hover:bg-emerald-700 text-white'
                          : 'min-h-[44px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
                      }`}
                    >
                      <span>
                        {currentIndex + 1 >= exercises.length ||
                        lastResult.pack_completed
                          ? 'Ver mi recompensa'
                          : 'Siguiente ejercicio'}
                      </span>
                      <ArrowRight className="w-5 h-5" />
                    </button>
                  </div>
                )}
              </div>
            </section>
          )}

        {/* Daily mission completed screen */}
        {!loading && !errorMessage && session && stage === 'completed' && (
          <section
            className={`bg-white border-2 p-6 sm:p-8 shadow-sm text-center space-y-6 ${
              isPrimary
                ? 'rounded-3xl border-emerald-200'
                : 'rounded-2xl border-slate-200'
            }`}
          >
            <div className="w-16 h-16 rounded-3xl bg-amber-100 text-amber-600 flex items-center justify-center mx-auto shadow-xs">
              <Trophy className="w-9 h-9" />
            </div>

            <div className="space-y-2">
              <h1
                className={
                  isPrimary
                    ? 'text-2xl sm:text-3xl font-black text-slate-900'
                    : 'text-xl sm:text-2xl font-bold text-slate-900'
                }
              >
                ¡Genial, {session.student_first_name}!
              </h1>
              <p className="text-base sm:text-lg font-bold text-emerald-800">
                {DAILY_MISSION_COMPLETE_MESSAGE}
              </p>
            </div>

            <div className="grid grid-cols-3 gap-2.5">
              <div className="p-3.5 rounded-2xl bg-amber-50 border border-amber-200">
                <p className="text-xl font-black text-amber-700">
                  +{sessionStarsEarned}
                </p>
                <p className="text-[11px] font-bold text-slate-600">
                  Estrellas hoy
                </p>
              </div>
              <div className="p-3.5 rounded-2xl bg-sky-50 border border-sky-200">
                <p className="text-xl font-black text-sky-700">
                  {session.gamification.total_stars}
                </p>
                <p className="text-[11px] font-bold text-slate-600">
                  Estrellas totales
                </p>
              </div>
              <div className="p-3.5 rounded-2xl bg-orange-50 border border-orange-200">
                <p className="text-xl font-black text-orange-700">
                  {session.gamification.current_streak}
                </p>
                <p className="text-[11px] font-bold text-slate-600">Racha</p>
              </div>
            </div>

            {(sessionNewBadges.length > 0 ||
              session.gamification.badges.length > 0) && (
              <div className="space-y-2">
                <p className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Tus insignias de constancia
                </p>
                <div className="flex flex-wrap justify-center gap-2">
                  {session.gamification.badges.map((badge) => {
                    const isNew = sessionNewBadges.includes(badge);
                    return (
                      <span
                        key={`badge-${badge}`}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-extrabold ${
                          isNew
                            ? 'bg-amber-200 text-amber-950 ring-2 ring-amber-300'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        <Award className="w-3.5 h-3.5" />
                        {badge}
                      </span>
                    );
                  })}
                </div>
              </div>
            )}

            <WeeklyProgressStrip
              progress={session.weekly_progress}
              activeDayIndex={session.active_day_index}
              theme={theme}
            />
          </section>
        )}
      </div>
    </div>
  );
};
