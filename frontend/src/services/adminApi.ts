import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
} from '../features/homework/api/homeworkApi';
import type { CurriculumProfileSummary } from '../features/homework/types/homework';
import type { UserRole } from '../types';
import { resolveApiV1BaseUrl, type MessageResponse } from './authApi';

export interface UserCourseBrief {
  id: string;
  code: string;
  name: string;
  level: string;
  relation: 'teacher' | 'student';
  enrollment_status?: 'active' | 'pre_enrolled' | 'inactive' | 'completed' | null;
  summer_profile_id?: string | null;
}

export interface LinkedUserBrief {
  id: string;
  first_name: string;
  full_name: string;
  email: string | null;
  student_access_code?: string | null;
  school_grade?: string | null;
  relationship_label?: string | null;
}

export type WelcomeDeliveryChannel =
  | 'smtp'
  | 'smtp_unconfigured'
  | 'no_recipient_email'
  | 'smtp_error'
  | 'disabled';

export interface CredentialsDelivery {
  login_email: string | null;
  initial_password: string | null;
  password_auto_generated: boolean;
  student_access_code: string | null;
  email_sent: boolean;
  delivery_channel: WelcomeDeliveryChannel;
  recipient_email: string | null;
  detail: string;
  shareable_message: string;
}

export interface InlineParentCredentials {
  parent_id: string;
  full_name: string;
  email: string;
  initial_password: string;
  email_sent: boolean;
  delivery_channel: WelcomeDeliveryChannel;
  detail: string;
  shareable_message: string;
}

export interface AdminUser {
  id: string;
  email: string | null;
  first_name: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  birth_date: string | null;
  school_grade: string | null;
  student_access_code: string | null;
  courses: UserCourseBrief[];
  linked_parents: LinkedUserBrief[];
  linked_children: LinkedUserBrief[];
  generated_initial_password_hint?: string | null;
  credentials_delivery?: CredentialsDelivery | null;
  inline_parent_credentials?: InlineParentCredentials | null;
  created_at: string;
  updated_at: string;
}

export interface InlineParentCreatePayload {
  first_name: string;
  full_name: string;
  email: string;
  relationship_label?: string | null;
}

export interface StudentParentAssignmentPayload {
  existing_parent_id?: string | null;
  create_parent?: InlineParentCreatePayload | null;
  relationship_label?: string | null;
}

export interface AdminUserCreatePayload {
  first_name: string;
  full_name: string;
  email?: string | null;
  dni?: string | null;
  role: UserRole;
  birth_date?: string | null;
  school_grade?: string | null;
  student_access_code?: string | null;
  course_ids?: string[];
  enrollment_status?: 'active' | 'pre_enrolled' | 'inactive' | 'completed';
  summer_profile_id?: string | null;
  child_student_ids?: string[];
  parent_ids?: string[];
  parent_assignment?: StudentParentAssignmentPayload | null;
  send_welcome_email?: boolean;
}

export interface AdminUserUpdatePayload {
  first_name?: string;
  full_name?: string;
  email?: string | null;
  role?: UserRole;
  is_active?: boolean;
  birth_date?: string | null;
  school_grade?: string | null;
  student_access_code?: string | null;
  reset_password?: string | null;
  course_ids?: string[];
  enrollment_status?: 'active' | 'pre_enrolled' | 'inactive' | 'completed';
  summer_profile_id?: string | null;
  child_student_ids?: string[];
  parent_ids?: string[];
}

export interface CourseTeacherBrief {
  id: string;
  first_name: string;
  full_name: string;
  email: string | null;
}

export interface CourseStudentBrief {
  id: string;
  first_name: string;
  full_name: string;
  email: string | null;
  student_access_code?: string | null;
  school_grade?: string | null;
  status: 'active' | 'pre_enrolled' | 'inactive' | 'completed';
  summer_profile_id?: string | null;
}

export interface CourseSummary {
  id: string;
  code: string;
  name: string;
  level: string;
  academic_period: string;
  is_active: boolean;
  curriculum_profile_id: string | null;
  curriculum_profile_code: string | null;
  curriculum_profile_name: string | null;
  teachers: CourseTeacherBrief[];
  students: CourseStudentBrief[];
  student_count: number;
  created_at: string;
  updated_at: string;
}

export type CourseStatusFilter = 'active' | 'inactive' | 'all';

export interface CourseCreatePayload {
  code: string;
  name: string;
  level: string;
  academic_period: string;
  curriculum_profile_id?: string | null;
  teacher_ids?: string[];
}

export interface CourseUpdatePayload {
  name?: string;
  level?: string;
  academic_period?: string;
  curriculum_profile_id?: string | null;
  is_active?: boolean;
}

async function adminRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const baseUrl = resolveApiV1BaseUrl();
  const token = getStoredAccessToken();
  const headers: Record<string, string> = {
    Accept: 'application/json',
    ...(init.body !== undefined ? { 'Content-Type': 'application/json' } : {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let response: Response;
  try {
    response = await globalThis.fetch(`${baseUrl}${path}`, {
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

export const adminApi = {
  listUsers(params?: { q?: string; role?: UserRole }): Promise<AdminUser[]> {
    const search = new URLSearchParams();
    if (params?.q && params.q.trim()) search.set('q', params.q.trim());
    if (params?.role) search.set('role', params.role);
    const qs = search.toString() ? `?${search.toString()}` : '';
    return adminRequest<AdminUser[]>(`/users${qs}`, { method: 'GET' });
  },

  createUser(payload: AdminUserCreatePayload): Promise<AdminUser> {
    return adminRequest<AdminUser>('/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateUser(
    userId: string,
    payload: AdminUserUpdatePayload,
  ): Promise<AdminUser> {
    return adminRequest<AdminUser>(`/users/${encodeURIComponent(userId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteUser(userId: string): Promise<MessageResponse> {
    return adminRequest<MessageResponse>(
      `/users/${encodeURIComponent(userId)}`,
      { method: 'DELETE' },
    );
  },

  regenerateStudentCode(userId: string): Promise<AdminUser> {
    return adminRequest<AdminUser>(
      `/users/${encodeURIComponent(userId)}/regenerate-student-code`,
      { method: 'POST' },
    );
  },

  listCourses(params?: {
    status?: CourseStatusFilter;
  }): Promise<CourseSummary[]> {
    const search = new URLSearchParams();
    if (params?.status) search.set('status', params.status);
    const qs = search.toString() ? `?${search.toString()}` : '';
    return adminRequest<CourseSummary[]>(`/courses${qs}`, { method: 'GET' });
  },

  getCourse(courseId: string): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}`,
      { method: 'GET' },
    );
  },

  createCourse(payload: CourseCreatePayload): Promise<CourseSummary> {
    return adminRequest<CourseSummary>('/courses', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateCourse(
    courseId: string,
    payload: CourseUpdatePayload,
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
  },

  assignTeacherToCourse(
    courseId: string,
    teacherId: string,
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}/teachers`,
      {
        method: 'POST',
        body: JSON.stringify({ teacher_id: teacherId }),
      },
    );
  },

  removeTeacherFromCourse(
    courseId: string,
    teacherId: string,
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}/teachers/${encodeURIComponent(teacherId)}`,
      { method: 'DELETE' },
    );
  },

  enrollStudentInCourse(
    courseId: string,
    studentId: string,
    options?: {
      status?: 'active' | 'pre_enrolled' | 'inactive' | 'completed';
      summer_profile_id?: string | null;
    },
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}/enrollments`,
      {
        method: 'POST',
        body: JSON.stringify({
          student_id: studentId,
          ...(options?.status ? { status: options.status } : {}),
          ...(options?.summer_profile_id !== undefined
            ? { summer_profile_id: options.summer_profile_id }
            : {}),
        }),
      },
    );
  },

  updateStudentEnrollment(
    courseId: string,
    studentId: string,
    payload: {
      status?: 'active' | 'pre_enrolled' | 'inactive' | 'completed';
      summer_profile_id?: string | null;
    },
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}/enrollments/${encodeURIComponent(studentId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
  },

  removeStudentFromCourse(
    courseId: string,
    studentId: string,
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}/enrollments/${encodeURIComponent(studentId)}`,
      { method: 'DELETE' },
    );
  },

  listCurriculumProfiles(): Promise<CurriculumProfileSummary[]> {
    return adminRequest<CurriculumProfileSummary[]>(
      '/homework/curriculum/profiles',
      { method: 'GET' },
    );
  },
};
