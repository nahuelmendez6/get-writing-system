/**
 * Strict TypeScript contracts synchronized 1:1 with backend/app/homework/schemas.py (HW-BE-02).
 * Never import Writing evaluation types or expose learning_band in student-facing modules.
 */

export type UnitType =
  | 'book'
  | 'bridging'
  | 'phonics'
  | 'festivity'
  | 'summer_review';

/** Any normalized lowercase festivity/vacation slug (e.g. 'halloween', 'christmas', 'easter', 'summer', or dynamic). */
export type SeasonalPeriodType = string;

export type CurriculumItemType =
  | 'vocabulary'
  | 'grammar'
  | 'phonics'
  | 'bridging'
  | 'reading_writing'
  | 'listening';

export type WeeklyLogStatus = 'draft' | 'published';

export type EnrollmentStatus = 'active' | 'inactive' | 'completed';

/** Strictly private pedagogical learning band — ADMIN & assigned TEACHER only. */
export type LearningBand = 'support' | 'core' | 'plus';

export interface ItemCoveredWeek {
  weekly_log_id: string;
  week_start_date: string; // ISO YYYY-MM-DD (Monday)
  status: WeeklyLogStatus;
}

export interface CurriculumItemTree {
  id: string;
  unit_id: string;
  code: string;
  title: string;
  item_type: CurriculumItemType;
  target_content: Record<string, unknown>;
  common_traps: unknown[];
  scaffolding_rules: Record<string, unknown>;
  few_shot_examples: unknown[];
  recycles_item_codes: string[];
  sort_order: number;
  version: number;
  created_at: string;
  updated_at: string;
  covered_weeks: ItemCoveredWeek[];
}

export interface CurriculumUnitTree {
  id: string;
  profile_id: string;
  code: string;
  title: string;
  unit_type: UnitType;
  term: 1 | 2 | 3 | 4;
  season_tag?: SeasonalPeriodType | null;
  sort_order: number;
  paired_unit_code: string | null;
  items: CurriculumItemTree[];
  created_at: string;
  updated_at: string;
}

export interface CurriculumProfileSummary {
  id: string;
  code: string;
  name: string;
  age_min: number;
  age_max: number;
  cefr_level: string;
  session_minutes_target: number;
  exercises_per_daily_pack: number;
  exercises_per_friday_quiz: number;
  allowed_archetypes: string[];
  band_defaults: Record<string, unknown>;
  tone_guidelines: string;
  created_at: string;
  updated_at: string;
}

export interface CurriculumProfileTree extends CurriculumProfileSummary {
  units: CurriculumUnitTree[];
}

export type WeekdayIndex = 1 | 2 | 3 | 4 | 5;

export interface WeeklyClassLog {
  id: string;
  course_id: string;
  teacher_id: string;
  week_start_date: string; // ISO YYYY-MM-DD (Monday)
  curriculum_item_ids: string[];
  week_item_ids?: string[];
  day_items?: Record<string, string[]>;
  day_notes?: Record<string, string>;
  published_days?: number[];
  is_full_week_published?: boolean;
  teacher_notes: string | null;
  status: WeeklyLogStatus;
  published_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WeeklyClassLogCreatePayload {
  course_id: string;
  week_start_date: string;
  curriculum_item_ids: string[];
  week_item_ids?: string[];
  day_items?: Record<string, string[]>;
  day_notes?: Record<string, string>;
  teacher_notes: string | null;
}

export interface WeeklyClassLogUpdatePayload {
  curriculum_item_ids?: string[];
  week_item_ids?: string[];
  day_items?: Record<string, string[]>;
  day_notes?: Record<string, string>;
  teacher_notes?: string | null;
}

export interface WeeklyClassLogPublishPayload {
  day_indices?: number[] | null;
}

export interface WeeklyClassLogPublishResponse extends WeeklyClassLog {
  newly_published_days?: number[];
  generation_hook_dispatched: boolean;
}

export interface CourseEnrollmentTeacher {
  id: string;
  course_id: string;
  student_id: string;
  status: EnrollmentStatus;
  learning_band: LearningBand;
  created_at: string;
  updated_at: string;
}

export interface LearningBandUpdatePayload {
  learning_band: LearningBand;
}

export interface CourseRosterStudent {
  enrollment_id: string;
  course_id: string;
  student_id: string;
  first_name: string;
  full_name: string;
  status: EnrollmentStatus;
  learning_band: LearningBand;
  updated_at: string;
}

export interface CourseRosterResponse {
  course_id: string;
  course_code: string;
  course_name: string;
  curriculum_profile_id: string | null;
  students: CourseRosterStudent[];
}

export interface StandardApiErrorDetail {
  error_code: string;
  message: string;
  details: Record<string, unknown>;
}

export interface StandardApiErrorPayload {
  detail: StandardApiErrorDetail;
}

export interface HomeworkCourseOption {
  id: string;
  code: string;
  name: string;
  level: string;
  curriculum_profile_id: string | null;
}

export interface SeasonalPlanUpsertPayload {
  course_id?: string | null;
  curriculum_profile_id: string;
  period_type: SeasonalPeriodType;
  title: string;
  description?: string;
  curriculum_item_ids: string[];
  total_sessions: number;
  is_published: boolean;
  open_for_pre_enrolled: boolean;
  available_from?: string | null;
  available_until?: string | null;
}

export interface SeasonalPlan {
  id: string;
  course_id: string | null;
  curriculum_profile_id: string;
  period_type: SeasonalPeriodType;
  title: string;
  description: string;
  curriculum_item_ids: string[];
  total_sessions: number;
  is_published: boolean;
  open_for_pre_enrolled: boolean;
  available_from: string | null;
  available_until: string | null;
  created_at: string;
  updated_at: string;
}

export type UnitTypeFilter = 'all' | UnitType;
export type TermFilter = 'all' | 1 | 2 | 3 | 4;
export type SeasonSubFilter = 'all' | 'regular' | (string & {});
