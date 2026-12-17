/**
 * Strict TypeScript contracts for the Student Homework Player (HW-FE-02),
 * synchronized 1:1 with backend/app/homework/student_schemas.py (HW-BE-03 & HW-BE-04).
 *
 * Security invariants:
 * - Zero free chat with minors: strictly closed interactive archetypes.
 * - Never includes learning_band, difficulty_band, or pre-revealed answer keys.
 */

import type { BucketKey } from './exercises';

export type HomeworkPackKind =
  | 'daily'
  | 'friday_quiz'
  | 'phonics'
  | 'reinforcement'
  | 'festivity'
  | 'summer_review';

export type HomeworkPackStatus =
  | 'pending'
  | 'ready'
  | 'in_progress'
  | 'completed'
  | 'failed';

export interface StudentBaseExercisePublic {
  exercise_id: string;
  curriculum_item_code: string;
  prompt: string;
  instruction_es?: string | null;
  audio_text: string | null;
}

export interface StudentMultipleChoicePublic extends StudentBaseExercisePublic {
  archetype: 'multiple_choice';
  options: string[];
}

export interface StudentDialogueResponsePublic extends StudentBaseExercisePublic {
  archetype: 'dialogue_response';
  speaker_name: string;
  speaker_line: string;
  options: string[];
}

export interface StudentFillBlankBankPublic extends StudentBaseExercisePublic {
  archetype: 'fill_blank_bank';
  sentence_template: string;
  word_bank: string[];
  allow_free_typing: boolean;
}

export interface StudentWordUnscramblePublic extends StudentBaseExercisePublic {
  archetype: 'word_unscramble';
  scrambled_tokens: string[];
}

export interface StudentBucketSortItemPublic {
  text: string;
}

export interface StudentBucketSortPublic extends StudentBaseExercisePublic {
  archetype: 'bucket_sort';
  bucket_a_label: string;
  bucket_b_label: string;
  items: StudentBucketSortItemPublic[];
}

export interface StudentClozeGapPublic {
  gap_number: number;
  options: string[] | null;
  max_words: number;
}

export interface StudentShortTextClozePublic extends StudentBaseExercisePublic {
  archetype: 'short_text_cloze';
  text: string;
  gaps: StudentClozeGapPublic[];
}

export interface StudentPhonicsSoundMatchPublic extends StudentBaseExercisePublic {
  archetype: 'phonics_sound_match';
  target_phoneme: string;
  audio_asset_key: string;
  options: string[];
}

export type StudentExercisePublic =
  | StudentMultipleChoicePublic
  | StudentDialogueResponsePublic
  | StudentFillBlankBankPublic
  | StudentWordUnscramblePublic
  | StudentBucketSortPublic
  | StudentShortTextClozePublic
  | StudentPhonicsSoundMatchPublic;

export interface WeeklyDayProgress {
  day_index: number;
  target_date: string;
  pack_type: HomeworkPackKind;
  status: HomeworkPackStatus | 'not_generated' | 'not_published';
  completed_at: string | null;
}

export interface StudentGamificationSummary {
  current_streak: number;
  longest_streak: number;
  total_stars: number;
  badges: string[];
}

export interface StudentHomeworkPackPublic {
  id: string;
  pack_type: HomeworkPackKind;
  day_index: number;
  target_date: string;
  pack_title: string;
  estimated_minutes: number;
  status: HomeworkPackStatus;
  teacher_note?: string | null;
  due_date?: string | null;
  completed_at: string | null;
  exercises: StudentExercisePublic[];
}

export interface StudentHomeworkSessionResponse {
  student_first_name: string;
  course_name: string;
  level_code: string;
  hint_language?: 'es' | 'en' | 'bilingual';
  age_min: number;
  age_max: number;
  session_minutes_target: number;
  week_start_date: string;
  active_day_index: number;
  weekly_progress: WeeklyDayProgress[];
  gamification: StudentGamificationSummary;
  active_pack: StudentHomeworkPackPublic | null;
  reinforcement_packs?: StudentHomeworkPackPublic[];
  seasonal_packs?: StudentHomeworkPackPublic[];
}

export interface StudentAnswerPayload {
  selected_option_index?: number;
  answer_text?: string;
  ordered_tokens?: string[];
  assignments?: Record<string, BucketKey>;
  gap_answers?: Record<string, string>;
}

export interface HomeworkAnswerSubmitRequest {
  pack_id: string;
  exercise_id: string;
  answer: StudentAnswerPayload;
  response_time_ms: number;
}

export interface BucketSortItemGrade {
  text: string;
  selected_bucket: BucketKey | null;
  is_correct: boolean;
  expected_bucket: BucketKey | null;
}

export interface ClozeGapGrade {
  gap_number: number;
  submitted_answer: string;
  is_correct: boolean;
  exceeded_max_words: boolean;
  expected_answers: string[] | null;
}

export interface HomeworkAnswerResultResponse {
  pack_id: string;
  exercise_id: string;
  attempt_number: number;
  max_attempts: number;
  is_correct: boolean;
  allow_retry: boolean;
  hint: string | null;
  explanation?: string | null;
  system_message?: string | null;
  is_inertia_warning?: boolean;
  feedback_message: string;
  correct_answer: Record<string, unknown> | null;
  item_results: BucketSortItemGrade[] | null;
  gap_results: ClozeGapGrade[] | null;
  stars_earned: number;
  newly_unlocked_badges: string[];
  pack_status: HomeworkPackStatus;
  pack_completed: boolean;
  completed_exercises_count: number;
  total_exercises_count: number;
  gamification: StudentGamificationSummary;
}

export type PlayerThemeMode = 'primary' | 'teen';

/**
 * Resolve age-adaptive visual theme from CurriculumProfile bounds.
 * Primary (GET 1-4, ages <= 11): playful, large touch targets.
 * Teen (ages >= 12): clean, sober Cambridge academic aesthetic.
 */
export function resolvePlayerTheme(
  ageMin: number,
  ageMax: number,
): PlayerThemeMode {
  return ageMax <= 11 || ageMin <= 10 ? 'primary' : 'teen';
}
