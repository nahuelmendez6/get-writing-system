import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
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
  HttpStudentHomeworkApiClient,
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

/**
 * Temporary feature flag enabling students to select and complete exercises
 * from previous days of the current week (day_index <= todayDayIndex).
 * Set VITE_ALLOW_PREVIOUS_DAYS_PRACTICE=false (or change fallback to false) to disable.
 */
export function isPreviousDaysPracticeEnabled(): boolean {
  const env = (import.meta as ImportMeta & {
    env?: Record<string, string | boolean | undefined>;
  }).env;
  const raw = env?.VITE_ALLOW_PREVIOUS_DAYS_PRACTICE;
  if (raw === false || raw === 'false' || raw === '0') {
    return false;
  }
  return true;
}

const WEEKDAY_SHORT_LABELS = ['L', 'M', 'X', 'J', 'V'] as const;
const WEEKDAY_FULL_LABELS = [
  'Lunes',
  'Martes',
  'Miércoles',
  'Jueves',
  'Viernes',
] as const;

type PlayerStage = 'welcome' | 'playing' | 'review' | 'completed';

interface MissedReviewItem {
  exercise: StudentExercisePublic;
  correctAnswerLabel: string | null;
  explanation: string | null;
}

export interface HomeworkPlayerPageProps {
  mode: 'token' | 'jwt' | 'parent';
  /** Optional explicit token override (useful in tests). */
  tokenOverride?: string;
  /** Optional explicit studentId override for parent mode. */
  studentIdOverride?: string;
  /** Optional injected API client (useful in tests). */
  apiClient?: StudentHomeworkApiClient;
  /** Optional pre-loaded session (useful for SSR/testing). */
  initialSession?: StudentHomeworkSessionResponse | null;
  /** Temporary override for allowing students to practice previous days. */
  allowPreviousDays?: boolean;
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
  todayDayIndex: number;
  theme: PlayerThemeMode;
  allowPreviousDays: boolean;
  disabled?: boolean;
  onSelectDay?: (dayIndex: number) => void;
}> = ({
  progress,
  activeDayIndex,
  todayDayIndex,
  theme,
  allowPreviousDays,
  disabled = false,
  onSelectDay,
}) => {
  const isPrimary = theme === 'primary';
  return (
    <div
      className="grid grid-cols-5 gap-2"
      aria-label="Progreso semanal de lunes a viernes"
    >
      {progress.map((day) => {
        const label =
          WEEKDAY_SHORT_LABELS[day.day_index - 1] ?? `D${day.day_index}`;
        const fullName =
          WEEKDAY_FULL_LABELS[day.day_index - 1] ?? `Día ${day.day_index}`;
        const isCompleted = day.status === 'completed';
        const isUnpublished = day.status === 'not_published';
        const isActive = day.day_index === activeDayIndex;
        const isToday = day.day_index === todayDayIndex;
        const isPast = day.day_index < todayDayIndex;
        const isFuture = day.day_index > todayDayIndex;
        const isFriday = day.day_index === 5;
        const isSelectable =
          allowPreviousDays &&
          !isFuture &&
          !isUnpublished &&
          Boolean(onSelectDay);

        let pillClasses = 'bg-slate-100 border-slate-200 text-slate-400';
        if (isCompleted && isActive) {
          pillClasses =
            'bg-emerald-600 border-emerald-700 text-white ring-2 ring-emerald-200 shadow-xs';
        } else if (isCompleted) {
          pillClasses = isSelectable
            ? 'bg-emerald-500 border-emerald-500 text-white shadow-xs hover:bg-emerald-600'
            : 'bg-emerald-500 border-emerald-500 text-white shadow-xs';
        } else if (isActive) {
          pillClasses = isPrimary
            ? 'bg-sky-100 border-sky-500 text-sky-900 ring-2 ring-sky-200'
            : 'bg-[#0d3471]/10 border-[#0d3471] text-[#0d3471] ring-2 ring-[#0d3471]/20';
        } else if (isSelectable && isPast) {
          pillClasses =
            'bg-amber-50 border-amber-300 text-amber-900 hover:bg-amber-100 hover:border-amber-400';
        } else if (isSelectable && isToday) {
          pillClasses =
            'bg-sky-50 border-sky-300 text-sky-900 hover:bg-sky-100 hover:border-sky-400';
        }

        const content = (
          <>
            <span className="text-xs font-extrabold uppercase">
              {label}
              {isFriday ? '★' : ''}
            </span>
            <span className="mt-1 flex flex-col items-center">
              {isCompleted ? (
                <CheckCircle2 className="w-4 h-4" />
              ) : isActive ? (
                <Clock className="w-4 h-4" />
              ) : isSelectable && isPast ? (
                <span className="text-[10px] font-extrabold leading-none py-0.5">
                  Hacer
                </span>
              ) : isSelectable && isToday ? (
                <span className="text-[10px] font-extrabold leading-none py-0.5">
                  Hoy
                </span>
              ) : (
                <span className="block w-2 h-2 rounded-full bg-current opacity-40 my-1" />
              )}
            </span>
          </>
        );

        const baseClasses = `flex flex-col items-center justify-center py-2.5 px-1 border-2 transition-all ${
          isPrimary ? 'rounded-2xl' : 'rounded-xl'
        } ${pillClasses}`;

        if (isSelectable) {
          const statusDesc = isCompleted
            ? 'completado'
            : isToday
              ? 'hoy'
              : 'pendiente, pulsar para hacer';
          return (
            <button
              key={`day-${day.day_index}`}
              type="button"
              disabled={disabled}
              aria-pressed={isActive}
              aria-label={`${fullName} (${statusDesc})`}
              onClick={() => onSelectDay?.(day.day_index)}
              className={`${baseClasses} cursor-pointer disabled:opacity-60 disabled:cursor-wait`}
            >
              {content}
            </button>
          );
        }

        return (
          <div key={`day-${day.day_index}`} className={baseClasses}>
            {content}
          </div>
        );
      })}
    </div>
  );
};

export const HomeworkPlayerPage: React.FC<HomeworkPlayerPageProps> = ({
  mode,
  tokenOverride,
  studentIdOverride,
  apiClient: injectedClient,
  initialSession = null,
  allowPreviousDays = isPreviousDaysPracticeEnabled(),
}) => {
  const params = useParams<{ token?: string; studentId?: string }>();
  const resolvedToken = tokenOverride ?? params.token ?? '';
  const resolvedStudentId = studentIdOverride ?? params.studentId ?? '';

  const client = useMemo<StudentHomeworkApiClient>(
    () => injectedClient ?? new HttpStudentHomeworkApiClient(),
    [injectedClient],
  );

  const [session, setSession] = useState<StudentHomeworkSessionResponse | null>(
    initialSession,
  );
  const [todayDayIndex, setTodayDayIndex] = useState<number>(
    () => initialSession?.active_day_index ?? 1,
  );
  const [requestedDayIndex, setRequestedDayIndex] = useState<number | undefined>(
    undefined,
  );
  const [selectedPackId, setSelectedPackId] = useState<string | null>(null);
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
  const [hintAcknowledged, setHintAcknowledged] = useState<boolean>(true);
  const [missedReviewQueue, setMissedReviewQueue] = useState<MissedReviewItem[]>(
    [],
  );
  const [reviewIndex, setReviewIndex] = useState<number>(0);
  const [reviewConfirmed, setReviewConfirmed] = useState<boolean>(false);
  const [sessionStarsEarned, setSessionStarsEarned] = useState<number>(0);
  const [sessionNewBadges, setSessionNewBadges] = useState<string[]>([]);

  const exerciseStartedAtRef = useRef<number>(Date.now());

  const loadSession = useCallback(
    async (dayIndex?: number) => {
      setLoading(true);
      setErrorMessage(null);
      try {
        const data =
          mode === 'token'
            ? await client.getSessionByToken(resolvedToken, dayIndex)
            : mode === 'parent' && client.getParentChildSession
              ? await client.getParentChildSession(resolvedStudentId, dayIndex)
              : await client.getMySession(dayIndex);
        setSession(data);
        if (dayIndex === undefined) {
          setTodayDayIndex(data.active_day_index);
        }
        setSelectedPackId(null);
        setStage(
          data.active_pack?.status === 'completed' ? 'completed' : 'welcome',
        );
        setCurrentIndex(0);
        setLastResult(null);
        setHintAcknowledged(true);
        setMissedReviewQueue([]);
        setReviewIndex(0);
        setReviewConfirmed(false);
        setSessionStarsEarned(0);
        setSessionNewBadges([]);
        setSubmitError(null);
      } catch (err) {
        if (err instanceof HomeworkApiError) {
          setErrorMessage(err.message);
        } else {
          setErrorMessage(
            'No hemos podido cargar tus deberes. Inténtalo de nuevo en unos segundos.',
          );
        }
      } finally {
        setLoading(false);
      }
    },
    [client, mode, resolvedStudentId, resolvedToken],
  );

  const handleSelectDay = useCallback(
    (dayIndex: number) => {
      if (!allowPreviousDays || dayIndex > todayDayIndex || loading) {
        return;
      }
      if (dayIndex === session?.active_day_index && selectedPackId === null) {
        return;
      }
      setRequestedDayIndex(dayIndex);
      void loadSession(dayIndex);
    },
    [
      allowPreviousDays,
      loadSession,
      loading,
      selectedPackId,
      session?.active_day_index,
      todayDayIndex,
    ],
  );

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

  const availablePacks = useMemo(() => {
    if (!session) return [];
    const list = [];
    if (session.active_pack) list.push(session.active_pack);
    for (const rp of session.reinforcement_packs ?? []) {
      if (!list.some((p) => p.id === rp.id)) {
        list.push(rp);
      }
    }
    for (const sp of session.seasonal_packs ?? []) {
      if (!list.some((p) => p.id === sp.id)) {
        list.push(sp);
      }
    }
    return list;
  }, [session]);

  const activePack =
    (selectedPackId
      ? availablePacks.find((p) => p.id === selectedPackId)
      : null) ??
    session?.active_pack ??
    null;
  const isWeeklyPack = Boolean(
    activePack &&
      (activePack.pack_type === 'daily' ||
        activePack.pack_type === 'friday_quiz'),
  );
  const isViewingPreviousDay = Boolean(
    allowPreviousDays &&
      session &&
      isWeeklyPack &&
      session.active_day_index < todayDayIndex,
  );
  const activeDayName =
    WEEKDAY_FULL_LABELS[(session?.active_day_index ?? 1) - 1] ?? 'Hoy';
  const pendingPreviousDaysCount = useMemo(
    () =>
      (session?.weekly_progress ?? []).filter(
        (day) =>
          day.day_index < todayDayIndex &&
          day.status !== 'completed' &&
          day.status !== 'not_published',
      ).length,
    [session?.weekly_progress, todayDayIndex],
  );
  const exercises = activePack?.exercises ?? [];
  const currentExercise: StudentExercisePublic | null =
    exercises[currentIndex] ?? null;

  const isExerciseLocked = Boolean(
    (lastResult && (lastResult.is_correct || !lastResult.allow_retry)) ||
      (lastResult && !lastResult.is_correct && lastResult.allow_retry && !hintAcknowledged),
  );

  const handleStartMission = () => {
    exerciseStartedAtRef.current = Date.now();
    setStage('playing');
    setCurrentIndex(0);
    setLastResult(null);
    setHintAcknowledged(true);
    setMissedReviewQueue([]);
    setReviewIndex(0);
    setReviewConfirmed(false);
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
          : mode === 'parent' && client.submitParentChildAnswer
            ? await client.submitParentChildAnswer(resolvedStudentId, payload)
            : await client.submitMyAnswer(payload);

      setLastResult(result);
      if (!result.is_correct && result.allow_retry) {
        // Require student to acknowledge the hint before attempting again (anti-inertia)
        setHintAcknowledged(false);
      } else {
        setHintAcknowledged(true);
      }
      if (!result.is_correct && !result.allow_retry) {
        // Queue missed exercise for end-of-session comprehension check
        setMissedReviewQueue((prev) =>
          prev.some((m) => m.exercise.exercise_id === currentExercise.exercise_id)
            ? prev
            : [
                ...prev,
                {
                  exercise: currentExercise,
                  correctAnswerLabel: formatRevealedAnswer(result.correct_answer),
                  explanation: result.explanation ?? null,
                },
              ],
        );
      }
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
        const shouldUpdateWeekly =
          activePack.pack_type === 'daily' ||
          activePack.pack_type === 'friday_quiz';
        const updatedProgress = shouldUpdateWeekly
          ? prev.weekly_progress.map((day) =>
              day.day_index === activePack.day_index
                ? {
                    ...day,
                    status: result.pack_status,
                    completed_at: result.pack_completed
                      ? new Date().toISOString()
                      : day.completed_at,
                  }
                : day,
            )
          : prev.weekly_progress;
        return {
          ...prev,
          gamification: result.gamification,
          weekly_progress: updatedProgress,
          active_pack:
            prev.active_pack && prev.active_pack.id === activePack.id
              ? {
                  ...prev.active_pack,
                  status: result.pack_status,
                }
              : prev.active_pack,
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
      if (missedReviewQueue.length > 0) {
        setStage('review');
        setReviewIndex(0);
        setReviewConfirmed(false);
        setLastResult(null);
        return;
      }
      setStage('completed');
      setLastResult(null);
      return;
    }
    setCurrentIndex((prev) => prev + 1);
    setLastResult(null);
    setHintAcknowledged(true);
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
    ? 'min-h-screen bg-gradient-to-b from-sky-100/70 via-[#edf2f7] to-amber-50/60'
    : 'min-h-screen bg-[#e8eef6]';

  const containerPadding =
    mode === 'token'
      ? 'max-w-2xl mx-auto px-4 sm:px-6 py-5 sm:py-8'
      : 'max-w-2xl mx-auto px-2 sm:px-4 py-4 sm:py-6';

  return (
    <div className={mode === 'token' ? outerBg : 'w-full'} data-player-theme={theme}>
      <div className={containerPadding}>
        {/* Back bar for Parent Portal guided homework mode */}
        {mode === 'parent' && (
          <div className="mb-4 flex items-center justify-between bg-emerald-50 border border-emerald-200 rounded-2xl px-4 py-2.5">
            <Link
              to="/parent"
              className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-900 hover:text-emerald-700"
            >
              <ArrowLeft className="w-4 h-4" />
              Volver al Área de Familias
            </Link>
            <span className="text-[11px] font-semibold text-emerald-700">
              Modo práctica acompañado
            </span>
          </div>
        )}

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
                  {session ? session.course_name : 'Get 10'}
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

        {/* Mission switcher when student has extra reinforcement / seasonal packs */}
        {!loading && !errorMessage && session && availablePacks.length > 1 && (
          <div className="mb-4 flex flex-wrap items-center gap-2">
            {availablePacks.map((pack) => {
              const isSelected = activePack?.id === pack.id;
              const isReinf = pack.pack_type === 'reinforcement';
              return (
                <button
                  key={pack.id}
                  type="button"
                  onClick={() => {
                    setSelectedPackId(pack.id);
                    setStage(pack.status === 'completed' ? 'completed' : 'welcome');
                    setCurrentIndex(0);
                    setLastResult(null);
                    setHintAcknowledged(true);
                    setMissedReviewQueue([]);
                  }}
                  className={`px-3.5 py-2 rounded-xl text-xs font-extrabold border-2 transition-all cursor-pointer ${
                    isSelected
                      ? isReinf
                        ? 'bg-indigo-600 border-indigo-600 text-white shadow-xs'
                        : 'bg-[#0d3471] border-[#0d3471] text-white shadow-xs'
                      : isReinf
                        ? 'bg-indigo-50 border-indigo-200 text-indigo-900 hover:bg-indigo-100'
                        : 'bg-white border-slate-200 text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  {isReinf
                    ? `🎯 Refuerzo: ${pack.pack_title}`
                    : pack.pack_type === 'summer_review'
                      ? `☀️ Summer: ${pack.pack_title}`
                      : pack.pack_type === 'festivity'
                        ? `🎉 Especial: ${pack.pack_title}`
                        : pack.pack_type === 'friday_quiz'
                          ? '★ Mini-Quiz del viernes'
                          : '📚 Práctica semanal'}
                </button>
              );
            })}
          </div>
        )}

        {/* Loading state */}
        {loading && (
          <div className="bg-white border border-slate-200 rounded-3xl p-8 text-center shadow-xs">
            <Loader2 className="w-10 h-10 text-sky-600 animate-spin mx-auto mb-3" />
            <p className="text-base font-bold text-slate-800">
              {requestedDayIndex !== undefined &&
              requestedDayIndex < todayDayIndex
                ? `Preparando tus deberes del ${WEEKDAY_FULL_LABELS[requestedDayIndex - 1] ?? `día ${requestedDayIndex}`}...`
                : 'Preparando tus deberes de hoy...'}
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
              onClick={() => void loadSession(requestedDayIndex)}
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
                  Estamos terminando de preparar tus ejercicios{' '}
                  {isViewingPreviousDay ? `del ${activeDayName}` : 'de hoy'}.
                  Pulsa el botón en unos segundos para empezar.
                </p>
              </div>
              <WeeklyProgressStrip
                progress={session.weekly_progress}
                activeDayIndex={session.active_day_index}
                todayDayIndex={todayDayIndex}
                theme={theme}
                allowPreviousDays={allowPreviousDays}
                disabled={loading}
                onSelectDay={handleSelectDay}
              />
              <button
                type="button"
                onClick={() => void loadSession(requestedDayIndex)}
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
              className={`bg-white border-2 p-6 sm:p-8 shadow-card space-y-6 ${
                isPrimary
                  ? 'rounded-3xl border-sky-200'
                  : 'rounded-2xl border-slate-200/90 border-t-4 border-t-[#0d3471]'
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
                    : activePack.pack_type === 'reinforcement'
                      ? `🎯 Refuerzo de tu profe · ${activePack.estimated_minutes} min`
                      : activePack.pack_type === 'summer_review'
                        ? `☀️ Misión de Summer ${activePack.day_index} · ${activePack.estimated_minutes} min`
                        : activePack.pack_type === 'festivity'
                          ? `🎉 Actividad especial · ${activePack.estimated_minutes} min`
                          : isViewingPreviousDay
                            ? `Día anterior · ${activeDayName} · ${activePack.estimated_minutes} min`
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
                {activePack.teacher_note && (
                  <p className="mt-2 inline-block px-4 py-2 rounded-2xl bg-indigo-50 border border-indigo-200 text-xs sm:text-sm font-semibold text-indigo-900">
                    Nota de tu profe: “{activePack.teacher_note}”
                  </p>
                )}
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
                {allowPreviousDays && todayDayIndex > 1 && (
                  <p className="text-[11px] font-medium text-slate-500 text-center">
                    Pulsa un día anterior para hacer ejercicios pendientes.
                  </p>
                )}
                <WeeklyProgressStrip
                  progress={session.weekly_progress}
                  activeDayIndex={session.active_day_index}
                  todayDayIndex={todayDayIndex}
                  theme={theme}
                  allowPreviousDays={allowPreviousDays}
                  disabled={loading}
                  onSelectDay={handleSelectDay}
                />
              </div>

              {/* Primary CTA button */}
              <button
                type="button"
                onClick={handleStartMission}
                className={`w-full flex items-center justify-center gap-2 font-extrabold transition-all shadow-sm cursor-pointer ${
                  isPrimary
                    ? 'min-h-[60px] rounded-2xl text-lg bg-sky-600 hover:bg-sky-700 text-white'
                    : 'min-h-[50px] rounded-xl text-base bg-[#0d3471] hover:bg-[#092654] text-white'
                }`}
              >
                <span>
                  {isViewingPreviousDay
                    ? `Empezar ejercicios del ${activeDayName}`
                    : `Empezar mis ${session.session_minutes_target} minutos de hoy`}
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
                  <div className="flex items-center gap-2.5">
                    {allowPreviousDays &&
                      todayDayIndex > 1 &&
                      isWeeklyPack &&
                      currentIndex === 0 &&
                      !lastResult && (
                        <button
                          type="button"
                          onClick={() => setStage('welcome')}
                          className="inline-flex items-center gap-1 text-[11px] font-bold text-[#0d3471] hover:underline cursor-pointer"
                        >
                          <ArrowLeft className="w-3.5 h-3.5" />
                          Cambiar día
                        </button>
                      )}
                    <span>
                      {isViewingPreviousDay ? `${activeDayName} · ` : ''}
                      Ejercicio {currentIndex + 1} / {exercises.length}
                    </span>
                  </div>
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
                {currentExercise.instruction_es && (
                  <div className="mb-4 px-3.5 py-2 rounded-xl bg-sky-50/80 border border-sky-200/80 text-xs font-semibold text-sky-900">
                    Guía: {currentExercise.instruction_es}
                  </div>
                )}

                {renderExerciseCard(currentExercise)}

                {/* Submission error */}
                {submitError && (
                  <div className="mt-4 p-3.5 rounded-2xl bg-rose-50 border border-rose-200 text-sm font-semibold text-rose-800 flex items-start gap-2">
                    <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5 text-rose-500" />
                    <span>{submitError}</span>
                  </div>
                )}

                {/* Anti-inertia gentle speed warning */}
                {lastResult?.is_inertia_warning && (
                  <div
                    role="status"
                    className="mt-4 p-3.5 rounded-2xl bg-orange-50 border border-orange-200 text-xs sm:text-sm font-semibold text-orange-900 flex items-center gap-2"
                  >
                    <Clock className="w-4 h-4 text-orange-600 flex-shrink-0" />
                    <span>
                      ¡Sin prisa! Lee con calma toda la frase antes de responder.
                    </span>
                  </div>
                )}

                {/* Attempt 1 gentle hint (allow_retry = true) + reflexive acknowledgement */}
                {lastResult && !lastResult.is_correct && lastResult.allow_retry && (
                  <div
                    role="status"
                    className="mt-5 p-4 rounded-2xl bg-amber-50 border-2 border-amber-300 text-amber-950 space-y-2.5"
                  >
                    <div className="flex items-center gap-2 font-extrabold text-sm text-amber-900">
                      <Lightbulb className="w-5 h-5 text-amber-500 flex-shrink-0" />
                      <span>
                        Intento {lastResult.attempt_number} de{' '}
                        {lastResult.max_attempts} · {lastResult.feedback_message}
                      </span>
                    </div>
                    {lastResult.hint && (
                      <p className="text-sm font-semibold text-amber-900 pl-7">
                        Pista: {lastResult.hint}
                      </p>
                    )}
                    {!hintAcknowledged && (
                      <div className="pl-7 pt-1">
                        <button
                          type="button"
                          onClick={() => {
                            setHintAcknowledged(true);
                            exerciseStartedAtRef.current = Date.now();
                          }}
                          className="px-4 py-2 rounded-xl bg-amber-600 hover:bg-amber-700 text-white text-xs font-extrabold transition-colors cursor-pointer"
                        >
                          He leído la pista, quiero volver a intentarlo
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* Finalized feedback banner (correct OR Step 3 system pedagogical explanation) */}
                {lastResult && (lastResult.is_correct || !lastResult.allow_retry) && (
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
                        <div className="space-y-1.5">
                          <p className="font-extrabold text-base">
                            {lastResult.feedback_message}
                          </p>
                          {!lastResult.is_correct && lastResult.system_message && (
                            <p className="text-xs font-bold uppercase tracking-wide text-[#0d3471]">
                              {lastResult.system_message}
                            </p>
                          )}
                          {!lastResult.is_correct &&
                            formatRevealedAnswer(lastResult.correct_answer) && (
                              <p className="text-sm font-bold text-emerald-800">
                                Respuesta correcta:{' '}
                                {formatRevealedAnswer(lastResult.correct_answer)}
                              </p>
                            )}
                          {!lastResult.is_correct && lastResult.explanation && (
                            <p className="text-sm text-slate-800 bg-white/80 rounded-xl p-3 border border-sky-200">
                              <strong className="text-[#0d3471]">¿Por qué?</strong>{' '}
                              {lastResult.explanation}
                            </p>
                          )}
                          {!lastResult.is_correct && (
                            <p className="text-xs text-sky-800 font-semibold">
                              Repasaremos esta regla al final de la sesión para
                              asegurarnos de que queda clara.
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
                      className={`w-full flex items-center justify-center gap-2 font-extrabold transition-all cursor-pointer ${
                        isPrimary
                          ? 'min-h-[52px] rounded-2xl text-base bg-emerald-600 hover:bg-emerald-700 text-white'
                          : 'min-h-[44px] rounded-xl text-sm bg-[#0d3471] hover:bg-[#092654] text-white'
                      }`}
                    >
                      <span>
                        {!lastResult.is_correct
                          ? 'Entendido, continuar'
                          : currentIndex + 1 >= exercises.length ||
                              lastResult.pack_completed
                            ? missedReviewQueue.length > 0
                              ? 'Hacer repaso rápido final'
                              : 'Ver mi recompensa'
                            : 'Siguiente ejercicio'}
                      </span>
                      <ArrowRight className="w-5 h-5" />
                    </button>
                  </div>
                )}
              </div>
            </section>
          )}

        {/* End-of-session comprehension check for missed items */}
        {!loading &&
          !errorMessage &&
          session &&
          stage === 'review' &&
          missedReviewQueue[reviewIndex] && (
            <section className="bg-white border-2 border-indigo-200 rounded-3xl p-6 sm:p-8 shadow-sm space-y-5">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-indigo-50 text-indigo-800 text-xs font-extrabold">
                  <Lightbulb className="w-3.5 h-3.5" />
                  Repaso de comprensión ({reviewIndex + 1} /{' '}
                  {missedReviewQueue.length})
                </span>
              </div>

              <div className="space-y-2">
                <h2 className="text-lg font-extrabold text-slate-900">
                  {missedReviewQueue[reviewIndex].exercise.prompt}
                </h2>
                {missedReviewQueue[reviewIndex].explanation && (
                  <p className="text-sm text-slate-700 bg-indigo-50/70 border border-indigo-100 rounded-2xl p-4">
                    <strong className="text-indigo-900">Regla clave:</strong>{' '}
                    {missedReviewQueue[reviewIndex].explanation}
                  </p>
                )}
                {missedReviewQueue[reviewIndex].correctAnswerLabel && (
                  <p className="text-sm font-bold text-emerald-800">
                    Forma correcta:{' '}
                    {missedReviewQueue[reviewIndex].correctAnswerLabel}
                  </p>
                )}
              </div>

              <label className="flex items-center gap-2.5 text-sm font-semibold text-slate-800 cursor-pointer p-3 rounded-xl bg-slate-50 border border-slate-200">
                <input
                  type="checkbox"
                  checked={reviewConfirmed}
                  onChange={(e) => setReviewConfirmed(e.target.checked)}
                  className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-600"
                />
                He revisado la explicación y entiendo por qué es la respuesta correcta
              </label>

              <button
                type="button"
                disabled={!reviewConfirmed}
                onClick={() => {
                  if (reviewIndex + 1 < missedReviewQueue.length) {
                    setReviewIndex((prev) => prev + 1);
                    setReviewConfirmed(false);
                  } else {
                    setStage('completed');
                  }
                }}
                className="w-full min-h-[50px] rounded-2xl bg-indigo-600 hover:bg-indigo-700 text-white font-extrabold text-sm disabled:opacity-40 cursor-pointer"
              >
                {reviewIndex + 1 < missedReviewQueue.length
                  ? 'Siguiente punto de repaso'
                  : '¡Listo! Ver mi recompensa'}
              </button>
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
                {isViewingPreviousDay
                  ? `¡Ejercicios del ${activeDayName} completados!`
                  : DAILY_MISSION_COMPLETE_MESSAGE}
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

            <div className="space-y-2">
              {allowPreviousDays && pendingPreviousDaysCount > 0 && (
                <p className="text-xs font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-xl px-3 py-2">
                  Tienes {pendingPreviousDaysCount}{' '}
                  {pendingPreviousDaysCount === 1
                    ? 'día anterior pendiente'
                    : 'días anteriores pendientes'}
                  . Pulsa un día en la barra para completarlo.
                </p>
              )}
              <WeeklyProgressStrip
                progress={session.weekly_progress}
                activeDayIndex={session.active_day_index}
                todayDayIndex={todayDayIndex}
                theme={theme}
                allowPreviousDays={allowPreviousDays}
                disabled={loading}
                onSelectDay={handleSelectDay}
              />
            </div>
          </section>
        )}
      </div>
    </div>
  );
};
