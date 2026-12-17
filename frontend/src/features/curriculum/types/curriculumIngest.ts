/**
 * TypeScript contracts mirroring backend CurriculumSeedSchema & CurriculumIngestionJob (HW-FE-04).
 */

export type CurriculumDocumentRole =
  | 'booklet'
  | 'bridging'
  | 'phonics'
  | 'teacher_guide'
  | 'syllabus'
  | 'other';

export type CurriculumUnitType =
  | 'book'
  | 'bridging'
  | 'phonics'
  | 'festivity'
  | 'summer_review';

export type CurriculumSeasonTag = 'christmas' | 'easter' | 'summer';

export type CurriculumHintLanguage = 'es' | 'en' | 'bilingual';

export type CurriculumItemType =
  | 'vocabulary'
  | 'grammar'
  | 'phonics'
  | 'bridging'
  | 'reading_writing'
  | 'listening';

export type AllowedArchetype =
  | 'multiple_choice'
  | 'dialogue_response'
  | 'fill_blank_bank'
  | 'word_unscramble'
  | 'bucket_sort'
  | 'short_text_cloze'
  | 'phonics_sound_match';

export type CurriculumIngestionMode = 'create' | 'update';

export type CurriculumIngestionStatus =
  | 'queued'
  | 'processing'
  | 'ready_for_review'
  | 'published'
  | 'failed';

export type ActionType = 'created' | 'updated' | 'unchanged';

export interface CurriculumProfileSeed {
  code: string;
  name: string;
  age_min: number;
  age_max: number;
  cefr_level: string;
  hint_language?: CurriculumHintLanguage;
  session_minutes_target: number;
  exercises_per_daily_pack: number;
  exercises_per_friday_quiz: number;
  allowed_archetypes: AllowedArchetype[];
  band_defaults: Record<string, unknown>;
  tone_guidelines: string;
}

export interface CurriculumItemSeed {
  code: string;
  title: string;
  item_type: CurriculumItemType;
  target_content: Record<string, unknown>;
  common_traps: unknown[];
  scaffolding_rules: Record<string, unknown>;
  few_shot_examples: unknown[];
  recycles_item_codes: string[];
  sort_order: number;
}

export interface CurriculumUnitSeed {
  code: string;
  title: string;
  unit_type: CurriculumUnitType;
  term: number;
  season_tag?: CurriculumSeasonTag | null;
  sort_order: number;
  paired_unit_code: string | null;
  items: CurriculumItemSeed[];
}

export interface CurriculumSeed {
  schema_version: string;
  profile: CurriculumProfileSeed;
  units: CurriculumUnitSeed[];
}

export interface SourceFileMeta {
  filename: string;
  size_bytes: number;
  doc_role: CurriculumDocumentRole;
}

export interface ExtractedFileSummary {
  filename: string;
  doc_role: CurriculumDocumentRole;
  size_bytes: number;
  page_count: number;
  char_count: number;
  suspected_scanned_pages: number[];
  pii_redacted_count: number;
  pii_types: string[];
}

export interface ExtractionSummary {
  total_files: number;
  total_pages: number;
  total_chars: number;
  suspected_scanned_pages: Record<string, number[]>;
  total_pii_redacted: number;
  pii_types: string[];
  files: ExtractedFileSummary[];
}

export interface CurriculumIngestionDiff {
  profile_code: string;
  profile_action: ActionType;
  units_to_create: number;
  units_to_update: number;
  units_unchanged: number;
  items_to_create: number;
  items_to_update: number;
  items_unchanged: number;
  existing_unit_codes: string[];
  existing_item_codes: string[];
  missing_existing_unit_codes: string[];
  missing_existing_item_codes: string[];
}

export interface SeedLoadReport {
  profile_code: string;
  profile_action: ActionType;
  units_created: number;
  units_updated: number;
  units_unchanged: number;
  items_created: number;
  items_updated: number;
  items_unchanged: number;
  dry_run: boolean;
}

export interface CurriculumIngestionJobSummary {
  id: string;
  created_by: string | null;
  created_by_name: string | null;
  target_profile_code: string;
  target_course_id?: string | null;
  mode: CurriculumIngestionMode;
  status: CurriculumIngestionStatus;
  source_files_meta: SourceFileMeta[];
  warnings_count: number;
  validation_errors_count: number;
  model_used: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  published_at: string | null;
}

export interface CurriculumIngestionJobDetail {
  id: string;
  job_id: string;
  created_by: string | null;
  created_by_name: string | null;
  target_profile_code: string;
  target_course_id?: string | null;
  mode: CurriculumIngestionMode;
  status: CurriculumIngestionStatus;
  source_files_meta: SourceFileMeta[];
  draft_json: CurriculumSeed | null;
  extraction_summary: ExtractionSummary | null;
  warnings_json: string[];
  validation_errors: string[];
  load_report_json: SeedLoadReport | null;
  model_used: string | null;
  token_usage_json: {
    input_tokens: number;
    output_tokens: number;
    total_tokens: number;
    estimated_cost_usd: number;
    estimated_cost_eur: number;
  } | null;
  error_message: string | null;
  diff_preview: CurriculumIngestionDiff | null;
  existing_unit_codes: string[];
  existing_item_codes: string[];
  created_at: string;
  updated_at: string;
  published_at: string | null;
}

export interface CurriculumIngestionPublishResponse {
  job_id: string;
  status: CurriculumIngestionStatus;
  published_at: string;
  load_report: SeedLoadReport;
  profile_id?: string | null;
  assigned_course_id?: string | null;
}

export interface CurriculumJsonImportResponse {
  valid: boolean;
  dry_run: boolean;
  diff_preview: CurriculumIngestionDiff | null;
  load_report: SeedLoadReport | null;
  validation_errors: string[];
  profile_id?: string | null;
  assigned_course_id?: string | null;
}

export interface CurriculumProfileEditorResponse {
  profile_id: string;
  seed_json: CurriculumSeed;
  existing_unit_codes: string[];
  existing_item_codes: string[];
  protected_unit_codes: string[];
  protected_item_codes: string[];
  updated_at: string;
}

export interface CurriculumProfileManualUpdateResponse {
  profile_id: string;
  load_report: SeedLoadReport;
  deleted_unit_codes: string[];
  deleted_item_codes: string[];
  protected_unit_codes: string[];
  protected_item_codes: string[];
  seed_json: CurriculumSeed;
  updated_at: string;
}

export const ALL_ARCHETYPES: { id: AllowedArchetype; label: string }[] = [
  { id: 'multiple_choice', label: 'Opción múltiple' },
  { id: 'dialogue_response', label: 'Diálogo funcional' },
  { id: 'fill_blank_bank', label: 'Completar hueco (banco)' },
  { id: 'word_unscramble', label: 'Ordenar frase' },
  { id: 'bucket_sort', label: 'Clasificar en 2 cubos' },
  { id: 'short_text_cloze', label: 'Lectura con huecos (Cloze)' },
  { id: 'phonics_sound_match', label: 'Phonics (sonido-palabra)' },
];

export const DOC_ROLE_OPTIONS: { value: CurriculumDocumentRole; label: string }[] = [
  { value: 'booklet', label: 'Booklet' },
  { value: 'bridging', label: 'Bridging' },
  { value: 'phonics', label: 'Phonics' },
  { value: 'teacher_guide', label: 'Guía docente' },
  { value: 'syllabus', label: 'Programación' },
  { value: 'other', label: 'Otro' },
];
