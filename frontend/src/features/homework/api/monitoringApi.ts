import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
  resolveApiBaseUrl,
} from './homeworkApi';
import type {
  CourseGeneratedPacksResponse,
  CourseHomeworkDashboardResponse,
  FamilySummaryStatus,
  HomeworkPackUpdatePayload,
  HomeworkPackUpdateResponse,
  PublicFamilyReportResponse,
  StudentMirrorViewResponse,
  StudentWeeklyLinkResponse,
  TeacherAlert,
  WeeklyFamilySummarySendPayload,
  WeeklyFamilySummarySendResponse,
  WeeklyFamilySummaryTeacher,
  WeeklyFamilySummaryUpdatePayload,
} from '../types/monitoring';
import { getCurrentMondayIsoDate } from '../utils/weekUtils';

export interface ReinforcementCreatePayload {
  curriculum_item_ids: string[];
  exercise_count: number;
  teacher_note?: string | null;
  due_date?: string | null;
}

export interface ReinforcementPackSummary {
  id: string;
  course_id: string;
  student_id: string;
  pack_title: string;
  status: 'pending' | 'ready' | 'in_progress' | 'completed' | 'failed';
  exercise_count: number;
  teacher_note: string | null;
  due_date: string | null;
  target_date: string;
  created_at: string;
  completed_at: string | null;
}

export interface HomeworkMonitoringApiClient {
  readonly mode: 'http' | 'dev_preview';
  getCourseDashboard(
    courseId: string,
    weeklyLogId?: string,
  ): Promise<CourseHomeworkDashboardResponse>;
  getStudentMirror(
    courseId: string,
    studentId: string,
    weeklyLogId?: string,
  ): Promise<StudentMirrorViewResponse>;
  listAlerts(params?: {
    courseId?: string;
    weeklyLogId?: string;
    includeResolved?: boolean;
  }): Promise<TeacherAlert[]>;
  resolveAlert(alertId: string): Promise<TeacherAlert>;
  listFamilySummaries(params?: {
    courseId?: string;
    weeklyLogId?: string;
    status?: FamilySummaryStatus;
  }): Promise<WeeklyFamilySummaryTeacher[]>;
  updateFamilySummary(
    summaryId: string,
    payload: WeeklyFamilySummaryUpdatePayload,
  ): Promise<WeeklyFamilySummaryTeacher>;
  sendFamilySummary(
    summaryId: string,
    payload?: WeeklyFamilySummarySendPayload,
  ): Promise<WeeklyFamilySummarySendResponse>;
  getPublicFamilyReport(shareToken: string): Promise<PublicFamilyReportResponse>;
  issueStudentWeeklyLink(
    courseId: string,
    studentId: string,
    weeklyLogId?: string,
  ): Promise<StudentWeeklyLinkResponse>;
  createStudentReinforcement?(
    courseId: string,
    studentId: string,
    payload: ReinforcementCreatePayload,
  ): Promise<ReinforcementPackSummary>;
  listStudentReinforcements?(
    courseId: string,
    studentId: string,
  ): Promise<ReinforcementPackSummary[]>;
  listCourseGeneratedPacks?(
    courseId: string,
    params?: { weeklyLogId?: string; dayIndex?: number },
  ): Promise<CourseGeneratedPacksResponse>;
  updateHomeworkPack?(
    packId: string,
    payload: HomeworkPackUpdatePayload,
  ): Promise<HomeworkPackUpdateResponse>;
}

export interface HttpMonitoringClientOptions {
  baseUrl?: string;
  getToken?: () => string | null;
  fetchImpl?: typeof fetch;
}

export class HttpHomeworkMonitoringApiClient
  implements HomeworkMonitoringApiClient
{
  public readonly mode = 'http' as const;
  private readonly baseUrl: string;
  private readonly getToken: () => string | null;
  private readonly fetchImpl: typeof fetch;

  constructor(options: HttpMonitoringClientOptions = {}) {
    const raw = (options.baseUrl ?? resolveApiBaseUrl()).replace(/\/+$/, '');
    this.baseUrl = raw.endsWith('/api/v1') ? raw : `${raw}/api/v1`;
    this.getToken = options.getToken ?? getStoredAccessToken;
    this.fetchImpl = options.fetchImpl ?? globalThis.fetch.bind(globalThis);
  }

  private async request<T>(
    path: string,
    init: RequestInit,
    requireAuth: boolean,
  ): Promise<T> {
    const headers: Record<string, string> = {
      Accept: 'application/json',
    };
    if (init.body !== undefined) {
      headers['Content-Type'] = 'application/json';
    }
    if (requireAuth) {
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
        'No se pudo conectar con el servidor de Get Idiomas.',
      );
    }

    const rawText = await response.text();
    let parsed: unknown = null;
    if (rawText) {
      try {
        parsed = JSON.parse(rawText);
      } catch {
        parsed = null;
      }
    }

    if (!response.ok) {
      throw parseHomeworkApiError(response.status, parsed);
    }
    return parsed as T;
  }

  public async getCourseDashboard(
    courseId: string,
    weeklyLogId?: string,
  ): Promise<CourseHomeworkDashboardResponse> {
    const q = weeklyLogId
      ? `?weekly_log_id=${encodeURIComponent(weeklyLogId)}`
      : '';
    return this.request<CourseHomeworkDashboardResponse>(
      `/homework/courses/${encodeURIComponent(courseId)}/dashboard${q}`,
      { method: 'GET' },
      true,
    );
  }

  public async getStudentMirror(
    courseId: string,
    studentId: string,
    weeklyLogId?: string,
  ): Promise<StudentMirrorViewResponse> {
    const q = weeklyLogId
      ? `?weekly_log_id=${encodeURIComponent(weeklyLogId)}`
      : '';
    return this.request<StudentMirrorViewResponse>(
      `/homework/courses/${encodeURIComponent(courseId)}/students/${encodeURIComponent(studentId)}/mirror${q}`,
      { method: 'GET' },
      true,
    );
  }

  public async listAlerts(params?: {
    courseId?: string;
    weeklyLogId?: string;
    includeResolved?: boolean;
  }): Promise<TeacherAlert[]> {
    const search = new URLSearchParams();
    if (params?.courseId) search.set('course_id', params.courseId);
    if (params?.weeklyLogId) search.set('weekly_log_id', params.weeklyLogId);
    if (params?.includeResolved) search.set('include_resolved', 'true');
    const qs = search.toString() ? `?${search.toString()}` : '';
    return this.request<TeacherAlert[]>(`/homework/alerts${qs}`, { method: 'GET' }, true);
  }

  public async resolveAlert(alertId: string): Promise<TeacherAlert> {
    return this.request<TeacherAlert>(
      `/homework/alerts/${encodeURIComponent(alertId)}/resolve`,
      { method: 'PATCH' },
      true,
    );
  }

  public async listFamilySummaries(params?: {
    courseId?: string;
    weeklyLogId?: string;
    status?: FamilySummaryStatus;
  }): Promise<WeeklyFamilySummaryTeacher[]> {
    const search = new URLSearchParams();
    if (params?.courseId) search.set('course_id', params.courseId);
    if (params?.weeklyLogId) search.set('weekly_log_id', params.weeklyLogId);
    if (params?.status) search.set('status', params.status);
    const qs = search.toString() ? `?${search.toString()}` : '';
    return this.request<WeeklyFamilySummaryTeacher[]>(
      `/homework/family-summaries${qs}`,
      { method: 'GET' },
      true,
    );
  }

  public async updateFamilySummary(
    summaryId: string,
    payload: WeeklyFamilySummaryUpdatePayload,
  ): Promise<WeeklyFamilySummaryTeacher> {
    return this.request<WeeklyFamilySummaryTeacher>(
      `/homework/family-summaries/${encodeURIComponent(summaryId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      true,
    );
  }

  public async sendFamilySummary(
    summaryId: string,
    payload: WeeklyFamilySummarySendPayload = {},
  ): Promise<WeeklyFamilySummarySendResponse> {
    return this.request<WeeklyFamilySummarySendResponse>(
      `/homework/family-summaries/${encodeURIComponent(summaryId)}/send`,
      { method: 'POST', body: JSON.stringify(payload) },
      true,
    );
  }

  public async getPublicFamilyReport(
    shareToken: string,
  ): Promise<PublicFamilyReportResponse> {
    return this.request<PublicFamilyReportResponse>(
      `/homework/family-report/${encodeURIComponent(shareToken)}`,
      { method: 'GET' },
      false,
    );
  }

  public async issueStudentWeeklyLink(
    courseId: string,
    studentId: string,
    weeklyLogId?: string,
  ): Promise<StudentWeeklyLinkResponse> {
    const q = weeklyLogId
      ? `?weekly_log_id=${encodeURIComponent(weeklyLogId)}`
      : '';
    return this.request<StudentWeeklyLinkResponse>(
      `/homework/courses/${encodeURIComponent(courseId)}/students/${encodeURIComponent(studentId)}/weekly-link${q}`,
      { method: 'POST' },
      true,
    );
  }

  public async createStudentReinforcement(
    courseId: string,
    studentId: string,
    payload: ReinforcementCreatePayload,
  ): Promise<ReinforcementPackSummary> {
    return this.request<ReinforcementPackSummary>(
      `/homework/courses/${encodeURIComponent(courseId)}/students/${encodeURIComponent(studentId)}/reinforcements`,
      { method: 'POST', body: JSON.stringify(payload) },
      true,
    );
  }

  public async listStudentReinforcements(
    courseId: string,
    studentId: string,
  ): Promise<ReinforcementPackSummary[]> {
    return this.request<ReinforcementPackSummary[]>(
      `/homework/courses/${encodeURIComponent(courseId)}/students/${encodeURIComponent(studentId)}/reinforcements`,
      { method: 'GET' },
      true,
    );
  }

  public async listCourseGeneratedPacks(
    courseId: string,
    params?: { weeklyLogId?: string; dayIndex?: number },
  ): Promise<CourseGeneratedPacksResponse> {
    const qs = new URLSearchParams();
    if (params?.weeklyLogId) qs.set('weekly_log_id', params.weeklyLogId);
    if (params?.dayIndex !== undefined)
      qs.set('day_index', String(params.dayIndex));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return this.request<CourseGeneratedPacksResponse>(
      `/homework/courses/${encodeURIComponent(courseId)}/packs${suffix}`,
      { method: 'GET' },
      true,
    );
  }

  public async updateHomeworkPack(
    packId: string,
    payload: HomeworkPackUpdatePayload,
  ): Promise<HomeworkPackUpdateResponse> {
    return this.request<HomeworkPackUpdateResponse>(
      `/homework/packs/${encodeURIComponent(packId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      true,
    );
  }
}

// ---------------------------------------------------------------------------
// DEV-only preview monitoring client (disabled in production builds)
// ---------------------------------------------------------------------------

function addDays(iso: string, days: number): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
}

export class DevPreviewHomeworkMonitoringApiClient
  implements HomeworkMonitoringApiClient
{
  public readonly mode = 'dev_preview' as const;
  private readonly weekStart = getCurrentMondayIsoDate();
  private readonly courseId = '22222222-2222-4222-8222-222222222201';
  private readonly logId = '77777777-7777-4777-8777-777777777701';
  private openCount = 0;

  private alerts: TeacherAlert[] = [
    {
      id: 'alert-group-1',
      course_id: this.courseId,
      weekly_log_id: this.logId,
      student_id: null,
      student_first_name: null,
      curriculum_item_id: 'item-mustnt',
      curriculum_item_code: 'GET3-U4-MUSTNT',
      alert_type: 'high_error_group',
      severity: 'high',
      message:
        "El 66.7% de la clase (2/3) falló 'Mustn't vs Don't have to'. Recomendado repasar en clase.",
      payload_json: { failing_students_count: 2, class_size: 3, class_error_pct: 66.7 },
      resolved_at: null,
      resolved_by: null,
      created_at: new Date().toISOString(),
    },
    {
      id: 'alert-inactive-1',
      course_id: this.courseId,
      weekly_log_id: this.logId,
      student_id: 'stu-hugo',
      student_first_name: 'Hugo',
      curriculum_item_id: null,
      curriculum_item_code: null,
      alert_type: 'inactive_student',
      severity: 'warning',
      message: 'Hugo lleva 0 días practicados a mitad de semana.',
      payload_json: { days_practiced: 0 },
      resolved_at: null,
      resolved_by: null,
      created_at: new Date().toISOString(),
    },
  ];

  private summaries: WeeklyFamilySummaryTeacher[] = [
    {
      id: 'sum-lucas',
      student_id: 'stu-lucas',
      student_first_name: 'Lucas',
      student_full_name: 'Lucas Martín',
      weekly_log_id: this.logId,
      week_start_date: this.weekStart,
      status: 'sent',
      summary_json: {
        what_we_worked_on:
          "En GET 3 esta semana hemos practicado normas (mustn't vs don't have to) y peticiones educadas en la tienda.",
        effort_and_consistency:
          '¡Semana fantástica de constancia! Lucas ha practicado 5 días (42 min en total) y mantiene una racha de 5 días.',
        strengths_and_next_steps:
          "En el Mini-Quiz del viernes obtuvo 90%. Ya domina Shop Talk y reforzaremos automáticamente mustn't vs don't have to.",
        home_tip_2min:
          "En la cena, pregúntale a Lucas dos cosas que mustn't hacer en casa y dos que doesn't have to hacer el sábado.",
      },
      teacher_edited_json: null,
      effective_summary: {
        what_we_worked_on:
          "En GET 3 esta semana hemos practicado normas (mustn't vs don't have to) y peticiones educadas en la tienda.",
        effort_and_consistency:
          '¡Semana fantástica de constancia! Lucas ha practicado 5 días (42 min en total) y mantiene una racha de 5 días.',
        strengths_and_next_steps:
          "En el Mini-Quiz del viernes obtuvo 90%. Ya domina Shop Talk y reforzaremos automáticamente mustn't vs don't have to.",
        home_tip_2min:
          "En la cena, pregúntale a Lucas dos cosas que mustn't hacer en casa y dos que doesn't have to hacer el sábado.",
      },
      prompt_version: 'fam_sum_v1.0',
      model_used: 'mock',
      sent_at: new Date().toISOString(),
      opened_at: new Date().toISOString(),
      open_count: 2,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    },
    {
      id: 'sum-hugo',
      student_id: 'stu-hugo',
      student_first_name: 'Hugo',
      student_full_name: 'Hugo Sánchez',
      weekly_log_id: this.logId,
      week_start_date: this.weekStart,
      status: 'draft',
      summary_json: {
        what_we_worked_on:
          "En GET 3 esta semana hemos practicado normas (mustn't vs don't have to) y peticiones educadas en la tienda.",
        effort_and_consistency:
          'Esta semana Hugo no ha podido conectarse a las tandas cortas; ¡no pasa nada! Retomar con 5 minutos al día le ayudará con calma.',
        strengths_and_next_steps:
          'La próxima semana retomaremos estos contenidos poco a poco con ejercicios breves adaptados a su ritmo.',
        home_tip_2min:
          "Jugad 2 minutos a la tienda en la merienda: pídele a Hugo que diga 'Can I have some..., please?'.",
      },
      teacher_edited_json: null,
      effective_summary: {
        what_we_worked_on:
          "En GET 3 esta semana hemos practicado normas (mustn't vs don't have to) y peticiones educadas en la tienda.",
        effort_and_consistency:
          'Esta semana Hugo no ha podido conectarse a las tandas cortas; ¡no pasa nada! Retomar con 5 minutos al día le ayudará con calma.',
        strengths_and_next_steps:
          'La próxima semana retomaremos estos contenidos poco a poco con ejercicios breves adaptados a su ritmo.',
        home_tip_2min:
          "Jugad 2 minutos a la tienda en la merienda: pídele a Hugo que diga 'Can I have some..., please?'.",
      },
      prompt_version: 'fam_sum_v1.0',
      model_used: 'mock',
      sent_at: null,
      opened_at: null,
      open_count: 0,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    },
  ];

  public async getCourseDashboard(): Promise<CourseHomeworkDashboardResponse> {
    const mkDays = (completedUpTo: number) =>
      [1, 2, 3, 4, 5].map((dayIndex) => ({
        day_index: dayIndex,
        target_date: addDays(this.weekStart, dayIndex - 1),
        pack_id: dayIndex <= completedUpTo ? `pack-${dayIndex}` : null,
        pack_type: (dayIndex === 5 ? 'friday_quiz' : 'daily') as
          | 'daily'
          | 'friday_quiz',
        status: (dayIndex <= completedUpTo ? 'completed' : 'not_generated') as
          | 'completed'
          | 'not_generated',
        completed_at: dayIndex <= completedUpTo ? new Date().toISOString() : null,
      }));

    return {
      course_id: this.courseId,
      course_code: 'GET3-MON-1740',
      course_name: 'GET 3 Monday 17:40 (Piloto)',
      weekly_log_id: this.logId,
      week_start_date: this.weekStart,
      students: [
        {
          student_id: 'stu-lucas',
          first_name: 'Lucas',
          full_name: 'Lucas Martín',
          learning_band: 'core',
          current_streak: 5,
          total_stars: 46,
          days_practiced: 5,
          friday_quiz_score: 90,
          active_alerts_count: 0,
          has_weekly_token: true,
          days: mkDays(5),
        },
        {
          student_id: 'stu-mia',
          first_name: 'Mia',
          full_name: 'Mia Romero',
          learning_band: 'support',
          current_streak: 3,
          total_stars: 28,
          days_practiced: 3,
          friday_quiz_score: 70,
          active_alerts_count: 0,
          has_weekly_token: true,
          days: mkDays(3),
        },
        {
          student_id: 'stu-hugo',
          first_name: 'Hugo',
          full_name: 'Hugo Sánchez',
          learning_band: 'plus',
          current_streak: 0,
          total_stars: 10,
          days_practiced: 0,
          friday_quiz_score: null,
          active_alerts_count: this.alerts.filter(
            (a) => a.student_id === 'stu-hugo' && a.resolved_at === null,
          ).length,
          has_weekly_token: true,
          days: mkDays(0),
        },
      ],
      alerts: this.alerts.filter((a) => a.resolved_at === null),
    };
  }

  public async getStudentMirror(
    _courseId: string,
    studentId: string,
  ): Promise<StudentMirrorViewResponse> {
    const nameMap: Record<string, { first: string; full: string; band: 'support' | 'core' | 'plus' }> = {
      'stu-lucas': { first: 'Lucas', full: 'Lucas Martín', band: 'core' },
      'stu-mia': { first: 'Mia', full: 'Mia Romero', band: 'support' },
      'stu-hugo': { first: 'Hugo', full: 'Hugo Sánchez', band: 'plus' },
    };
    const meta = nameMap[studentId] ?? nameMap['stu-lucas'];

    return {
      course_id: this.courseId,
      weekly_log_id: this.logId,
      week_start_date: this.weekStart,
      student_id: studentId,
      first_name: meta.first,
      full_name: meta.full,
      learning_band: meta.band,
      current_streak: 5,
      longest_streak: 7,
      total_stars: 46,
      badges: ['Primer paso', '3 días seguidos', 'Sin rendirse', 'Campeón del viernes'],
      packs: [
        {
          id: 'pack-day-1',
          pack_type: 'daily',
          day_index: 1,
          target_date: this.weekStart,
          band_snapshot: meta.band,
          pack_title: 'GET 3 — Daily Practice (Day 1)',
          estimated_minutes: 8,
          status: 'completed',
          completed_at: new Date().toISOString(),
          prompt_version: 'hw_gen_v1.0',
          model_used: 'gemini-3.5-flash',
          friday_quiz_result: null,
          exercises_json: [
            {
              exercise_id: 'ex-1',
              archetype: 'fill_blank_bank',
              curriculum_item_code: 'GET3-U4-MUSTNT',
              prompt: 'Complete the school rule: You ___ shout in the library.',
              hint: "Not allowed = mustn't.",
              sentence_template: 'You ___ shout in the library.',
              accepted_answers: ["mustn't", 'must not'],
            },
            {
              exercise_id: 'ex-2',
              archetype: 'multiple_choice',
              curriculum_item_code: 'GET3-BM1-REQUESTS-OFFERS',
              prompt: 'Choose the polite shop request.',
              hint: "Use 'Can I have ... please?'",
              options: ['Can I have some apples, please?', 'Give me apples!'],
              correct_option_index: 0,
            },
          ],
          attempts: [
            {
              id: 'att-1',
              exercise_id: 'ex-1',
              curriculum_item_id: 'item-mustnt',
              student_answer_json: { answer_text: "don't have to" },
              is_correct: false,
              attempt_number: 1,
              response_time_ms: 3400,
              created_at: new Date().toISOString(),
            },
            {
              id: 'att-2',
              exercise_id: 'ex-1',
              curriculum_item_id: 'item-mustnt',
              student_answer_json: { answer_text: "mustn't" },
              is_correct: true,
              attempt_number: 2,
              response_time_ms: 2100,
              created_at: new Date().toISOString(),
            },
            {
              id: 'att-3',
              exercise_id: 'ex-2',
              curriculum_item_id: 'item-shop',
              student_answer_json: { selected_option_index: 0 },
              is_correct: true,
              attempt_number: 1,
              response_time_ms: 1900,
              created_at: new Date().toISOString(),
            },
          ],
        },
      ],
      srs_mastery: [
        {
          curriculum_item_id: 'item-mustnt',
          curriculum_item_code: 'GET3-U4-MUSTNT',
          curriculum_item_title: "Mustn't vs Don't have to",
          mastery_score: 42,
          status_color: 'red',
          consecutive_correct: 0,
          total_attempts: 5,
          total_errors: 3,
          interval_days: 1,
          next_review_at: new Date().toISOString(),
          last_practiced_at: new Date().toISOString(),
        },
        {
          curriculum_item_id: 'item-some-any',
          curriculum_item_code: 'GET3-U2-SOME-ANY',
          curriculum_item_title: 'There is/are + some/any',
          mastery_score: 68,
          status_color: 'amber',
          consecutive_correct: 1,
          total_attempts: 4,
          total_errors: 1,
          interval_days: 2,
          next_review_at: new Date().toISOString(),
          last_practiced_at: new Date().toISOString(),
        },
        {
          curriculum_item_id: 'item-shop',
          curriculum_item_code: 'GET3-BM1-REQUESTS-OFFERS',
          curriculum_item_title: 'Shop Talk: Polite Requests',
          mastery_score: 92,
          status_color: 'green',
          consecutive_correct: 4,
          total_attempts: 5,
          total_errors: 0,
          interval_days: 14,
          next_review_at: new Date().toISOString(),
          last_practiced_at: new Date().toISOString(),
        },
      ],
    };
  }

  public async listAlerts(): Promise<TeacherAlert[]> {
    return [...this.alerts];
  }

  public async resolveAlert(alertId: string): Promise<TeacherAlert> {
    this.alerts = this.alerts.map((a) =>
      a.id === alertId
        ? { ...a, resolved_at: new Date().toISOString(), resolved_by: 'teacher-demo' }
        : a,
    );
    const updated = this.alerts.find((a) => a.id === alertId);
    if (!updated) {
      throw new HomeworkApiError(404, 'RESOURCE_NOT_FOUND', 'Alerta no encontrada.');
    }
    return updated;
  }

  public async listFamilySummaries(): Promise<WeeklyFamilySummaryTeacher[]> {
    return this.summaries.map((s) => ({ ...s }));
  }

  public async updateFamilySummary(
    summaryId: string,
    payload: WeeklyFamilySummaryUpdatePayload,
  ): Promise<WeeklyFamilySummaryTeacher> {
    this.summaries = this.summaries.map((s) => {
      if (s.id !== summaryId) return s;
      const edited =
        payload.teacher_edited_json !== undefined
          ? payload.teacher_edited_json
          : s.teacher_edited_json;
      return {
        ...s,
        teacher_edited_json: edited,
        effective_summary: edited ?? s.summary_json,
        status: payload.status ?? s.status,
        updated_at: new Date().toISOString(),
      };
    });
    const found = this.summaries.find((s) => s.id === summaryId);
    if (!found) {
      throw new HomeworkApiError(404, 'RESOURCE_NOT_FOUND', 'Resumen no encontrado.');
    }
    return found;
  }

  public async sendFamilySummary(
    summaryId: string,
  ): Promise<WeeklyFamilySummarySendResponse> {
    const updated = await this.updateFamilySummary(summaryId, { status: 'approved' });
    updated.status = 'sent';
    updated.sent_at = new Date().toISOString();
    const token = 'demo';
    const shareUrl = `${typeof window !== 'undefined' ? window.location.origin : 'http://localhost:5173'}/family-report/${token}`;
    const eff = updated.effective_summary;
    const whatsappText =
      `Resumen semanal de inglés de ${updated.student_first_name} (GET 3):\n\n` +
      `• Qué hemos trabajado: ${eff.what_we_worked_on}\n` +
      `• Constancia: ${eff.effort_and_consistency}\n` +
      `• Fortalezas y siguientes pasos: ${eff.strengths_and_next_steps}\n` +
      `• Idea de 2 min en casa: ${eff.home_tip_2min}\n\n` +
      `Ver informe completo: ${shareUrl}`;

    return {
      summary: updated,
      share_token: token,
      share_url: shareUrl,
      whatsapp_text: whatsappText,
      email_sent: false,
      delivery_channel: 'dev_preview',
      delivery_detail: 'Enlace y texto WhatsApp listos (modo preview local).',
    };
  }

  public async getPublicFamilyReport(
    shareToken: string,
  ): Promise<PublicFamilyReportResponse> {
    if (shareToken === 'invalid') {
      throw new HomeworkApiError(
        404,
        'RESOURCE_NOT_FOUND',
        'Informe familiar no encontrado o enlace caducado.',
      );
    }
    this.openCount += 1;
    const nowIso = new Date().toISOString();
    if (this.summaries[0]) {
      this.summaries[0] = {
        ...this.summaries[0],
        opened_at: this.summaries[0].opened_at ?? nowIso,
        open_count: this.openCount,
      };
    }
    return {
      student_first_name: 'Lucas',
      level_name: 'GET 3 — Team Up Now 3',
      course_name: 'GET 3 Monday 17:40 (Piloto)',
      week_label: 'Semana actual',
      week_start_date: this.weekStart,
      days_practiced: 5,
      total_minutes: 42,
      current_streak: 5,
      friday_quiz_score: 90,
      summary: this.summaries[0].effective_summary,
      opened_at: nowIso,
      open_count: this.openCount,
    };
  }

  public async issueStudentWeeklyLink(
    courseId: string,
    studentId: string,
    weeklyLogId?: string,
  ): Promise<StudentWeeklyLinkResponse> {
    const token = `test-weekly-${studentId}`;
    return {
      course_id: courseId,
      student_id: studentId,
      weekly_log_id: weeklyLogId ?? this.logId,
      token,
      share_url: `http://localhost:3000/hw/${token}`,
      expires_at: new Date(Date.now() + 7 * 86400_000).toISOString(),
    };
  }
}

export function resolveMonitoringApiClient(): HomeworkMonitoringApiClient {
  return new HttpHomeworkMonitoringApiClient();
}
