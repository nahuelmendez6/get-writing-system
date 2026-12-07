/**
 * Strict TypeScript contracts for the 7 closed homework exercise archetypes
 * synchronized 1:1 with ai_service/app/schemas/homework.py and
 * backend/app/homework/schemas.py (HW-AI-01).
 *
 * Enforces zero free chat with minors: only these 7 discriminated archetypes exist.
 */

import type { CurriculumItemType, LearningBand } from './homework';

export type HomeworkArchetype =
  | 'multiple_choice'
  | 'dialogue_response'
  | 'fill_blank_bank'
  | 'word_unscramble'
  | 'bucket_sort'
  | 'short_text_cloze'
  | 'phonics_sound_match';

export type DifficultyBand = LearningBand;
export type HomeworkPackType = 'daily' | 'friday_quiz';
export type BucketKey = 'A' | 'B';

export interface BaseExercise {
  exercise_id: string;
  curriculum_item_code: string;
  difficulty_band: DifficultyBand;
  prompt: string;
  hint: string;
  positive_feedback: string;
  audio_text: string | null;
}

export interface MultipleChoiceExercise extends BaseExercise {
  archetype: 'multiple_choice';
  options: string[];
  correct_option_index: number;
}

export interface DialogueResponseExercise extends BaseExercise {
  archetype: 'dialogue_response';
  speaker_name: string;
  speaker_line: string;
  options: string[];
  correct_option_index: number;
}

export interface FillBlankBankExercise extends BaseExercise {
  archetype: 'fill_blank_bank';
  sentence_template: string;
  word_bank: string[];
  accepted_answers: string[];
  allow_free_typing: boolean;
}

export interface WordUnscrambleExercise extends BaseExercise {
  archetype: 'word_unscramble';
  scrambled_tokens: string[];
  accepted_sentences: string[];
}

export interface BucketSortItem {
  text: string;
  correct_bucket: BucketKey;
}

export interface BucketSortExercise extends BaseExercise {
  archetype: 'bucket_sort';
  bucket_a_label: string;
  bucket_b_label: string;
  items: BucketSortItem[];
}

export interface ClozeGap {
  gap_number: number;
  options: string[] | null;
  accepted_answers: string[];
  max_words: number;
}

export interface ShortTextClozeExercise extends BaseExercise {
  archetype: 'short_text_cloze';
  text: string;
  gaps: ClozeGap[];
}

export interface PhonicsSoundMatchExercise extends BaseExercise {
  archetype: 'phonics_sound_match';
  target_phoneme: string;
  audio_asset_key: string;
  options: string[];
  correct_option_index: number;
}

/** Closed discriminated union of all 7 allowed interactive exercise archetypes. */
export type ExerciseUnion =
  | MultipleChoiceExercise
  | DialogueResponseExercise
  | FillBlankBankExercise
  | WordUnscrambleExercise
  | BucketSortExercise
  | ShortTextClozeExercise
  | PhonicsSoundMatchExercise;

export interface HomeworkProfileContext {
  code: string;
  name: string;
  age_min: number;
  age_max: number;
  cefr_level: string;
  session_minutes_target: number;
  allowed_archetypes: HomeworkArchetype[];
  band_defaults: Record<string, unknown>;
  tone_guidelines: string;
}

export interface CurriculumItemPromptContext {
  code: string;
  title: string;
  item_type: CurriculumItemType;
  target_content: Record<string, unknown>;
  common_traps: unknown[];
  scaffolding_rules: Record<string, unknown>;
  few_shot_examples: unknown[];
  recycles_item_codes: string[];
}

export interface HomeworkGenerationRequest {
  profile: HomeworkProfileContext;
  pack_type: HomeworkPackType;
  difficulty_band: DifficultyBand;
  weekly_items: CurriculumItemPromptContext[];
  srs_review_items: CurriculumItemPromptContext[];
  teacher_notes: string | null;
  previous_prompts_to_avoid: string[];
  exercise_count: number;
}

export interface HomeworkTokenUsage {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  estimated_cost_eur: number;
  estimated_cost_usd: number;
}

export interface HomeworkPackOutput {
  pack_title: string;
  estimated_minutes: number;
  exercises: ExerciseUnion[];
  model_used: string;
  prompt_version: string;
  token_usage: HomeworkTokenUsage;
}

export const ALL_HOMEWORK_ARCHETYPES: readonly HomeworkArchetype[] = [
  'multiple_choice',
  'dialogue_response',
  'fill_blank_bank',
  'word_unscramble',
  'bucket_sort',
  'short_text_cloze',
  'phonics_sound_match',
] as const;

export function isHomeworkArchetype(value: string): value is HomeworkArchetype {
  return (ALL_HOMEWORK_ARCHETYPES as readonly string[]).includes(value);
}
