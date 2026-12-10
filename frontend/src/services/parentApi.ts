import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
} from '../features/homework/api/homeworkApi';
import type { FamilySummaryBlocks } from '../features/homework/types/monitoring';
import { resolveApiV1BaseUrl } from './authApi';

export interface ParentChildCourse {
  course_id: string;
  course_code: string;
  course_name: string;
  level: string;
  academic_period: string;
  enrollment_status: 'active' | 'pre_enrolled' | 'inactive' | 'completed';
}

export interface ParentChildSummary {
  student_id: string;
  first_name: string;
  full_name: string;
  school_grade: string | null;
  student_access_code: string | null;
  relationship_label: string | null;
  courses: ParentChildCourse[];
  current_streak: number;
  longest_streak: number;
  total_stars: number;
  badges: string[];
  has_active_homework: boolean;
}

export interface ParentFamilySummaryItem {
  id: string;
  student_id: string;
  course_name: string;
  week_start_date: string;
  week_label: string;
  summary: FamilySummaryBlocks;
  sent_at: string | null;
  created_at: string;
}

async function parentRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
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

export const parentApi = {
  listMyChildren(): Promise<ParentChildSummary[]> {
    return parentRequest<ParentChildSummary[]>('/parent/children', {
      method: 'GET',
    });
  },

  listChildSummaries(studentId: string): Promise<ParentFamilySummaryItem[]> {
    return parentRequest<ParentFamilySummaryItem[]>(
      `/parent/children/${encodeURIComponent(studentId)}/summaries`,
      { method: 'GET' },
    );
  },
};
