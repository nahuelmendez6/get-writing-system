import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
} from '../features/homework/api/homeworkApi';
import type { UserRole } from '../types';
import { resolveApiV1BaseUrl } from './authApi';

export type CommunicationScope = 'course_group' | 'individual';

export interface CommunicationMessage {
  id: string;
  thread_id: string;
  sender_id: string | null;
  sender_name: string;
  sender_role: UserRole | null;
  body: string;
  is_private_reply: boolean;
  visible_to_parent_id: string | null;
  visible_to_parent_name: string | null;
  created_at: string;
}

export interface CommunicationThreadSummary {
  id: string;
  course_id: string;
  course_code: string;
  course_name: string;
  scope: CommunicationScope;
  student_id: string | null;
  student_name: string | null;
  subject: string;
  created_by_name: string;
  last_message_at: string;
  last_message_preview: string;
  message_count: number;
  unread: boolean;
  read_by_count: number;
  total_target_parents: number;
  created_at: string;
}

export interface CommunicationEmailDelivery {
  requested: boolean;
  sent_count: number;
  failed_count: number;
  skipped_no_email: number;
  delivery_channel:
    | 'smtp'
    | 'partial'
    | 'smtp_unconfigured'
    | 'no_recipient_email'
    | 'smtp_error'
    | 'not_requested';
  detail: string;
}

export interface CommunicationThreadDetail extends CommunicationThreadSummary {
  messages: CommunicationMessage[];
  email_delivery?: CommunicationEmailDelivery | null;
}

export interface ThreadCreatePayload {
  course_id: string;
  scope: CommunicationScope;
  student_id?: string | null;
  subject: string;
  body: string;
  send_email_copy?: boolean;
}

export interface MessageCreatePayload {
  body: string;
  visible_to_parent_id?: string | null;
  send_email_copy?: boolean;
}

async function commRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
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

export const communicationsApi = {
  listThreads(params?: {
    course_id?: string;
    student_id?: string;
    scope?: CommunicationScope;
  }): Promise<CommunicationThreadSummary[]> {
    const search = new URLSearchParams();
    if (params?.course_id) search.set('course_id', params.course_id);
    if (params?.student_id) search.set('student_id', params.student_id);
    if (params?.scope) search.set('scope', params.scope);
    const qs = search.toString() ? `?${search.toString()}` : '';
    return commRequest<CommunicationThreadSummary[]>(
      `/communications/threads${qs}`,
      { method: 'GET' },
    );
  },

  createThread(
    payload: ThreadCreatePayload,
  ): Promise<CommunicationThreadDetail> {
    return commRequest<CommunicationThreadDetail>('/communications/threads', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  getThread(threadId: string): Promise<CommunicationThreadDetail> {
    return commRequest<CommunicationThreadDetail>(
      `/communications/threads/${encodeURIComponent(threadId)}`,
      { method: 'GET' },
    );
  },

  replyThread(
    threadId: string,
    payload: MessageCreatePayload,
  ): Promise<CommunicationThreadDetail> {
    return commRequest<CommunicationThreadDetail>(
      `/communications/threads/${encodeURIComponent(threadId)}/messages`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    );
  },

  getUnreadCount(): Promise<{ unread_threads: number }> {
    return commRequest<{ unread_threads: number }>(
      '/communications/unread-count',
      { method: 'GET' },
    );
  },
};
