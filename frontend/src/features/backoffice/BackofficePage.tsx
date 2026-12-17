import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bug,
  CheckCircle2,
  Clock,
  Cpu,
  DollarSign,
  ExternalLink,
  FolderKanban,
  Play,
  RefreshCw,
  ScrollText,
  Search,
  Server,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  Users,
  XCircle,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useToast } from '../../contexts/ToastContext';
import {
  backofficeApi,
  type AdminOverview,
  type AuditLogEntry,
  type ManualTaskKey,
  type ScheduledTaskInfo,
  type ServiceHealthStatus,
  type SystemHealthDetail,
  type TokenAlertItem,
  type TokenUsageRecordItem,
  type TriggerTaskResponse,
} from '../../services/backofficeApi';
import { feedbackApi } from '../../services/feedbackApi';
import { SuperAdminFeedbackTab } from '../feedback/SuperAdminFeedbackTab';

type BackofficeTab =
  | 'overview'
  | 'feedback'
  | 'consumption'
  | 'logs'
  | 'tasks';

function formatDateTime(iso: string): string {
  try {
    return new Intl.DateTimeFormat('es-ES', {
      dateStyle: 'short',
      timeStyle: 'medium',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function formatUsd(amount: number): string {
  return `$${amount.toFixed(4)} USD`;
}

const SERVICE_STATUS_STYLE: Record<
  ServiceHealthStatus,
  { badge: string; label: string; dot: string }
> = {
  healthy: {
    badge: 'bg-emerald-50 text-emerald-800 border-emerald-200',
    label: 'Operativo',
    dot: 'bg-emerald-500',
  },
  degraded: {
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    label: 'Degradado',
    dot: 'bg-amber-500',
  },
  unavailable: {
    badge: 'bg-rose-50 text-rose-800 border-rose-200',
    label: 'Inaccesible',
    dot: 'bg-rose-600',
  },
  unconfigured: {
    badge: 'bg-slate-100 text-slate-600 border-slate-200',
    label: 'Sin configurar',
    dot: 'bg-slate-400',
  },
};

const LEVEL_BADGE_STYLE: Record<'INFO' | 'WARNING' | 'ERROR', string> = {
  INFO: 'bg-sky-50 text-sky-800 border-sky-200',
  WARNING: 'bg-amber-50 text-amber-800 border-amber-200',
  ERROR: 'bg-rose-50 text-rose-800 border-rose-200',
};

export const BackofficePage: React.FC = () => {
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [activeTab, setActiveTab] = useState<BackofficeTab>('overview');
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [health, setHealth] = useState<SystemHealthDetail | null>(null);
  const [tasks, setTasks] = useState<ScheduledTaskInfo[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [usageRecords, setUsageRecords] = useState<TokenUsageRecordItem[]>([]);
  const [alerts, setAlerts] = useState<TokenAlertItem[]>([]);
  const [openFeedbackCount, setOpenFeedbackCount] = useState(0);

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Audit filters
  const [logLevelFilter, setLogLevelFilter] = useState<
    '' | 'INFO' | 'WARNING' | 'ERROR'
  >('');
  const [logCategoryFilter, setLogCategoryFilter] = useState('');
  const [logSearch, setLogSearch] = useState('');
  const [isLoadingLogs, setIsLoadingLogs] = useState(false);

  // Budget form state
  const [budgetName, setBudgetName] = useState('Presupuesto Mensual IA');
  const [budgetPeriod, setBudgetPeriod] = useState<'monthly' | 'daily'>(
    'monthly',
  );
  const [budgetMaxUsd, setBudgetMaxUsd] = useState('25');
  const [budgetWarnPct, setBudgetWarnPct] = useState('80');
  const [budgetCritPct, setBudgetCritPct] = useState('100');
  const [isSavingBudget, setIsSavingBudget] = useState(false);

  // Task trigger state
  const [runningTaskKey, setRunningTaskKey] = useState<ManualTaskKey | null>(
    null,
  );
  const [lastTaskResult, setLastTaskResult] =
    useState<TriggerTaskResponse | null>(null);

  const loadCoreData = useCallback(async (silent = false) => {
    if (silent) {
      setIsRefreshing(true);
    } else {
      setIsLoading(true);
    }
    setErrorMessage(null);

    try {
      const [ov, hl, tk, recs, al, fbSummary] = await Promise.all([
        backofficeApi.getOverview(),
        backofficeApi.getDeepHealth(),
        backofficeApi.listTasks(),
        backofficeApi.listConsumptionRecords(30),
        backofficeApi.listConsumptionAlerts(30),
        feedbackApi.listReports({ limit: 1 }).catch(() => null),
      ]);
      setOverview(ov);
      setHealth(hl);
      setTasks(tk);
      setUsageRecords(recs);
      setAlerts(al);
      if (fbSummary) {
        setOpenFeedbackCount(fbSummary.open_count);
      }

      const cfg = ov.budget_status.budget_config;
      if (cfg) {
        setBudgetMaxUsd(String(cfg.max_budget_usd));
        setBudgetName(cfg.name);
        setBudgetWarnPct(String(cfg.warning_threshold_pct));
        setBudgetCritPct(String(cfg.critical_threshold_pct));
        if (cfg.period === 'daily' || cfg.period === 'monthly') {
          setBudgetPeriod(cfg.period);
        }
      }
    } catch (err) {
      const msg =
        err instanceof Error
          ? err.message
          : 'No se pudo cargar el panel de control.';
      setErrorMessage(msg);
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }, []);

  const loadAuditLogs = useCallback(async () => {
    setIsLoadingLogs(true);
    try {
      const res = await backofficeApi.listAuditLogs({
        level: logLevelFilter || undefined,
        category: logCategoryFilter || undefined,
        search: logSearch.trim() || undefined,
        limit: 60,
        offset: 0,
      });
      setAuditLogs(res.items);
      setAuditTotal(res.total);
    } catch (err) {
      showToast(
        'error',
        'Error al cargar logs',
        err instanceof Error ? err.message : 'Inténtalo de nuevo.',
      );
    } finally {
      setIsLoadingLogs(false);
    }
  }, [logLevelFilter, logCategoryFilter, logSearch, showToast]);

  useEffect(() => {
    void loadCoreData(false);
  }, [loadCoreData]);

  useEffect(() => {
    void loadAuditLogs();
  }, [loadAuditLogs]);

  const handleSaveBudget = async (e: React.FormEvent) => {
    e.preventDefault();
    const maxUsd = Number(budgetMaxUsd);
    const warnPct = Number(budgetWarnPct);
    const critPct = Number(budgetCritPct);
    if (!Number.isFinite(maxUsd) || maxUsd <= 0) {
      showToast('error', 'Presupuesto inválido', 'Introduce un importe mayor a 0.');
      return;
    }
    setIsSavingBudget(true);
    try {
      await backofficeApi.configureBudget({
        name: budgetName.trim() || 'Presupuesto IA',
        period: budgetPeriod,
        max_budget_usd: maxUsd,
        warning_threshold_pct: warnPct,
        critical_threshold_pct: critPct,
        is_active: true,
      });
      showToast(
        'success',
        'Presupuesto guardado',
        `Límite actualizado a $${maxUsd.toFixed(2)} USD (${budgetPeriod}).`,
      );
      await Promise.all([loadCoreData(true), loadAuditLogs()]);
    } catch (err) {
      showToast(
        'error',
        'No se pudo guardar el presupuesto',
        err instanceof Error ? err.message : 'Error inesperado.',
      );
    } finally {
      setIsSavingBudget(false);
    }
  };

  const handleAcknowledgeAlert = async (alertId: string) => {
    try {
      await backofficeApi.acknowledgeAlert(alertId);
      showToast('success', 'Alerta revisada', 'La alerta se marcó como revisada.');
      await Promise.all([loadCoreData(true), loadAuditLogs()]);
    } catch (err) {
      showToast(
        'error',
        'Error al revisar alerta',
        err instanceof Error ? err.message : 'Error inesperado.',
      );
    }
  };

  const handleTriggerTask = async (taskKey: ManualTaskKey) => {
    setRunningTaskKey(taskKey);
    try {
      const res = await backofficeApi.triggerTask(taskKey);
      setLastTaskResult(res);
      showToast(
        res.status === 'failed' ? 'error' : 'success',
        res.status === 'failed' ? 'Error al lanzar tarea' : 'Tarea procesada',
        res.message,
      );
      await loadAuditLogs();
    } catch (err) {
      showToast(
        'error',
        'Error al lanzar tarea',
        err instanceof Error ? err.message : 'Error inesperado.',
      );
    } finally {
      setRunningTaskKey(null);
    }
  };

  if (isLoading && !overview) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center gap-3 text-slate-500">
        <LoadingSpinner size="lg" />
        <p className="text-xs font-semibold">
          Cargando Panel de Control del Sistema...
        </p>
      </div>
    );
  }

  const dozzleUrl =
    overview?.observability_links.dozzle_url ??
    (overview?.environment === 'development' ? 'http://localhost:8888' : null);
  const flowerUrl =
    overview?.observability_links.flower_url ??
    (overview?.environment === 'development' ? 'http://localhost:5555' : null);

  return (
    <div className="space-y-6">
      {/* Top SuperAdmin Banner */}
      <div className="relative overflow-hidden flex flex-col lg:flex-row lg:items-center justify-between gap-6 bg-gradient-to-r from-[#061734] via-[#0d3471] to-[#0a2754] p-6 sm:p-7 rounded-3xl text-white shadow-xl shadow-[#0d3471]/20">
        <div className="relative z-10">
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <span className="text-[10px] uppercase font-bold tracking-wider px-2.5 py-0.5 rounded-full bg-[#c81414] text-white">
              SuperAdmin · Backoffice
            </span>
            {overview && (
              <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-white/15 text-sky-100 border border-white/15">
                {overview.environment} · v{overview.version}
              </span>
            )}
            {health && (
              <span
                className={`text-[11px] font-semibold px-2.5 py-0.5 rounded-full border ${
                  health.overall_status === 'healthy'
                    ? 'bg-emerald-500/20 text-emerald-100 border-emerald-400/30'
                    : 'bg-amber-500/20 text-amber-100 border-amber-400/30'
                }`}
              >
                Sistema:{' '}
                {health.overall_status === 'healthy' ? 'Saludable' : 'Degradado'}
              </span>
            )}
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight">
            Panel de Control General
          </h1>
          <p className="text-xs sm:text-sm text-slate-200/90 mt-1.5 max-w-2xl leading-relaxed">
            Supervisión global de Get Idiomas: salud de infraestructura, costes
            de IA, logs de auditoría y ejecución de tareas Celery.
          </p>
        </div>

        <div
          data-tour="bo-quick-actions"
          className="relative z-10 flex flex-wrap items-center gap-2"
        >
          <Button
            variant="outline"
            size="sm"
            onClick={() => void Promise.all([loadCoreData(true), loadAuditLogs()])}
            disabled={isRefreshing}
            className="bg-white/10 hover:bg-white/20 text-white border-white/25 text-xs"
            icon={
              <RefreshCw
                className={`w-3.5 h-3.5 ${isRefreshing ? 'animate-spin' : ''}`}
              />
            }
          >
            Actualizar
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate('/users')}
            className="bg-white/10 hover:bg-white/20 text-white border-white/25 text-xs"
            icon={<Users className="w-3.5 h-3.5" />}
          >
            Usuarios
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate('/courses')}
            className="bg-white/10 hover:bg-white/20 text-white border-white/25 text-xs"
            icon={<BookOpen className="w-3.5 h-3.5" />}
          >
            Cursos
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate('/curriculum')}
            className="bg-white/10 hover:bg-white/20 text-white border-white/25 text-xs"
            icon={<FolderKanban className="w-3.5 h-3.5" />}
          >
            Currículos
          </Button>
        </div>
      </div>

      {errorMessage && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-medium">
            <ShieldAlert className="w-4 h-4 flex-shrink-0" />
            <span>{errorMessage}</span>
          </div>
          <Button size="sm" variant="outline" onClick={() => void loadCoreData()}>
            Reintentar
          </Button>
        </div>
      )}

      {/* Navigation Tabs */}
      <div
        data-tour="bo-tabs"
        className="flex flex-wrap items-center gap-2 bg-white p-2 rounded-2xl border border-slate-200/80 shadow-xs"
      >
        {(
          [
            { id: 'overview', label: 'Dashboard & Salud', icon: Activity },
            { id: 'feedback', label: 'Bugs y Sugerencias', icon: Bug },
            { id: 'consumption', label: 'Consumo IA & Costes', icon: DollarSign },
            { id: 'logs', label: 'Logs y Auditoría', icon: ScrollText },
            { id: 'tasks', label: 'Tareas Celery & Ops', icon: Cpu },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
                active
                  ? 'bg-[#0d3471] text-white shadow-sm'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{tab.label}</span>
              {tab.id === 'feedback' && openFeedbackCount > 0 && (
                <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-500 text-white">
                  {openFeedbackCount}
                </span>
              )}
              {tab.id === 'logs' && overview && overview.recent_error_count_24h > 0 && (
                <span className="ml-1 px-1.5 py-0.5 rounded-full text-[10px] font-bold bg-[#c81414] text-white">
                  {overview.recent_error_count_24h}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* TAB: FEEDBACK (SUPERADMIN PRIVATE INBOX) */}
      {activeTab === 'feedback' && (
        <SuperAdminFeedbackTab onOpenCountChange={setOpenFeedbackCount} />
      )}

      {/* TAB 1: OVERVIEW & INFRASTRUCTURE HEALTH */}
      {activeTab === 'overview' && overview && (
        <div className="space-y-6">
          {/* Primary KPI Row */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Usuarios Totales</span>
                <Users className="w-4 h-4 text-[#0d3471]" />
              </div>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {overview.users.total}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                {overview.users.active} activos · {overview.users.inactive}{' '}
                inactivos
              </p>
              <div className="flex flex-wrap gap-1.5 mt-3 text-[10px] font-semibold">
                <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700">
                  Alumnos: {overview.users.student}
                </span>
                <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700">
                  Docentes: {overview.users.teacher}
                </span>
                <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-700">
                  Familias: {overview.users.parent}
                </span>
                <span className="px-2 py-0.5 rounded-md bg-[#0d3471]/10 text-[#0d3471]">
                  Admins: {overview.users.admin + overview.users.superadmin}
                </span>
              </div>
            </div>

            <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Cursos & Currículos</span>
                <BookOpen className="w-4 h-4 text-emerald-600" />
              </div>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {overview.active_courses}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                Activos ({overview.inactive_courses} inactivos) ·{' '}
                {overview.homework.curriculum_profiles} perfiles curriculares
              </p>
              <p className="text-[11px] text-slate-500 mt-2">
                Partes semanales publicados:{' '}
                <strong className="text-slate-800">
                  {overview.homework.weekly_logs_published}
                </strong>
              </p>
            </div>

            <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Actividad Deberes IA</span>
                <Activity className="w-4 h-4 text-sky-600" />
              </div>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                {overview.homework.total_packs}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                {overview.homework.completed_packs} completados ·{' '}
                {overview.homework.ready_packs} en curso/listos ·{' '}
                <span
                  className={
                    overview.homework.failed_packs > 0
                      ? 'text-rose-600 font-bold'
                      : ''
                  }
                >
                  {overview.homework.failed_packs} fallidos
                </span>
              </p>
              <p className="text-[11px] text-slate-500 mt-2">
                Intentos:{' '}
                <strong className="text-slate-800">
                  {overview.homework.total_attempts}
                </strong>{' '}
                · Resúmenes enviados:{' '}
                <strong className="text-slate-800">
                  {overview.homework.family_summaries_sent}
                </strong>
              </p>
            </div>

            <div className="bg-white rounded-2xl p-5 border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
                <span>Gasto IA & Errores (24h)</span>
                <DollarSign className="w-4 h-4 text-[#c81414]" />
              </div>
              <p className="text-3xl font-extrabold text-slate-900 mt-2">
                ${overview.consumption_summary.total_estimated_cost_usd.toFixed(2)}
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                {overview.consumption_summary.total_tokens.toLocaleString('es-ES')}{' '}
                tokens ({overview.consumption_summary.total_operations_count}{' '}
                llamadas)
              </p>
              <div className="flex items-center gap-2 mt-2 text-[11px]">
                <span
                  className={`px-2 py-0.5 rounded-full font-semibold ${
                    overview.recent_error_count_24h > 0
                      ? 'bg-rose-50 text-rose-700 border border-rose-200'
                      : 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                  }`}
                >
                  Errores 24h: {overview.recent_error_count_24h}
                </span>
                <span className="text-slate-500">
                  Alertas docentes: {overview.homework.open_teacher_alerts}
                </span>
              </div>
            </div>
          </div>

          {/* Infrastructure Health + External Docker Tools */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs">
              <div className="flex items-center justify-between pb-4 border-b border-slate-100">
                <div>
                  <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                    <Server className="w-4 h-4 text-[#0d3471]" />
                    Estado de Servicios e Infraestructura
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Comprobación directa de PostgreSQL, Redis, AI Service,
                    Celery y SMTP.
                  </p>
                </div>
                {health && (
                  <span className="text-[11px] text-slate-400">
                    {formatDateTime(health.checked_at)}
                  </span>
                )}
              </div>

              <div className="divide-y divide-slate-100 mt-2">
                {health?.services.map((svc) => {
                  const style = SERVICE_STATUS_STYLE[svc.status];
                  return (
                    <div
                      key={svc.name}
                      className="py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <span
                            className={`w-2 h-2 rounded-full ${style.dot}`}
                          />
                          <span className="text-xs font-bold text-slate-900">
                            {svc.name}
                          </span>
                          {svc.latency_ms !== null && (
                            <span className="text-[10px] font-mono text-slate-400">
                              {svc.latency_ms} ms
                            </span>
                          )}
                        </div>
                        <p className="text-[11px] text-slate-500 mt-0.5 pl-4">
                          {svc.detail}
                        </p>
                      </div>
                      <span
                        className={`self-start sm:self-center text-[11px] font-semibold px-2.5 py-1 rounded-full border ${style.badge}`}
                      >
                        {style.label}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Observability Web Shortcuts (Dozzle & Flower) */}
            <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs flex flex-col justify-between space-y-4">
              <div>
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-[#c81414]" />
                  Herramientas Docker (Web)
                </h2>
                <p className="text-xs text-slate-500 mt-1 leading-relaxed">
                  Acceso directo a logs en streaming de todos los contenedores y
                  al monitor de colas Celery.
                </p>

                <div className="space-y-3 mt-4">
                  <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-slate-900">
                        Dozzle · Logs en vivo
                      </span>
                      <span className="text-[10px] font-semibold text-slate-500">
                        Docker stdout
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 mt-1">
                      Logs JSON en tiempo real de backend, ai_service,
                      celery_worker y celery_beat.
                    </p>
                    {dozzleUrl ? (
                      <a
                        href={dozzleUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2.5 inline-flex items-center gap-1.5 text-xs font-bold text-[#0d3471] hover:underline"
                      >
                        Abrir Dozzle <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    ) : (
                      <p className="mt-2 text-[11px] text-amber-700 font-medium">
                        Configura <code>DOZZLE_PUBLIC_URL</code> en tu .env o
                        accede por VPN/subdominio ops.
                      </p>
                    )}
                  </div>

                  <div className="p-3.5 rounded-2xl bg-slate-50 border border-slate-200/80">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-slate-900">
                        Flower · Colas Celery
                      </span>
                      <span className="text-[10px] font-semibold text-slate-500">
                        Workers & Jobs
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 mt-1">
                      Inspecciona tareas activas, reintentos, latencias y fallos
                      de Celery.
                    </p>
                    {flowerUrl ? (
                      <a
                        href={flowerUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2.5 inline-flex items-center gap-1.5 text-xs font-bold text-[#0d3471] hover:underline"
                      >
                        Abrir Flower <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    ) : (
                      <p className="mt-2 text-[11px] text-amber-700 font-medium">
                        Configura <code>FLOWER_PUBLIC_URL</code> en tu .env o
                        accede por VPN/subdominio ops.
                      </p>
                    )}
                  </div>
                </div>
              </div>

              <div className="p-3 rounded-2xl bg-[#0d3471]/5 border border-[#0d3471]/15 text-[11px] text-slate-700 flex items-start gap-2">
                <ShieldCheck className="w-4 h-4 text-[#0d3471] flex-shrink-0 mt-0.5" />
                <span>
                  En producción, protege <code>ops.tudominio.es</code> con
                  Cloudflare Access, Tailscale o <code>basic_auth</code> en
                  Caddy.
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: AI CONSUMPTION & BUDGET */}
      {activeTab === 'consumption' && overview && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* Budget Status & Breakdown */}
            <div className="lg:col-span-2 bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-5">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    Presupuesto y Consumo de Tokens IA
                  </h2>
                  <p className="text-xs text-slate-500">
                    Control de gasto en tiempo real y desglose por modelo y
                    operación.
                  </p>
                </div>
                <span
                  className={`text-xs font-bold px-3 py-1 rounded-full border ${
                    overview.budget_status.status === 'EXCEEDED'
                      ? 'bg-rose-50 text-rose-800 border-rose-200'
                      : overview.budget_status.status === 'WARNING'
                        ? 'bg-amber-50 text-amber-800 border-amber-200'
                        : 'bg-emerald-50 text-emerald-800 border-emerald-200'
                  }`}
                >
                  Estado: {overview.budget_status.status}
                </span>
              </div>

              {overview.budget_status.budget_config !== null ? (
                <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-2">
                  <div className="flex items-center justify-between text-xs font-semibold">
                    <span className="text-slate-700">
                      {overview.budget_status.budget_config.name} (
                      {overview.budget_status.budget_config.period})
                    </span>
                    <span className="text-slate-900 font-bold">
                      ${overview.budget_status.current_spend_usd.toFixed(4)} / $
                      {overview.budget_status.budget_limit_usd.toFixed(2)} USD (
                      {overview.budget_status.percentage_used.toFixed(1)}%)
                    </span>
                  </div>
                  <div className="w-full h-2.5 rounded-full bg-slate-200 overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${
                        overview.budget_status.percentage_used >= 100
                          ? 'bg-rose-600'
                          : overview.budget_status.percentage_used >= 80
                            ? 'bg-amber-500'
                            : 'bg-emerald-500'
                      }`}
                      style={{
                        width: `${Math.min(100, overview.budget_status.percentage_used)}%`,
                      }}
                    />
                  </div>
                </div>
              ) : (
                <div className="p-4 rounded-2xl bg-amber-50 border border-amber-200 text-xs text-amber-800">
                  No hay un presupuesto activo configurado todavía. Configura un
                  límite mensual o diario en el panel de la derecha.
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-2xl border border-slate-200/80">
                  <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-3">
                    Por Modelo LLM
                  </h3>
                  {Object.keys(overview.consumption_summary.by_model).length ===
                  0 ? (
                    <p className="text-xs text-slate-400">
                      Sin registros todavía.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {Object.entries(overview.consumption_summary.by_model).map(
                        ([modelName, m]) => (
                          <div
                            key={modelName}
                            className="flex items-center justify-between text-xs gap-2"
                          >
                            <span className="font-mono text-slate-700 truncate">
                              {modelName}
                            </span>
                            <span className="font-semibold text-slate-900 whitespace-nowrap">
                              {formatUsd(m.estimated_cost_usd)} (
                              {m.operations_count})
                            </span>
                          </div>
                        ),
                      )}
                    </div>
                  )}
                </div>

                <div className="p-4 rounded-2xl border border-slate-200/80">
                  <h3 className="text-xs font-bold text-slate-700 uppercase tracking-wider mb-3">
                    Por Operación
                  </h3>
                  {Object.keys(overview.consumption_summary.by_operation)
                    .length === 0 ? (
                    <p className="text-xs text-slate-400">
                      Sin registros todavía.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {Object.entries(
                        overview.consumption_summary.by_operation,
                      ).map(([opName, op]) => (
                        <div
                          key={opName}
                          className="flex items-center justify-between text-xs gap-2"
                        >
                          <span className="font-mono text-slate-700 truncate">
                            {opName}
                          </span>
                          <span className="font-semibold text-slate-900 whitespace-nowrap">
                            {formatUsd(op.estimated_cost_usd)} ({op.count})
                          </span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>

            {/* Configure Budget Form */}
            <form
              onSubmit={(e) => void handleSaveBudget(e)}
              className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-4"
            >
              <h2 className="text-base font-bold text-slate-900">
                Configurar Límite de Gasto
              </h2>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Nombre del presupuesto
                </label>
                <input
                  type="text"
                  value={budgetName}
                  onChange={(e) => setBudgetName(e.target.value)}
                  className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Periodo
                  </label>
                  <select
                    value={budgetPeriod}
                    onChange={(e) =>
                      setBudgetPeriod(e.target.value as 'monthly' | 'daily')
                    }
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  >
                    <option value="monthly">Mensual</option>
                    <option value="daily">Diario</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Máximo (USD)
                  </label>
                  <input
                    type="number"
                    step="0.5"
                    min="0.5"
                    value={budgetMaxUsd}
                    onChange={(e) => setBudgetMaxUsd(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    required
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Aviso (%)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="100"
                    value={budgetWarnPct}
                    onChange={(e) => setBudgetWarnPct(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Crítico (%)
                  </label>
                  <input
                    type="number"
                    min="1"
                    max="200"
                    value={budgetCritPct}
                    onChange={(e) => setBudgetCritPct(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  />
                </div>
              </div>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                className="w-full bg-[#0d3471] hover:bg-[#0a2754]"
                disabled={isSavingBudget}
              >
                {isSavingBudget ? 'Guardando...' : 'Guardar Presupuesto'}
              </Button>
            </form>
          </div>

          {/* Alerts + Recent Usage Table */}
          {alerts.length > 0 && (
            <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                Alertas de Presupuesto ({alerts.length})
              </h3>
              <div className="divide-y divide-slate-100">
                {alerts.map((al) => (
                  <div
                    key={al.id}
                    className="py-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                  >
                    <div>
                      <span
                        className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold uppercase mr-2 ${
                          al.alert_level === 'critical'
                            ? 'bg-rose-100 text-rose-800'
                            : 'bg-amber-100 text-amber-800'
                        }`}
                      >
                        {al.alert_level}
                      </span>
                      <span className="font-medium text-slate-800">
                        {al.message}
                      </span>
                      <p className="text-[11px] text-slate-400 mt-0.5">
                        {formatDateTime(al.created_at)} · $
                        {al.current_spend_usd.toFixed(4)} / $
                        {al.budget_limit_usd.toFixed(2)} USD (
                        {al.percentage_used.toFixed(1)}%)
                      </p>
                    </div>
                    {al.is_acknowledged ? (
                      <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                        <CheckCircle2 className="w-3.5 h-3.5" /> Revisada
                      </span>
                    ) : (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => void handleAcknowledgeAlert(al.id)}
                      >
                        Marcar revisada
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Últimas llamadas LLM registradas ({usageRecords.length})
            </h3>
            {usageRecords.length === 0 ? (
              <p className="text-xs text-slate-400">
                Todavía no hay consumos de tokens registrados.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-[11px] text-slate-500 uppercase">
                    <tr>
                      <th className="py-2 pr-3">Fecha</th>
                      <th className="py-2 px-3">Operación</th>
                      <th className="py-2 px-3">Modelo</th>
                      <th className="py-2 px-3 text-right">Tokens</th>
                      <th className="py-2 pl-3 text-right">Coste est.</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {usageRecords.map((rec) => (
                      <tr key={rec.id} className="hover:bg-slate-50/70">
                        <td className="py-2.5 pr-3 text-slate-500 whitespace-nowrap">
                          {formatDateTime(rec.created_at)}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-slate-700">
                          {rec.operation_type}
                        </td>
                        <td className="py-2.5 px-3 font-mono text-slate-600">
                          {rec.provider}/{rec.model_name}
                        </td>
                        <td className="py-2.5 px-3 text-right font-semibold text-slate-800">
                          {rec.total_tokens.toLocaleString('es-ES')}
                        </td>
                        <td className="py-2.5 pl-3 text-right font-semibold text-slate-900">
                          {formatUsd(rec.estimated_cost_usd)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: AUDIT LOGS */}
      {activeTab === 'logs' && (
        <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs space-y-4">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Logs de Auditoría y Eventos del Sistema ({auditTotal})
              </h2>
              <p className="text-xs text-slate-500">
                Registro persistente y sanitizado (sin contraseñas ni PII) de
                accesos, cambios y operaciones críticas.
              </p>
            </div>
            {dozzleUrl && (
              <a
                href={dozzleUrl}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-slate-900 text-white text-xs font-semibold hover:bg-slate-800"
              >
                <Terminal className="w-3.5 h-3.5" />
                Logs Docker en vivo (Dozzle)
                <ExternalLink className="w-3 h-3" />
              </a>
            )}
          </div>

          {/* Filter controls */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
            <div className="md:col-span-2 relative">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={logSearch}
                onChange={(e) => setLogSearch(e.target.value)}
                placeholder="Buscar por acción o mensaje..."
                className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
              />
            </div>
            <select
              value={logLevelFilter}
              onChange={(e) =>
                setLogLevelFilter(
                  e.target.value as '' | 'INFO' | 'WARNING' | 'ERROR',
                )
              }
              className="px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white"
            >
              <option value="">Todos los niveles</option>
              <option value="INFO">INFO</option>
              <option value="WARNING">WARNING</option>
              <option value="ERROR">ERROR</option>
            </select>
            <select
              value={logCategoryFilter}
              onChange={(e) => setLogCategoryFilter(e.target.value)}
              className="px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white"
            >
              <option value="">Todas las categorías</option>
              <option value="auth">auth</option>
              <option value="users">users</option>
              <option value="consumption">consumption</option>
              <option value="celery">celery</option>
              <option value="system">system</option>
            </select>
          </div>

          {isLoadingLogs ? (
            <div className="py-12 flex justify-center">
              <LoadingSpinner size="md" />
            </div>
          ) : auditLogs.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              No hay eventos que coincidan con los filtros actuales.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-[11px] text-slate-500 uppercase">
                  <tr>
                    <th className="py-2 pr-3">Fecha</th>
                    <th className="py-2 px-3">Nivel</th>
                    <th className="py-2 px-3">Categoría / Acción</th>
                    <th className="py-2 px-3">Mensaje</th>
                    <th className="py-2 pl-3">Actor / IP</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id} className="hover:bg-slate-50/70 align-top">
                      <td className="py-2.5 pr-3 text-slate-500 whitespace-nowrap font-mono text-[11px]">
                        {formatDateTime(log.created_at)}
                      </td>
                      <td className="py-2.5 px-3">
                        <span
                          className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-bold border ${LEVEL_BADGE_STYLE[log.level]}`}
                        >
                          {log.level}
                        </span>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="font-mono text-[11px] font-bold text-slate-800 block">
                          {log.action}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          {log.category}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-slate-700 max-w-md">
                        <p>{log.message}</p>
                        {log.details_json && (
                          <pre className="mt-1 text-[10px] font-mono text-slate-500 bg-slate-50 rounded-lg px-2 py-1 overflow-x-auto">
                            {JSON.stringify(log.details_json)}
                          </pre>
                        )}
                      </td>
                      <td className="py-2.5 pl-3 text-[11px] text-slate-500 whitespace-nowrap">
                        <p className="font-semibold text-slate-700">
                          {log.actor_name ?? 'Sistema'}
                        </p>
                        <p className="text-[10px] text-slate-400">
                          {log.actor_role ?? '—'}
                          {log.ip_address ? ` · ${log.ip_address}` : ''}
                        </p>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* TAB 4: CELERY TASKS & OPERATIONS */}
      {activeTab === 'tasks' && (
        <div className="space-y-4">
          <div className="bg-white rounded-3xl p-6 border border-slate-200/80 shadow-xs">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
              <div>
                <h2 className="text-base font-bold text-slate-900">
                  Tareas Programadas y Ejecución Manual (Celery)
                </h2>
                <p className="text-xs text-slate-500 mt-0.5">
                  Lanza bajo demanda cualquier tarea operativa autorizada. Todas
                  las ejecuciones quedan registradas en auditoría.
                </p>
              </div>
              {flowerUrl && (
                <a
                  href={flowerUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#0d3471] text-white text-xs font-semibold hover:bg-[#0a2754]"
                >
                  Abrir Flower <ExternalLink className="w-3.5 h-3.5" />
                </a>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
              {tasks.map((task) => {
                const isRunning = runningTaskKey === task.task_key;
                return (
                  <div
                    key={task.task_key}
                    className="p-4 rounded-2xl border border-slate-200/80 bg-slate-50/60 flex flex-col justify-between gap-3"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="text-sm font-bold text-slate-900">
                          {task.label}
                        </h3>
                        <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-white border border-slate-200 text-slate-600">
                          <Clock className="w-3 h-3" />
                          {task.schedule}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                        {task.description}
                      </p>
                      <p className="text-[10px] font-mono text-slate-400 mt-2">
                        {task.task_name}
                      </p>
                    </div>
                    <div className="flex justify-end">
                      <Button
                        size="sm"
                        variant="primary"
                        className="bg-[#0d3471] hover:bg-[#0a2754] text-xs"
                        disabled={runningTaskKey !== null}
                        onClick={() => void handleTriggerTask(task.task_key)}
                        icon={<Play className="w-3.5 h-3.5" />}
                      >
                        {isRunning ? 'Ejecutando...' : 'Ejecutar ahora'}
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>

            {lastTaskResult && (
              <div
                className={`mt-5 p-4 rounded-2xl border text-xs ${
                  lastTaskResult.status === 'failed'
                    ? 'bg-rose-50 border-rose-200 text-rose-800'
                    : 'bg-emerald-50 border-emerald-200 text-emerald-900'
                }`}
              >
                <div className="flex items-center gap-2 font-bold">
                  {lastTaskResult.status === 'failed' ? (
                    <XCircle className="w-4 h-4" />
                  ) : (
                    <CheckCircle2 className="w-4 h-4" />
                  )}
                  <span>{lastTaskResult.message}</span>
                </div>
                {lastTaskResult.celery_task_id && (
                  <p className="font-mono text-[11px] mt-1 opacity-80">
                    Task ID: {lastTaskResult.celery_task_id}
                  </p>
                )}
                {lastTaskResult.result_preview && (
                  <pre className="mt-2 p-2 rounded-xl bg-white/70 text-[11px] font-mono overflow-x-auto">
                    {JSON.stringify(lastTaskResult.result_preview, null, 2)}
                  </pre>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
