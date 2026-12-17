import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
} from '../features/homework/api/homeworkApi';
import { resolveApiV1BaseUrl, type MessageResponse } from './authApi';

export type FeedbackReportType = 'bug' | 'suggestion';
export type FeedbackPriority = 'low' | 'medium' | 'high';
export type FeedbackStatus = 'open' | 'in_review' | 'resolved' | 'dismissed';

export interface FeedbackCreatePayload {
  report_type: FeedbackReportType;
  priority: FeedbackPriority;
  title: string;
  description: string;
  page_url?: string | null;
}

export interface FeedbackSubmitResponse {
  id: string;
  report_type: FeedbackReportType;
  priority: FeedbackPriority;
  title: string;
  status: FeedbackStatus;
  created_at: string;
  message: string;
}

export interface FeedbackReportItem {
  id: string;
  reporter_user_id: string | null;
  reporter_name: string;
  reporter_email: string | null;
  reporter_role: string;
  report_type: FeedbackReportType;
  priority: FeedbackPriority;
  title: string;
  description: string;
  page_url: string | null;
  status: FeedbackStatus;
  admin_notes: string | null;
  resolved_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface FeedbackListResponse {
  items: FeedbackReportItem[];
  total: number;
  open_count: number;
  bug_count: number;
  suggestion_count: number;
  limit: number;
  offset: number;
}

export interface FeedbackUpdatePayload {
  status?: FeedbackStatus;
  priority?: FeedbackPriority;
  admin_notes?: string | null;
}

async function feedbackRequest<T>(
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

export const feedbackApi = {
  submitReport(payload: FeedbackCreatePayload): Promise<FeedbackSubmitResponse> {
    return feedbackRequest<FeedbackSubmitResponse>('/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  listReports(params?: {
    report_type?: FeedbackReportType;
    status?: FeedbackStatus;
    priority?: FeedbackPriority;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<FeedbackListResponse> {
    const search = new URLSearchParams();
    if (params?.report_type) search.set('report_type', params.report_type);
    if (params?.status) search.set('status', params.status);
    if (params?.priority) search.set('priority', params.priority);
    if (params?.search && params.search.trim()) {
      search.set('search', params.search.trim());
    }
    if (params?.limit !== undefined) search.set('limit', String(params.limit));
    if (params?.offset !== undefined) {
      search.set('offset', String(params.offset));
    }
    const qs = search.toString() ? `?${search.toString()}` : '';
    return feedbackRequest<FeedbackListResponse>(`/feedback${qs}`, {
      method: 'GET',
    });
  },

  updateReport(
    reportId: string,
    payload: FeedbackUpdatePayload,
  ): Promise<FeedbackReportItem> {
    return feedbackRequest<FeedbackReportItem>(
      `/feedback/${encodeURIComponent(reportId)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    );
  },

  deleteReport(reportId: string): Promise<MessageResponse> {
    return feedbackRequest<MessageResponse>(
      `/feedback/${encodeURIComponent(reportId)}`,
      { method: 'DELETE' },
    );
  },
};
