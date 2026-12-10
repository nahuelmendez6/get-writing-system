import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
  resolveApiBaseUrl,
} from './homeworkApi';
import type { BucketKey } from '../types/exercises';
import type {
  BucketSortItemGrade,
  ClozeGapGrade,
  HomeworkAnswerResultResponse,
  HomeworkAnswerSubmitRequest,
  StudentExercisePublic,
  StudentGamificationSummary,
  StudentHomeworkSessionResponse,
} from '../types/studentSession';
import { getCurrentMondayIsoDate } from '../utils/weekUtils';

export interface StudentHomeworkApiClient {
  readonly mode: 'http' | 'dev_preview';
  getSessionByToken(
    token: string,
    dayIndex?: number,
  ): Promise<StudentHomeworkSessionResponse>;
  submitAnswerByToken(
    token: string,
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse>;
  getMySession(dayIndex?: number): Promise<StudentHomeworkSessionResponse>;
  submitMyAnswer(
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse>;
  getParentChildSession?(
    studentId: string,
    dayIndex?: number,
  ): Promise<StudentHomeworkSessionResponse>;
  submitParentChildAnswer?(
    studentId: string,
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse>;
}

export interface HttpStudentHomeworkClientOptions {
  baseUrl?: string;
  getToken?: () => string | null;
  fetchImpl?: typeof fetch;
}

/**
 * Production HTTP client consuming HW-BE-03 & HW-BE-04 student endpoints.
 */
export class HttpStudentHomeworkApiClient implements StudentHomeworkApiClient {
  public readonly mode = 'http' as const;
  private readonly baseUrl: string;
  private readonly getToken: () => string | null;
  private readonly fetchImpl: typeof fetch;

  constructor(options: HttpStudentHomeworkClientOptions = {}) {
    const raw = (options.baseUrl ?? resolveApiBaseUrl()).replace(/\/+$/, '');
    this.baseUrl = raw.endsWith('/api/v1') ? raw : `${raw}/api/v1`;
    this.getToken = options.getToken ?? getStoredAccessToken;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
  }

  private async request<T>(
    path: string,
    init: RequestInit,
    requireJwt: boolean,
  ): Promise<T> {
    const headers: Record<string, string> = {
      Accept: 'application/json',
    };
    if (init.body !== undefined) {
      headers['Content-Type'] = 'application/json';
    }
    if (requireJwt) {
      const token = this.getToken();
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
    }

    let response: Response;
    try {
      response = await this.fetchImpl(`${this.baseUrl}${path}`, {
        ...init,
        headers,
      });
    } catch {
      throw new HomeworkApiError(
        0,
        'NETWORK_ERROR',
        'No hemos podido conectar con Get Idiomas. Revisa tu conexión e inténtalo de nuevo.',
      );
    }

    const rawText = await response.text();
    let parsedBody: unknown = null;
    if (rawText) {
      try {
        parsedBody = JSON.parse(rawText);
      } catch {
        parsedBody = null;
      }
    }

    if (!response.ok) {
      throw parseHomeworkApiError(response.status, parsedBody);
    }

    return parsedBody as T;
  }

  public async getSessionByToken(
    token: string,
    dayIndex?: number,
  ): Promise<StudentHomeworkSessionResponse> {
    const query =
      dayIndex !== undefined
        ? `?day_index=${encodeURIComponent(String(dayIndex))}`
        : '';
    return this.request<StudentHomeworkSessionResponse>(
      `/homework/session/${encodeURIComponent(token)}${query}`,
      { method: 'GET' },
      false,
    );
  }

  public async submitAnswerByToken(
    token: string,
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse> {
    return this.request<HomeworkAnswerResultResponse>(
      `/homework/session/${encodeURIComponent(token)}/answer`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      false,
    );
  }

  public async getMySession(
    dayIndex?: number,
  ): Promise<StudentHomeworkSessionResponse> {
    const query =
      dayIndex !== undefined
        ? `?day_index=${encodeURIComponent(String(dayIndex))}`
        : '';
    return this.request<StudentHomeworkSessionResponse>(
      `/homework/my-session${query}`,
      { method: 'GET' },
      true,
    );
  }

  public async submitMyAnswer(
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse> {
    return this.request<HomeworkAnswerResultResponse>(
      '/homework/my-session/answer',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      true,
    );
  }

  public async getParentChildSession(
    studentId: string,
    dayIndex?: number,
  ): Promise<StudentHomeworkSessionResponse> {
    const query =
      dayIndex !== undefined
        ? `?day_index=${encodeURIComponent(String(dayIndex))}`
        : '';
    return this.request<StudentHomeworkSessionResponse>(
      `/homework/parent/children/${encodeURIComponent(studentId)}/session${query}`,
      { method: 'GET' },
      true,
    );
  }

  public async submitParentChildAnswer(
    studentId: string,
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse> {
    return this.request<HomeworkAnswerResultResponse>(
      `/homework/parent/children/${encodeURIComponent(studentId)}/answer`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      true,
    );
  }
}

// ---------------------------------------------------------------------------
// DEV-only interactive preview client (strictly disabled in production builds)
// ---------------------------------------------------------------------------

interface PreviewExerciseSolution {
  exercise: StudentExercisePublic;
  hint: string;
  positiveFeedback: string;
  correctOptionIndex?: number;
  acceptedAnswers?: string[];
  acceptedSentences?: string[];
  buckets?: Record<string, BucketKey>;
  gapSolutions?: Record<number, string[]>;
}

function normalizePreviewEnglish(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .replace(/[’‘`]/g, "'")
    .replace(/[.,!?;:"()[\]{}¡¿]/g, ' ')
    .replace(/\bit's got\b/g, 'it has got')
    .replace(/\bi've got\b/g, 'i have got')
    .replace(/\bi'd like\b/g, 'i would like')
    .replace(/\bdon't\b/g, 'do not')
    .replace(/\bdoesn't\b/g, 'does not')
    .replace(/\bmustn't\b/g, 'must not')
    .replace(/\bcan't\b/g, 'can not')
    .replace(/\bcannot\b/g, 'can not')
    .replace(/\s+/g, ' ')
    .trim();
}

function buildPreviewSolutions(): PreviewExerciseSolution[] {
  return [
    {
      exercise: {
        exercise_id: 'demo-ex-1',
        archetype: 'multiple_choice',
        curriculum_item_code: 'GET3-U2-GRAM-SOME-ANY',
        prompt: 'Choose the right word for the picnic question: Have we got ___ lemonade?',
        audio_text: 'Have we got any lemonade?',
        options: ['some', 'any', 'a'],
      },
      hint: "In questions and negative sentences, we use 'any'!",
      positiveFeedback: 'Brilliant! You spotted the right picnic word!',
      correctOptionIndex: 1,
    },
    {
      exercise: {
        exercise_id: 'demo-ex-2',
        archetype: 'dialogue_response',
        curriculum_item_code: 'GET3-BM1-FUNC-SHOP',
        prompt: 'What is the best polite reply in the shop?',
        audio_text: 'Hello! Can I help you today?',
        speaker_name: 'Shopkeeper',
        speaker_line: 'Hello! Can I help you today?',
        options: [
          'Yes, can I have a bottle of water, please?',
          'Yes, I am nine years old.',
          'No, my favourite colour is green.',
        ],
      },
      hint: "Look for a polite British request with 'Can I have ... please?'",
      positiveFeedback: 'Lovely British manners in the shop!',
      correctOptionIndex: 0,
    },
    {
      exercise: {
        exercise_id: 'demo-ex-3',
        archetype: 'fill_blank_bank',
        curriculum_item_code: 'GET3-U4-GRAM-MUSTNT',
        prompt: 'Tap the right rule to complete the school notice.',
        audio_text: null,
        sentence_template: 'You ___ run in the library.',
        word_bank: ["mustn't", "don't have to", 'can'],
        allow_free_typing: false,
      },
      hint: "When something is NOT allowed, use 'mustn't'!",
      positiveFeedback: "Spot on! 'Mustn't' means not allowed.",
      acceptedAnswers: ["mustn't", 'must not'],
    },
    {
      exercise: {
        exercise_id: 'demo-ex-4',
        archetype: 'word_unscramble',
        curriculum_item_code: 'GET3-BM1-FUNC-SHOP',
        prompt: 'Tap the words in order to make a polite shop sentence.',
        audio_text: null,
        scrambled_tokens: ['crisps,', 'some', 'please?', 'Can I', 'have'],
      },
      hint: "Start with 'Can I have' and finish with 'please?'",
      positiveFeedback: 'Super sentence building!',
      acceptedSentences: ['Can I have some crisps, please?'],
    },
    {
      exercise: {
        exercise_id: 'demo-ex-5',
        archetype: 'bucket_sort',
        curriculum_item_code: 'GET3-U4-GRAM-MUSTNT',
        prompt: 'Sort each school rule into Not Allowed or Not Necessary.',
        audio_text: null,
        bucket_a_label: "Not Allowed (mustn't)",
        bucket_b_label: "Not Necessary (don't have to)",
        items: [
          { text: 'Shout in the library' },
          { text: 'Wear a uniform on Sunday' },
          { text: 'Touch the hot cooker' },
        ],
      },
      hint: 'Ask yourself: is it forbidden (A) or just optional (B)?',
      positiveFeedback: "Awesome! You know 'mustn't' vs 'don't have to'!",
      buckets: {
        'Shout in the library': 'A',
        'Wear a uniform on Sunday': 'B',
        'Touch the hot cooker': 'A',
      },
    },
    {
      exercise: {
        exercise_id: 'demo-ex-6',
        archetype: 'short_text_cloze',
        curriculum_item_code: 'GET3-BM4-READ-STORY',
        prompt: 'Read Leo’s short story and complete both gaps.',
        audio_text: null,
        text: 'Yesterday Leo [1] to the park and saw [2] under a big tree.',
        gaps: [
          { gap_number: 1, options: ['went', 'go', 'going'], max_words: 1 },
          { gap_number: 2, options: null, max_words: 3 },
        ],
      },
      hint: "Use past tense 'went' for [1] and 1-3 words (e.g. 'a small dog') for [2].",
      positiveFeedback: 'Fantastic reading comprehension!',
      gapSolutions: {
        1: ['went'],
        2: ['a small dog', 'a dog', 'small dog', 'a bird', 'a cat'],
      },
    },
  ];
}

function addDaysIso(isoDate: string, days: number): string {
  const [y, m, d] = isoDate.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  return dt.toISOString().slice(0, 10);
}

/**
 * Interactive local DEV preview client simulating HW-BE-03 & HW-BE-04 behavior.
 * Strictly disabled in production builds.
 */
export class DevPreviewStudentHomeworkApiClient
  implements StudentHomeworkApiClient
{
  public readonly mode = 'dev_preview' as const;
  private readonly solutions = buildPreviewSolutions();
  private readonly attemptsByExercise = new Map<string, number>();
  private readonly finalizedExercises = new Set<string>();
  private readonly weekStart = getCurrentMondayIsoDate();
  private readonly packId = '99999999-9999-4999-8999-999999999901';
  private packStatus: 'ready' | 'in_progress' | 'completed' = 'ready';
  private completedAt: string | null = null;
  private stats: StudentGamificationSummary = {
    current_streak: 2,
    longest_streak: 4,
    total_stars: 18,
    badges: ['Primer paso'],
  };

  private buildSession(isTeen: boolean): StudentHomeworkSessionResponse {
    const progress = [1, 2, 3, 4, 5].map((dayIndex) => ({
      day_index: dayIndex,
      target_date: addDaysIso(this.weekStart, dayIndex - 1),
      pack_type: (dayIndex === 5 ? 'friday_quiz' : 'daily') as
        | 'daily'
        | 'friday_quiz',
      status: (dayIndex === 1 ? this.packStatus : 'not_generated') as
        | 'ready'
        | 'in_progress'
        | 'completed'
        | 'not_generated',
      completed_at: dayIndex === 1 ? this.completedAt : null,
    }));

    return {
      student_first_name: isTeen ? 'Alex' : 'Lucas',
      course_name: isTeen
        ? 'Teen B1 Tuesday 18:30 (Preview)'
        : 'GET 3 Monday 17:40 (Preview)',
      level_code: isTeen ? 'TEEN_B1' : 'GET_3',
      age_min: isTeen ? 13 : 8,
      age_max: isTeen ? 15 : 10,
      session_minutes_target: 10,
      week_start_date: this.weekStart,
      active_day_index: 1,
      weekly_progress: progress,
      gamification: {
        ...this.stats,
        badges: [...this.stats.badges],
      },
      active_pack: {
        id: this.packId,
        pack_type: 'daily',
        day_index: 1,
        target_date: this.weekStart,
        pack_title: 'GET 3 — Shop Talk & School Rules',
        estimated_minutes: 8,
        status: this.packStatus,
        completed_at: this.completedAt,
        exercises: this.solutions.map((s) => s.exercise),
      },
    };
  }

  public async getSessionByToken(
    token: string,
  ): Promise<StudentHomeworkSessionResponse> {
    if (token === 'expired') {
      throw new HomeworkApiError(
        401,
        'HOMEWORK_TOKEN_EXPIRED',
        'Este enlace semanal ha expirado. Pide a tu profe el enlace de esta semana.',
      );
    }
    return this.buildSession(token === 'teen-demo');
  }

  public async getMySession(): Promise<StudentHomeworkSessionResponse> {
    return this.buildSession(true);
  }

  public async submitAnswerByToken(
    _token: string,
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse> {
    return this.gradePreview(payload);
  }

  public async submitMyAnswer(
    payload: HomeworkAnswerSubmitRequest,
  ): Promise<HomeworkAnswerResultResponse> {
    return this.gradePreview(payload);
  }

  private gradePreview(
    payload: HomeworkAnswerSubmitRequest,
  ): HomeworkAnswerResultResponse {
    const entry = this.solutions.find(
      (s) => s.exercise.exercise_id === payload.exercise_id,
    );
    if (!entry) {
      throw new HomeworkApiError(404, 'RESOURCE_NOT_FOUND', 'Ejercicio no encontrado.');
    }
    if (this.finalizedExercises.has(payload.exercise_id)) {
      throw new HomeworkApiError(
        409,
        'EXERCISE_ALREADY_FINALIZED',
        'Este ejercicio ya está completado.',
      );
    }

    const attemptNumber = (this.attemptsByExercise.get(payload.exercise_id) ?? 0) + 1;
    this.attemptsByExercise.set(payload.exercise_id, attemptNumber);
    const isFinalAttempt = attemptNumber >= 2;

    let isCorrect = false;
    let itemResults: BucketSortItemGrade[] | null = null;
    let gapResults: ClozeGapGrade[] | null = null;
    let correctAnswer: Record<string, unknown> | null = null;

    const ex = entry.exercise;
    if (
      ex.archetype === 'multiple_choice' ||
      ex.archetype === 'dialogue_response' ||
      ex.archetype === 'phonics_sound_match'
    ) {
      isCorrect = payload.answer.selected_option_index === entry.correctOptionIndex;
      if (!isCorrect && isFinalAttempt && entry.correctOptionIndex !== undefined) {
        correctAnswer = {
          correct_option_index: entry.correctOptionIndex,
          correct_option_text: ex.options[entry.correctOptionIndex],
        };
      }
    } else if (ex.archetype === 'fill_blank_bank') {
      const norm = normalizePreviewEnglish(payload.answer.answer_text ?? '');
      isCorrect = (entry.acceptedAnswers ?? []).some(
        (ans) => normalizePreviewEnglish(ans) === norm,
      );
      if (!isCorrect && isFinalAttempt) {
        correctAnswer = { accepted_answers: entry.acceptedAnswers ?? [] };
      }
    } else if (ex.archetype === 'word_unscramble') {
      const joined =
        payload.answer.ordered_tokens?.join(' ') ?? payload.answer.answer_text ?? '';
      const norm = normalizePreviewEnglish(joined);
      isCorrect = (entry.acceptedSentences ?? []).some(
        (s) => normalizePreviewEnglish(s) === norm,
      );
      if (!isCorrect && isFinalAttempt) {
        correctAnswer = { accepted_sentences: entry.acceptedSentences ?? [] };
      }
    } else if (ex.archetype === 'bucket_sort') {
      const submitted = payload.answer.assignments ?? {};
      const expected = entry.buckets ?? {};
      itemResults = ex.items.map((item) => {
        const chosen = submitted[item.text] ?? null;
        const target = expected[item.text] ?? 'A';
        return {
          text: item.text,
          selected_bucket: chosen,
          is_correct: chosen === target,
          expected_bucket: isFinalAttempt ? target : null,
        };
      });
      isCorrect = itemResults.every((r) => r.is_correct);
      if (!isCorrect && isFinalAttempt) {
        correctAnswer = { buckets: expected };
      }
    } else if (ex.archetype === 'short_text_cloze') {
      const submittedGaps = payload.answer.gap_answers ?? {};
      const expectedGaps = entry.gapSolutions ?? {};
      gapResults = ex.gaps.map((gap) => {
        const raw = (submittedGaps[String(gap.gap_number)] ?? '').trim();
        const words = raw ? raw.split(/\s+/).length : 0;
        const exceeded = gap.options === null && words > gap.max_words;
        const allowed = expectedGaps[gap.gap_number] ?? [];
        const ok =
          !exceeded &&
          raw.length > 0 &&
          allowed.some(
            (ans) => normalizePreviewEnglish(ans) === normalizePreviewEnglish(raw),
          );
        return {
          gap_number: gap.gap_number,
          submitted_answer: raw,
          is_correct: ok,
          exceeded_max_words: exceeded,
          expected_answers: isFinalAttempt ? allowed : null,
        };
      });
      isCorrect = gapResults.every((g) => g.is_correct);
      if (!isCorrect && isFinalAttempt) {
        correctAnswer = { gaps: expectedGaps };
      }
    }

    const allowRetry = !isCorrect && !isFinalAttempt;
    const finalized = isCorrect || !allowRetry;
    if (finalized) {
      this.finalizedExercises.add(payload.exercise_id);
    }

    const packCompleted = this.finalizedExercises.size >= this.solutions.length;
    if (packCompleted) {
      this.packStatus = 'completed';
      this.completedAt = new Date().toISOString();
    } else {
      this.packStatus = 'in_progress';
    }

    let starsEarned = 0;
    const newlyUnlocked: string[] = [];
    if (finalized) {
      starsEarned += isCorrect ? 2 : 1;
    }
    if (isCorrect && attemptNumber === 2 && !this.stats.badges.includes('Sin rendirse')) {
      this.stats.badges.push('Sin rendirse');
      newlyUnlocked.push('Sin rendirse');
    }
    if (packCompleted) {
      starsEarned += 5;
      this.stats.current_streak += 1;
      if (this.stats.current_streak > this.stats.longest_streak) {
        this.stats.longest_streak = this.stats.current_streak;
      }
      if (
        this.stats.current_streak >= 3 &&
        !this.stats.badges.includes('3 días seguidos')
      ) {
        this.stats.badges.push('3 días seguidos');
        newlyUnlocked.push('3 días seguidos');
      }
    }
    this.stats.total_stars += starsEarned;

    return {
      pack_id: this.packId,
      exercise_id: payload.exercise_id,
      attempt_number: attemptNumber,
      max_attempts: 2,
      is_correct: isCorrect,
      allow_retry: allowRetry,
      hint: allowRetry ? entry.hint : null,
      feedback_message: isCorrect
        ? entry.positiveFeedback
        : allowRetry
          ? '¡Casi! Prueba otra vez con esta pista.'
          : '¡Buen intento! Mira la respuesta correcta y sigue adelante.',
      correct_answer: correctAnswer,
      item_results: itemResults,
      gap_results: gapResults,
      stars_earned: starsEarned,
      newly_unlocked_badges: newlyUnlocked,
      pack_status: this.packStatus,
      pack_completed: packCompleted,
      completed_exercises_count: this.finalizedExercises.size,
      total_exercises_count: this.solutions.length,
      gamification: {
        ...this.stats,
        badges: [...this.stats.badges],
      },
    };
  }
}

export function resolveStudentHomeworkApiClient(): StudentHomeworkApiClient {
  return new HttpStudentHomeworkApiClient();
}
