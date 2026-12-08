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
}

export interface AdminUser {
  id: string;
  email: string;
  first_name: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  birth_date: string | null;
  courses: UserCourseBrief[];
  created_at: string;
  updated_at: string;
}

export interface AdminUserCreatePayload {
  first_name: string;
  full_name: string;
  email: string;
  dni: string;
  role: UserRole;
  birth_date?: string | null;
  course_ids?: string[];
}

export interface AdminUserUpdatePayload {
  first_name?: string;
  full_name?: string;
  email?: string;
  role?: UserRole;
  is_active?: boolean;
  birth_date?: string | null;
  reset_password?: string | null;
  course_ids?: string[];
}

export interface CourseTeacherBrief {
  id: string;
  first_name: string;
  full_name: string;
  email: string;
}

export interface CourseStudentBrief {
  id: string;
  first_name: string;
  full_name: string;
  email: string;
  status: 'active' | 'inactive' | 'completed';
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

export interface CourseCreatePayload {
  code: string;
  name: string;
  level: string;
  academic_period: string;
  curriculum_profile_id?: string | null;
  teacher_ids?: string[];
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

  listCourses(): Promise<CourseSummary[]> {
    return adminRequest<CourseSummary[]>('/courses', { method: 'GET' });
  },

  createCourse(payload: CourseCreatePayload): Promise<CourseSummary> {
    return adminRequest<CourseSummary>('/courses', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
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
  ): Promise<CourseSummary> {
    return adminRequest<CourseSummary>(
      `/courses/${encodeURIComponent(courseId)}/enrollments`,
      {
        method: 'POST',
        body: JSON.stringify({ student_id: studentId }),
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
