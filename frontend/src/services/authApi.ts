import {
  ACCESS_TOKEN_STORAGE_KEY,
  HomeworkApiError,
  parseHomeworkApiError,
  resolveApiBaseUrl,
} from '../features/homework/api/homeworkApi';
import type { UserRole } from '../types';

export const AUTH_USER_STORAGE_KEY = 'get_auth_user';

export interface AuthenticatedUser {
  id: string;
  email: string | null;
  first_name: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  school_grade?: string | null;
  student_access_code?: string | null;
  created_at: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface StudentCodeLoginPayload {
  access_code: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: 'bearer';
  user: AuthenticatedUser;
}

export interface ChangePasswordPayload {
  current_password: string;
  new_password: string;
}

export interface MessageResponse {
  message: string;
}

export function resolveApiV1BaseUrl(baseUrl?: string): string {
  const raw = (baseUrl ?? resolveApiBaseUrl()).replace(/\/+$/, '');
  return raw.endsWith('/api/v1') ? raw : `${raw}/api/v1`;
}

export function setStoredAccessToken(token: string): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(ACCESS_TOKEN_STORAGE_KEY, token);
  } catch {
    // Ignore storage quota errors
  }
}

export function clearStoredAccessToken(): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.removeItem(ACCESS_TOKEN_STORAGE_KEY);
    window.localStorage.removeItem(AUTH_USER_STORAGE_KEY);
  } catch {
    // Ignore storage errors
  }
}

export function getStoredAuthUser(): AuthenticatedUser | null {
  if (typeof window === 'undefined') return null;
  try {
    const raw = window.localStorage.getItem(AUTH_USER_STORAGE_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed === 'object' &&
      parsed !== null &&
      typeof (parsed as { id?: unknown }).id === 'string' &&
      typeof (parsed as { role?: unknown }).role === 'string'
    ) {
      return parsed as AuthenticatedUser;
    }
    return null;
  } catch {
    return null;
  }
}

export function setStoredAuthUser(user: AuthenticatedUser): void {
  if (typeof window === 'undefined') return;
  try {
    window.localStorage.setItem(AUTH_USER_STORAGE_KEY, JSON.stringify(user));
  } catch {
    // Ignore storage errors
  }
}

async function authRequest<T>(
  path: string,
  init: RequestInit = {},
  token?: string | null,
): Promise<T> {
  const baseUrl = resolveApiV1BaseUrl();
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

export const authApi = {
  async login(payload: LoginPayload): Promise<LoginResponse> {
    const data = await authRequest<LoginResponse>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setStoredAccessToken(data.access_token);
    setStoredAuthUser(data.user);
    return data;
  },

  async studentLogin(payload: StudentCodeLoginPayload): Promise<LoginResponse> {
    const data = await authRequest<LoginResponse>('/auth/student-login', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    setStoredAccessToken(data.access_token);
    setStoredAuthUser(data.user);
    return data;
  },

  async getMe(token: string): Promise<AuthenticatedUser> {
    const user = await authRequest<AuthenticatedUser>(
      '/auth/me',
      { method: 'GET' },
      token,
    );
    setStoredAuthUser(user);
    return user;
  },

  async changePassword(
    token: string,
    payload: ChangePasswordPayload,
  ): Promise<MessageResponse> {
    return authRequest<MessageResponse>(
      '/auth/change-password',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      token,
    );
  },

  logout(): void {
    clearStoredAccessToken();
  },
};
