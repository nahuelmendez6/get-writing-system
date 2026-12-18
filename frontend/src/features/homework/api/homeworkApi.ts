import type {
  CourseEnrollmentTeacher,
  CourseRosterResponse,
  CurriculumProfileSummary,
  CurriculumProfileTree,
  HomeworkCourseOption,
  LearningBandUpdatePayload,
  SeasonalPeriodType,
  SeasonalPlan,
  SeasonalPlanUpsertPayload,
  StandardApiErrorPayload,
  WeeklyClassLog,
  WeeklyClassLogCreatePayload,
  WeeklyClassLogPublishPayload,
  WeeklyClassLogPublishResponse,
  WeeklyClassLogUpdatePayload,
} from '../types/homework';

export const ACCESS_TOKEN_STORAGE_KEY = 'get_access_token';

/**
 * Typed error wrapping FastAPI's StandardErrorResponse (HW-BE-02).
 */
export class HomeworkApiError extends Error {
  public readonly status: number;
  public readonly errorCode: string;
  public readonly details: Record<string, unknown>;

  constructor(
    status: number,
    errorCode: string,
    message: string,
    details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = 'HomeworkApiError';
    this.status = status;
    this.errorCode = errorCode;
    this.details = details;
  }
}

export interface HomeworkApiClient {
  readonly mode: 'http' | 'dev_preview';
  listProfiles(): Promise<CurriculumProfileSummary[]>;
  getProfileTree(
    profileId: string,
    courseId?: string,
  ): Promise<CurriculumProfileTree>;
  getCourseRoster(courseId: string): Promise<CourseRosterResponse>;
  updateStudentBand(
    courseId: string,
    studentId: string,
    payload: LearningBandUpdatePayload,
  ): Promise<CourseEnrollmentTeacher>;
  createWeeklyLog(payload: WeeklyClassLogCreatePayload): Promise<WeeklyClassLog>;
  listWeeklyLogs(courseId: string): Promise<WeeklyClassLog[]>;
  getWeeklyLog(logId: string): Promise<WeeklyClassLog>;
  updateWeeklyLog(
    logId: string,
    payload: WeeklyClassLogUpdatePayload,
  ): Promise<WeeklyClassLog>;
  publishWeeklyLog(
    logId: string,
    payload?: WeeklyClassLogPublishPayload,
  ): Promise<WeeklyClassLogPublishResponse>;
  listTeacherCourses?(): Promise<HomeworkCourseOption[]>;
  upsertSeasonalPlan?(payload: SeasonalPlanUpsertPayload): Promise<SeasonalPlan>;
  listSeasonalPlans?(params?: {
    courseId?: string;
    curriculumProfileId?: string;
    periodType?: SeasonalPeriodType;
  }): Promise<SeasonalPlan[]>;
}

function isStandardErrorPayload(value: unknown): value is StandardApiErrorPayload {
  if (typeof value !== 'object' || value === null || !('detail' in value)) {
    return false;
  }
  const detail = (value as { detail: unknown }).detail;
  return (
    typeof detail === 'object' &&
    detail !== null &&
    typeof (detail as { error_code?: unknown }).error_code === 'string' &&
    typeof (detail as { message?: unknown }).message === 'string'
  );
}

/**
 * Parse HTTP error responses from FastAPI into a uniform HomeworkApiError.
 */
export function parseHomeworkApiError(
  status: number,
  body: unknown,
): HomeworkApiError {
  if (isStandardErrorPayload(body)) {
    return new HomeworkApiError(
      status,
      body.detail.error_code,
      body.detail.message,
      body.detail.details ?? {},
    );
  }

  if (status === 401) {
    return new HomeworkApiError(
      401,
      'UNAUTHORIZED',
      'Your session has expired or you are not authenticated. Please log in again.',
    );
  }
  if (status === 403) {
    return new HomeworkApiError(
      403,
      'FORBIDDEN',
      'You do not have permission to access this course or teacher action.',
    );
  }
  if (status === 404) {
    return new HomeworkApiError(
      404,
      'RESOURCE_NOT_FOUND',
      'The requested resource does not exist or has been deleted.',
    );
  }
  if (status === 409) {
    return new HomeworkApiError(
      409,
      'CONFLICT',
      'State conflict: check whether the week already exists or if items still need to be selected.',
    );
  }
  if (status === 422) {
    return new HomeworkApiError(
      422,
      'VALIDATION_ERROR',
      'There are validation errors in the submitted data.',
    );
  }

  return new HomeworkApiError(
    status,
    `HTTP_${status}`,
    'Could not complete the operation with the AI Homework server.',
  );
}

export interface HttpHomeworkClientOptions {
  baseUrl: string;
  getToken: () => string | null;
  fetchImpl?: typeof fetch;
}

/**
 * Production HTTP client talking strictly to backend /api/v1/homework/* endpoints.
 * Never contacts ai_service or LLM providers directly.
 */
export class HttpHomeworkApiClient implements HomeworkApiClient {
  public readonly mode = 'http' as const;
  private readonly baseUrl: string;
  private readonly getToken: () => string | null;
  private readonly fetchImpl: typeof fetch;

  constructor(options: HttpHomeworkClientOptions) {
    const clean = options.baseUrl.replace(/\/+$/, '');
    this.baseUrl = clean.endsWith('/api/v1')
      ? clean.slice(0, -'/api/v1'.length)
      : clean;
    this.getToken = options.getToken;
    this.fetchImpl = options.fetchImpl ?? fetch.bind(globalThis);
  }

  private async request<T>(
    path: string,
    init: RequestInit = {},
  ): Promise<T> {
    const token = this.getToken();
    const headers: Record<string, string> = {
      Accept: 'application/json',
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
    };
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    let response: Response;
    try {
      response = await this.fetchImpl(`${this.baseUrl}${path}`, {
        ...init,
        headers: {
          ...headers,
          ...(init.headers as Record<string, string> | undefined),
        },
      });
    } catch {
      throw new HomeworkApiError(
        0,
        'NETWORK_ERROR',
        'Could not connect to the server. Please check your connection and try again.',
      );
    }

    let parsedBody: unknown = null;
    const contentType = response.headers.get('content-type') ?? '';
    if (contentType.includes('application/json')) {
      try {
        parsedBody = await response.json();
      } catch {
        parsedBody = null;
      }
    }

    if (!response.ok) {
      throw parseHomeworkApiError(response.status, parsedBody);
    }

    return parsedBody as T;
  }

  public listProfiles(): Promise<CurriculumProfileSummary[]> {
    return this.request<CurriculumProfileSummary[]>(
      '/api/v1/homework/curriculum/profiles',
    );
  }

  public getProfileTree(
    profileId: string,
    courseId?: string,
  ): Promise<CurriculumProfileTree> {
    const query = courseId
      ? `?course_id=${encodeURIComponent(courseId)}`
      : '';
    return this.request<CurriculumProfileTree>(
      `/api/v1/homework/curriculum/profiles/${encodeURIComponent(profileId)}/tree${query}`,
    );
  }

  public getCourseRoster(courseId: string): Promise<CourseRosterResponse> {
    return this.request<CourseRosterResponse>(
      `/api/v1/homework/courses/${encodeURIComponent(courseId)}/roster`,
    );
  }

  public updateStudentBand(
    courseId: string,
    studentId: string,
    payload: LearningBandUpdatePayload,
  ): Promise<CourseEnrollmentTeacher> {
    return this.request<CourseEnrollmentTeacher>(
      `/api/v1/homework/courses/${encodeURIComponent(courseId)}/enrollments/${encodeURIComponent(studentId)}/band`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
  }

  public createWeeklyLog(
    payload: WeeklyClassLogCreatePayload,
  ): Promise<WeeklyClassLog> {
    return this.request<WeeklyClassLog>('/api/v1/homework/weekly-logs', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  public listWeeklyLogs(courseId: string): Promise<WeeklyClassLog[]> {
    return this.request<WeeklyClassLog[]>(
      `/api/v1/homework/weekly-logs?course_id=${encodeURIComponent(courseId)}`,
    );
  }

  public getWeeklyLog(logId: string): Promise<WeeklyClassLog> {
    return this.request<WeeklyClassLog>(
      `/api/v1/homework/weekly-logs/${encodeURIComponent(logId)}`,
    );
  }

  public updateWeeklyLog(
    logId: string,
    payload: WeeklyClassLogUpdatePayload,
  ): Promise<WeeklyClassLog> {
    return this.request<WeeklyClassLog>(
      `/api/v1/homework/weekly-logs/${encodeURIComponent(logId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
  }

  public publishWeeklyLog(
    logId: string,
    payload?: WeeklyClassLogPublishPayload,
  ): Promise<WeeklyClassLogPublishResponse> {
    const hasDays =
      payload !== undefined &&
      payload.day_indices !== undefined &&
      payload.day_indices !== null;
    return this.request<WeeklyClassLogPublishResponse>(
      `/api/v1/homework/weekly-logs/${encodeURIComponent(logId)}/publish`,
      {
        method: 'POST',
        ...(hasDays
          ? { body: JSON.stringify({ day_indices: payload.day_indices }) }
          : {}),
      },
    );
  }

  public async listTeacherCourses(): Promise<HomeworkCourseOption[]> {
    const courses = await this.request<
      Array<{
        id: string;
        code: string;
        name: string;
        level: string;
        curriculum_profile_id: string | null;
      }>
    >('/api/v1/courses');
    return courses.map((course) => ({
      id: course.id,
      code: course.code,
      name: course.name,
      level: course.level,
      curriculum_profile_id: course.curriculum_profile_id,
    }));
  }

  public async upsertSeasonalPlan(
    payload: SeasonalPlanUpsertPayload,
  ): Promise<SeasonalPlan> {
    return this.request<SeasonalPlan>('/api/v1/homework/seasonal-plans', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  public async listSeasonalPlans(params?: {
    courseId?: string;
    curriculumProfileId?: string;
    periodType?: SeasonalPeriodType;
  }): Promise<SeasonalPlan[]> {
    const search = new URLSearchParams();
    if (params?.courseId) search.set('course_id', params.courseId);
    if (params?.curriculumProfileId) {
      search.set('curriculum_profile_id', params.curriculumProfileId);
    }
    if (params?.periodType) search.set('period_type', params.periodType);
    const qs = search.toString() ? `?${search.toString()}` : '';
    return this.request<SeasonalPlan[]>(
      `/api/v1/homework/seasonal-plans${qs}`,
    );
  }
}

export function getStoredAccessToken(): string | null {
  if (typeof window === 'undefined') {
    return null;
  }
  try {
    return window.localStorage.getItem(ACCESS_TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function resolveApiBaseUrl(): string {
  const env = (import.meta as ImportMeta & {
    env?: Record<string, string | boolean | undefined>;
  }).env;
  const configured = env?.VITE_API_BASE_URL;
  if (typeof configured === 'string' && configured.trim().length > 0) {
    return configured.trim();
  }
  return 'http://localhost:8000';
}
