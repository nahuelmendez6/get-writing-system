import {
  getStoredAccessToken,
  HomeworkApiError,
  parseHomeworkApiError,
} from '../features/homework/api/homeworkApi';
import { resolveApiV1BaseUrl } from './authApi';

export type ServiceHealthStatus =
  | 'healthy'
  | 'degraded'
  | 'unavailable'
  | 'unconfigured';

export interface ServiceHealthItem {
  name: string;
  status: ServiceHealthStatus;
  latency_ms: number | null;
  detail: string;
}

export interface SystemHealthDetail {
  overall_status: 'healthy' | 'degraded';
  environment: string;
  version: string;
  checked_at: string;
  services: ServiceHealthItem[];
}

export interface UserRoleCounts {
  superadmin: number;
  admin: number;
  teacher: number;
  student: number;
  parent: number;
  total: number;
  active: number;
  inactive: number;
}

export interface HomeworkOpsMetrics {
  total_packs: number;
  ready_packs: number;
  completed_packs: number;
  failed_packs: number;
  total_attempts: number;
  weekly_logs_published: number;
  open_teacher_alerts: number;
  family_summaries_draft: number;
  family_summaries_sent: number;
  curriculum_profiles: number;
  ingestion_jobs_failed: number;
  communication_threads: number;
}

export interface ModelConsumptionBreakdown {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  operations_count: number;
}

export interface OperationConsumptionBreakdown {
  total_tokens: number;
  estimated_cost_usd: number;
  count: number;
}

export interface ConsumptionSummary {
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  total_estimated_cost_usd: number;
  total_operations_count: number;
  by_model: Record<string, ModelConsumptionBreakdown>;
  by_operation: Record<string, OperationConsumptionBreakdown>;
}

export interface TokenBudgetConfigResponse {
  id: string;
  name: string;
  period: string;
  max_budget_usd: number;
  warning_threshold_pct: number;
  critical_threshold_pct: number;
  is_active: boolean;
  created_at: string;
}

export interface BudgetStatus {
  budget_config: TokenBudgetConfigResponse | null;
  current_spend_usd: number;
  budget_limit_usd: number;
  percentage_used: number;
  status: 'NORMAL' | 'WARNING' | 'EXCEEDED' | 'NO_BUDGET_CONFIGURED';
  active_alerts_count: number;
}

export interface ObservabilityLinks {
  dozzle_url: string | null;
  flower_url: string | null;
}

export interface AdminOverview {
  generated_at: string;
  environment: string;
  version: string;
  users: UserRoleCounts;
  active_courses: number;
  inactive_courses: number;
  homework: HomeworkOpsMetrics;
  consumption_summary: ConsumptionSummary;
  budget_status: BudgetStatus;
  recent_error_count_24h: number;
  observability_links: ObservabilityLinks;
}

export interface AuditLogEntry {
  id: string;
  level: 'INFO' | 'WARNING' | 'ERROR';
  category: string;
  action: string;
  message: string;
  actor_user_id: string | null;
  actor_name: string | null;
  actor_role: string | null;
  target_type: string | null;
  target_id: string | null;
  ip_address: string | null;
  details_json: Record<string, unknown> | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
  limit: number;
  offset: number;
}

export type ManualTaskKey =
  | 'nightly_packs'
  | 'alerts_midweek'
  | 'alerts_end_of_week'
  | 'sunday_family_summaries';

export interface ScheduledTaskInfo {
  task_key: ManualTaskKey;
  task_name: string;
  label: string;
  description: string;
  schedule: string;
  can_trigger_manually: boolean;
}

export interface TriggerTaskResponse {
  task_key: ManualTaskKey;
  celery_task_id: string | null;
  status: 'queued' | 'executed_sync' | 'failed';
  message: string;
  result_preview: Record<string, unknown> | null;
}

export interface TokenUsageRecordItem {
  id: string;
  submission_id: string | null;
  operation_type: string;
  provider: string;
  model_name: string;
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number;
  metadata_json: Record<string, unknown> | null;
  created_at: string;
}

export interface TokenAlertItem {
  id: string;
  budget_config_id: string;
  alert_level: string;
  current_spend_usd: number;
  budget_limit_usd: number;
  percentage_used: number;
  message: string;
  is_acknowledged: boolean;
  created_at: string;
}

export interface TokenBudgetConfigPayload {
  name: string;
  period: 'daily' | 'monthly';
  max_budget_usd: number;
  warning_threshold_pct: number;
  critical_threshold_pct: number;
  is_active?: boolean;
}

async function backofficeRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const token = getStoredAccessToken();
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

export const backofficeApi = {
  getOverview(): Promise<AdminOverview> {
    return backofficeRequest<AdminOverview>('/admin/overview', {
      method: 'GET',
    });
  },

  getDeepHealth(): Promise<SystemHealthDetail> {
    return backofficeRequest<SystemHealthDetail>('/admin/health', {
      method: 'GET',
    });
  },

  listAuditLogs(params?: {
    level?: 'INFO' | 'WARNING' | 'ERROR';
    category?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }): Promise<AuditLogListResponse> {
    const query = new URLSearchParams();
    if (params?.level) query.set('level', params.level);
    if (params?.category) query.set('category', params.category);
    if (params?.search) query.set('search', params.search);
    if (params?.limit !== undefined) query.set('limit', String(params.limit));
    if (params?.offset !== undefined) query.set('offset', String(params.offset));
    const qs = query.toString();
    return backofficeRequest<AuditLogListResponse>(
      `/admin/audit-logs${qs ? `?${qs}` : ''}`,
      { method: 'GET' },
    );
  },

  listTasks(): Promise<ScheduledTaskInfo[]> {
    return backofficeRequest<ScheduledTaskInfo[]>('/admin/tasks', {
      method: 'GET',
    });
  },

  triggerTask(task_key: ManualTaskKey): Promise<TriggerTaskResponse> {
    return backofficeRequest<TriggerTaskResponse>('/admin/tasks/trigger', {
      method: 'POST',
      body: JSON.stringify({ task_key }),
    });
  },

  listConsumptionRecords(limit = 30): Promise<TokenUsageRecordItem[]> {
    return backofficeRequest<TokenUsageRecordItem[]>(
      `/consumption/records?limit=${limit}`,
      { method: 'GET' },
    );
  },

  listConsumptionAlerts(limit = 30): Promise<TokenAlertItem[]> {
    return backofficeRequest<TokenAlertItem[]>(
      `/consumption/alerts?limit=${limit}`,
      { method: 'GET' },
    );
  },

  configureBudget(payload: TokenBudgetConfigPayload): Promise<unknown> {
    return backofficeRequest('/consumption/budget', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  acknowledgeAlert(alertId: string): Promise<TokenAlertItem> {
    return backofficeRequest<TokenAlertItem>(
      `/consumption/alerts/${alertId}/acknowledge`,
      { method: 'POST' },
    );
  },
};
