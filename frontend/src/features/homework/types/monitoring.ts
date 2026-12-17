/**
 * Strict TypeScript contracts for HW-FE-03 Teacher Monitoring, Mirror View,
 * Family Summaries Management, and Public Parent Mobile Report.
 * Synchronized 1:1 with backend/app/homework/monitoring_schemas.py (HW-BE-06).
 */

import type { LearningBand } from './homework';
import type { HomeworkPackKind, HomeworkPackStatus } from './studentSession';

export type TeacherAlertType =
  | 'inactive_student'
  | 'high_error_student'
  | 'high_error_group';

export type TeacherAlertSeverity = 'warning' | 'high';

export type FamilySummaryStatus = 'draft' | 'approved' | 'sent';

export type MasteryStatusColor = 'red' | 'amber' | 'green';

export interface TeacherAlert {
  id: string;
  course_id: string;
  weekly_log_id: string;
  student_id: string | null;
  student_first_name: string | null;
  curriculum_item_id: string | null;
  curriculum_item_code: string | null;
  alert_type: TeacherAlertType;
  severity: TeacherAlertSeverity;
  message: string;
  payload_json: Record<string, unknown>;
  resolved_at: string | null;
  resolved_by: string | null;
  created_at: string;
}

export interface DashboardDayCell {
  day_index: number;
  target_date: string;
  pack_id: string | null;
  pack_type: HomeworkPackKind;
  status: HomeworkPackStatus | 'not_generated';
  completed_at: string | null;
}

export interface CourseDashboardStudentRow {
  student_id: string;
  first_name: string;
  full_name: string;
  learning_band: LearningBand;
  current_streak: number;
  total_stars: number;
  days_practiced: number;
  friday_quiz_score: number | null;
  active_alerts_count: number;
  has_weekly_token: boolean;
  days: DashboardDayCell[];
}

export interface CourseHomeworkDashboardResponse {
  course_id: string;
  course_code: string;
  course_name: string;
  weekly_log_id: string;
  week_start_date: string;
  students: CourseDashboardStudentRow[];
  alerts: TeacherAlert[];
}

export interface MirrorAttempt {
  id: string;
  exercise_id: string;
  curriculum_item_id: string | null;
  student_answer_json: Record<string, unknown>;
  is_correct: boolean;
  attempt_number: number;
  response_time_ms: number;
  created_at: string;
}

export interface FridayQuizTopicOutcome {
  curriculum_item_id: string | null;
  curriculum_item_code: string;
  title: string;
  accuracy_pct: number;
  correct_attempts: number;
  total_attempts: number;
}

export interface FridayQuizResult {
  total_score_pct: number;
  correct_count: number;
  total_count: number;
  lo_que_dominas: FridayQuizTopicOutcome[];
  lo_que_repasar: FridayQuizTopicOutcome[];
}

export interface MirrorExerciseRaw {
  exercise_id: string;
  archetype: string;
  curriculum_item_code: string;
  difficulty_band?: string;
  prompt: string;
  hint?: string;
  explanation?: string | null;
  instruction_es?: string | null;
  positive_feedback?: string;
  audio_text?: string | null;
  options?: string[];
  correct_option_index?: number;
  sentence_template?: string;
  word_bank?: string[];
  accepted_answers?: string[];
  scrambled_tokens?: string[];
  accepted_sentences?: string[];
  speaker_name?: string;
  speaker_line?: string;
  text?: string;
  [key: string]: unknown;
}

export interface MirrorPack {
  id: string;
  pack_type: HomeworkPackKind;
  day_index: number;
  target_date: string;
  band_snapshot: LearningBand;
  pack_title: string;
  estimated_minutes: number;
  status: HomeworkPackStatus;
  completed_at: string | null;
  prompt_version: string | null;
  model_used: string | null;
  exercises_json: MirrorExerciseRaw[];
  friday_quiz_result: FridayQuizResult | null;
  attempts: MirrorAttempt[];
}

export interface MirrorConceptMastery {
  curriculum_item_id: string;
  curriculum_item_code: string;
  curriculum_item_title: string;
  mastery_score: number;
  status_color: MasteryStatusColor;
  consecutive_correct: number;
  total_attempts: number;
  total_errors: number;
  interval_days: number;
  next_review_at: string;
  last_practiced_at: string | null;
}

export interface StudentMirrorViewResponse {
  course_id: string;
  weekly_log_id: string;
  week_start_date: string;
  student_id: string;
  first_name: string;
  full_name: string;
  learning_band: LearningBand;
  current_streak: number;
  longest_streak: number;
  total_stars: number;
  badges: string[];
  packs: MirrorPack[];
  srs_mastery: MirrorConceptMastery[];
}

export interface FamilySummaryBlocks {
  what_we_worked_on: string;
  effort_and_consistency: string;
  strengths_and_next_steps: string;
  home_tip_2min: string;
}

export interface WeeklyFamilySummaryTeacher {
  id: string;
  student_id: string;
  student_first_name: string;
  student_full_name: string;
  parent_emails?: string[];
  weekly_log_id: string;
  week_start_date: string;
  status: FamilySummaryStatus;
  summary_json: FamilySummaryBlocks;
  teacher_edited_json: FamilySummaryBlocks | null;
  effective_summary: FamilySummaryBlocks;
  prompt_version: string | null;
  model_used: string | null;
  sent_at: string | null;
  opened_at: string | null;
  open_count: number;
  created_at: string;
  updated_at: string;
}

export interface WeeklyFamilySummaryUpdatePayload {
  teacher_edited_json?: FamilySummaryBlocks | null;
  status?: 'draft' | 'approved';
}

export interface WeeklyFamilySummarySendPayload {
  recipient_email?: string | null;
}

export interface WeeklyFamilySummarySendResponse {
  summary: WeeklyFamilySummaryTeacher;
  share_token: string;
  share_url: string;
  whatsapp_text: string;
  email_sent: boolean;
  delivery_channel: string;
  delivery_detail: string;
}

export interface PublicFamilyReportResponse {
  student_first_name: string;
  level_name: string;
  course_name: string;
  week_label: string;
  week_start_date: string;
  days_practiced: number;
  total_minutes: number;
  current_streak: number;
  friday_quiz_score: number | null;
  summary: FamilySummaryBlocks;
  opened_at: string;
  open_count: number;
}

export interface StudentWeeklyLinkResponse {
  course_id: string;
  student_id: string;
  weekly_log_id: string;
  token: string;
  share_url: string;
  expires_at: string;
}

export interface TeacherHomeworkPackItem {
  id: string;
  student_id: string;
  student_first_name: string;
  student_full_name: string;
  weekly_log_id: string | null;
  course_id: string | null;
  pack_type: HomeworkPackKind;
  day_index: number;
  target_date: string;
  band_snapshot: LearningBand;
  pack_title: string;
  estimated_minutes: number;
  status: HomeworkPackStatus;
  completed_at: string | null;
  prompt_version: string | null;
  model_used: string | null;
  exercises_json: MirrorExerciseRaw[];
  attempts_count: number;
  updated_at: string;
}

export interface CourseGeneratedPacksResponse {
  course_id: string;
  course_code: string;
  course_name: string;
  weekly_log_id: string;
  week_start_date: string;
  packs: TeacherHomeworkPackItem[];
}

export interface HomeworkPackUpdatePayload {
  pack_title?: string;
  estimated_minutes?: number;
  exercises: MirrorExerciseRaw[];
  apply_to_matching_band?: boolean;
}

export interface HomeworkPackUpdateResponse {
  pack: TeacherHomeworkPackItem;
  updated_pack_ids: string[];
  skipped_started_pack_ids: string[];
}
