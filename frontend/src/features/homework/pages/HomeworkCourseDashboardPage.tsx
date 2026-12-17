import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart3,
  Bell,
  BookOpen,
  Check,
  CheckCircle2,
  ClipboardCheck,
  Copy,
  Eye,
  FileEdit,
  Flame,
  Lightbulb,
  Loader2,
  Mail,
  MessageSquare,
  Pencil,
  Target,
  Users,
} from 'lucide-react';
import { adminApi, type CourseSummary } from '../../../services/adminApi';
import { CommunicationsPanel } from '../../communications/CommunicationsPanel';
import { HomeworkApiError } from '../api/homeworkApi';
import {
  HttpHomeworkMonitoringApiClient,
  type HomeworkMonitoringApiClient,
} from '../api/monitoringApi';
import { FamilySummariesTab } from '../components/monitoring/FamilySummariesTab';
import {
  ExerciseTeacherPreview,
  HomeworkPackEditorModal,
  type EditablePackSummary,
} from '../components/monitoring/HomeworkPackEditorModal';
import { SendReinforcementModal } from '../components/monitoring/SendReinforcementModal';
import { StudentMirrorDrawer } from '../components/monitoring/StudentMirrorDrawer';
import type {
  CourseDashboardStudentRow,
  CourseHomeworkDashboardResponse,
  FamilySummaryBlocks,
  HomeworkPackUpdatePayload,
  HomeworkPackUpdateResponse,
  StudentMirrorViewResponse,
  TeacherHomeworkPackItem,
  WeeklyFamilySummaryTeacher,
} from '../types/monitoring';

const DAY_HEADERS = ['L', 'M', 'X', 'J'] as const;
const WEEKDAY_NAMES = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes'];

type DashboardTab = 'matrix' | 'packs' | 'families' | 'communications';

export interface HomeworkCourseDashboardPageProps {
  courseId?: string;
  apiClient?: HomeworkMonitoringApiClient;
  initialDashboard?: CourseHomeworkDashboardResponse | null;
  initialSummaries?: WeeklyFamilySummaryTeacher[];
}

export const HomeworkCourseDashboardPage: React.FC<
  HomeworkCourseDashboardPageProps
> = ({
  courseId: explicitCourseId,
  apiClient: injectedClient,
  initialDashboard = null,
  initialSummaries = [],
}) => {
  const client = useMemo<HomeworkMonitoringApiClient>(
    () => injectedClient ?? new HttpHomeworkMonitoringApiClient(),
    [injectedClient],
  );
  const [searchParams] = useSearchParams();
  const initialTabParam = searchParams.get('tab');
  const initialCourseParam = searchParams.get('courseId');

  // Reinforcement modal state
  const [reinforcementTarget, setReinforcementTarget] = useState<{
    studentId: string;
    studentName: string;
    preselectedItemId?: string | null;
  } | null>(null);
  const [reinforcementNotice, setReinforcementNotice] = useState<string | null>(
    null,
  );
  const [commStudentId, setCommStudentId] = useState<string | null>(null);

  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<string>(
    explicitCourseId ?? initialCourseParam ?? initialDashboard?.course_id ?? '',
  );
  const [loadingCourses, setLoadingCourses] = useState<boolean>(
    !explicitCourseId && initialDashboard === null,
  );

  const [dashboard, setDashboard] =
    useState<CourseHomeworkDashboardResponse | null>(initialDashboard);
  const [summaries, setSummaries] =
    useState<WeeklyFamilySummaryTeacher[]>(initialSummaries);
  const [generatedPacks, setGeneratedPacks] = useState<
    TeacherHomeworkPackItem[]
  >([]);
  const [packDayFilter, setPackDayFilter] = useState<'all' | number>('all');
  const [packBandFilter, setPackBandFilter] = useState<
    'all' | 'support' | 'core' | 'plus'
  >('all');
  const [editingPack, setEditingPack] = useState<{
    pack: EditablePackSummary;
    defaultApplyToBand: boolean;
  } | null>(null);
  const [loading, setLoading] = useState<boolean>(initialDashboard === null);
  const [error, setError] = useState<string | null>(null);
  const [emptyWeekMessage, setEmptyWeekMessage] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<DashboardTab>(() =>
    initialTabParam === 'packs' ||
    initialTabParam === 'families' ||
    initialTabParam === 'communications'
      ? initialTabParam
      : 'matrix',
  );
  const [copiedStudentId, setCopiedStudentId] = useState<string | null>(null);
  const [copyingStudentId, setCopyingStudentId] = useState<string | null>(null);
  const [copyFeedbackError, setCopyFeedbackError] = useState<string | null>(
    null,
  );
  const [resolvingAlertId, setResolvingAlertId] = useState<string | null>(null);

  // Mirror drawer state
  const [mirrorOpen, setMirrorOpen] = useState<boolean>(false);
  const [mirrorLoading, setMirrorLoading] = useState<boolean>(false);
  const [mirrorError, setMirrorError] = useState<string | null>(null);
  const [mirrorData, setMirrorData] =
    useState<StudentMirrorViewResponse | null>(null);

  // Load real courses from GET /api/v1/courses when no explicit courseId prop is passed
  useEffect(() => {
    if (explicitCourseId || initialDashboard !== null) {
      setLoadingCourses(false);
      return;
    }

    let cancelled = false;
    setLoadingCourses(true);
    void (async () => {
      try {
        const loadedCourses = await adminApi.listCourses();
        if (cancelled) return;
        setCourses(loadedCourses);
        if (loadedCourses.length > 0) {
          setSelectedCourseId((prev) =>
            prev && loadedCourses.some((c) => c.id === prev)
              ? prev
              : loadedCourses[0].id,
          );
        } else {
          setLoading(false);
        }
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof HomeworkApiError
            ? err.message
            : 'No se pudieron cargar los cursos disponibles.',
        );
        setLoading(false);
      } finally {
        if (!cancelled) {
          setLoadingCourses(false);
        }
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [explicitCourseId, initialDashboard]);

  const loadAll = useCallback(async () => {
    if (!selectedCourseId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    setEmptyWeekMessage(null);
    setCopyFeedbackError(null);
    try {
      const dash = await client.getCourseDashboard(selectedCourseId);
      setDashboard(dash);
      const [fam, packsRes] = await Promise.all([
        client.listFamilySummaries({
          courseId: dash.course_id,
          weeklyLogId: dash.weekly_log_id,
        }),
        client.listCourseGeneratedPacks
          ? client
              .listCourseGeneratedPacks(dash.course_id, {
                weeklyLogId: dash.weekly_log_id,
              })
              .catch(() => null)
          : Promise.resolve(null),
      ]);
      setSummaries(fam);
      setGeneratedPacks(packsRes?.packs ?? []);
    } catch (err) {
      setDashboard(null);
      setSummaries([]);
      setGeneratedPacks([]);
      if (err instanceof HomeworkApiError && err.status === 404) {
        setEmptyWeekMessage(
          'Este curso todavía no tiene un parte semanal publicado. Publica la primera semana desde Deberes IA para activar el seguimiento.',
        );
      } else {
        setError(
          err instanceof HomeworkApiError
            ? err.message
            : 'No se pudo cargar el panel de seguimiento de deberes.',
        );
      }
    } finally {
      setLoading(false);
    }
  }, [client, selectedCourseId]);

  useEffect(() => {
    if (initialDashboard !== null || loadingCourses || !selectedCourseId) {
      return;
    }
    void loadAll();
  }, [initialDashboard, loadingCourses, selectedCourseId, loadAll]);

  const activeAlerts = (dashboard?.alerts ?? []).filter(
    (a) => a.resolved_at === null,
  );

  const handleResolveAlert = async (alertId: string) => {
    setResolvingAlertId(alertId);
    try {
      const updated = await client.resolveAlert(alertId);
      setDashboard((prev) =>
        prev
          ? {
              ...prev,
              alerts: prev.alerts.map((a) => (a.id === alertId ? updated : a)),
            }
          : prev,
      );
    } finally {
      setResolvingAlertId(null);
    }
  };

  const handleOpenMirror = async (student: CourseDashboardStudentRow) => {
    if (!dashboard) return;
    setMirrorOpen(true);
    setMirrorLoading(true);
    setMirrorError(null);
    setMirrorData(null);
    try {
      const data = await client.getStudentMirror(
        dashboard.course_id,
        student.student_id,
        dashboard.weekly_log_id,
      );
      setMirrorData(data);
    } catch (err) {
      setMirrorError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cargar la Vista Espejo del alumno.',
      );
    } finally {
      setMirrorLoading(false);
    }
  };

  const handleCopyWeeklyLink = async (student: CourseDashboardStudentRow) => {
    if (!dashboard) return;
    setCopyingStudentId(student.student_id);
    setCopyFeedbackError(null);
    try {
      const res = await client.issueStudentWeeklyLink(
        dashboard.course_id,
        student.student_id,
        dashboard.weekly_log_id,
      );
      const origin =
        typeof window !== 'undefined' ? window.location.origin : '';
      const link = origin ? `${origin}/hw/${res.token}` : res.share_url;
      if (typeof navigator !== 'undefined' && navigator.clipboard) {
        await navigator.clipboard.writeText(link);
      }
      setCopiedStudentId(student.student_id);
      setTimeout(
        () =>
          setCopiedStudentId((curr) =>
            curr === student.student_id ? null : curr,
          ),
        2500,
      );
    } catch (err) {
      setCopyFeedbackError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo generar el enlace semanal del alumno.',
      );
    } finally {
      setCopyingStudentId(null);
    }
  };

  const handleSaveEditedPack = async (
    packId: string,
    payload: HomeworkPackUpdatePayload,
  ): Promise<HomeworkPackUpdateResponse> => {
    if (!client.updateHomeworkPack) {
      throw new Error('Edición de ejercicios no disponible en este cliente.');
    }
    const res = await client.updateHomeworkPack(packId, payload);
    const updatedCount = res.updated_pack_ids.length;
    const skippedCount = res.skipped_started_pack_ids.length;
    setReinforcementNotice(
      updatedCount > 1
        ? `Ejercicios guardados y aplicados a ${updatedCount} packs de la banda ${res.pack.band_snapshot.toUpperCase()}${
            skippedCount > 0
              ? ` (${skippedCount} ya iniciado(s) sin cambios)`
              : ''
          }.`
        : `Ejercicios del pack "${res.pack.pack_title}" guardados correctamente.`,
    );

    if (dashboard && client.listCourseGeneratedPacks) {
      const refreshedPacks = await client
        .listCourseGeneratedPacks(dashboard.course_id, {
          weeklyLogId: dashboard.weekly_log_id,
        })
        .catch(() => null);
      if (refreshedPacks) {
        setGeneratedPacks(refreshedPacks.packs);
      }
    }

    if (mirrorOpen && mirrorData && dashboard) {
      const refreshedMirror = await client
        .getStudentMirror(
          dashboard.course_id,
          mirrorData.student_id,
          dashboard.weekly_log_id,
        )
        .catch(() => null);
      if (refreshedMirror) {
        setMirrorData(refreshedMirror);
      }
    }
    return res;
  };

  const filteredGeneratedPacks = useMemo(
    () =>
      generatedPacks.filter((p) => {
        if (packDayFilter !== 'all' && p.day_index !== packDayFilter) {
          return false;
        }
        if (packBandFilter !== 'all' && p.band_snapshot !== packBandFilter) {
          return false;
        }
        return true;
      }),
    [generatedPacks, packBandFilter, packDayFilter],
  );

  const handleSaveSummaryEdit = async (
    summaryId: string,
    edited: FamilySummaryBlocks,
    status: 'draft' | 'approved',
  ) => {
    const updated = await client.updateFamilySummary(summaryId, {
      teacher_edited_json: edited,
      status,
    });
    setSummaries((prev) => prev.map((s) => (s.id === summaryId ? updated : s)));
  };

  const handleSendSummary = async (
    summaryId: string,
    recipientEmail?: string,
  ) => {
    const res = await client.sendFamilySummary(summaryId, {
      recipient_email: recipientEmail || null,
    });
    setSummaries((prev) =>
      prev.map((s) => (s.id === summaryId ? res.summary : s)),
    );
    return res;
  };

  return (
    <div className="max-w-7xl mx-auto space-y-6">
      {/* Page header */}
      <div className="bg-white rounded-2xl border border-slate-200/90 border-l-4 border-l-sky-600 p-5 shadow-card flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl bg-sky-600 text-white flex items-center justify-center shadow-xs flex-shrink-0">
            <BarChart3 className="w-5 h-5" />
          </span>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
              Seguimiento Semanal y Familias (Deberes IA)
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
              {dashboard
                ? `${dashboard.course_name} · Semana del ${dashboard.week_start_date}`
                : 'Supervisión grupal, Vista Espejo e informes familiares'}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {courses.length > 0 && (
            <select
              aria-label="Seleccionar curso"
              value={selectedCourseId}
              onChange={(e) => setSelectedCourseId(e.target.value)}
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-800 focus:outline-none focus:ring-2 focus:ring-sky-600 focus:bg-white"
            >
              {courses.map((course) => (
                <option key={course.id} value={course.id}>
                  {course.code} — {course.name}
                </option>
              ))}
            </select>
          )}
          <Link
            to="/homework"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl border border-slate-200 bg-slate-50 text-xs font-bold text-slate-700 hover:bg-white hover:border-[#0d3471]/40 transition-colors shadow-2xs"
          >
            <ClipboardCheck className="w-4 h-4 text-[#0d3471]" />
            Checklist semanal
          </Link>
        </div>
      </div>

      {/* Loading / Error / Empty states */}
      {(loading || loadingCourses) && (
        <div className="bg-white border border-slate-200/90 rounded-2xl p-10 text-center shadow-card">
          <Loader2 className="w-8 h-8 text-sky-600 animate-spin mx-auto mb-2" />
          <p className="text-sm font-semibold text-slate-600">
            Cargando seguimiento semanal...
          </p>
        </div>
      )}

      {!loading && !loadingCourses && error && (
        <div className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-sm font-semibold text-rose-800 shadow-xs">
          {error}
        </div>
      )}

      {!loading && !loadingCourses && !error && !selectedCourseId && (
        <div className="bg-white border border-slate-200/90 rounded-2xl p-10 text-center space-y-3 shadow-card">
          <BookOpen className="w-10 h-10 text-slate-300 mx-auto" />
          <p className="text-sm font-bold text-slate-800">
            No tienes cursos asignados todavía
          </p>
          <p className="text-xs text-slate-500">
            Solicita a Dirección la asignación a un curso o créalo desde el
            módulo de Cursos.
          </p>
        </div>
      )}

      {!loading && !loadingCourses && !error && emptyWeekMessage && (
        <div className="bg-white border border-slate-200/90 rounded-2xl p-10 text-center space-y-4 shadow-card">
          <ClipboardCheck className="w-10 h-10 text-[#0d3471]/60 mx-auto" />
          <div className="space-y-1 max-w-md mx-auto">
            <h2 className="text-base font-bold text-slate-900">
              Aún no hay semana publicada en este curso
            </h2>
            <p className="text-xs text-slate-600">{emptyWeekMessage}</p>
          </div>
          <Link
            to="/homework"
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#0d3471] text-white text-xs font-bold hover:bg-[#092654]"
          >
            <ClipboardCheck className="w-4 h-4" />
            Ir a Deberes IA y publicar semana
          </Link>
        </div>
      )}

      {copyFeedbackError && (
        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800">
          {copyFeedbackError}
        </div>
      )}

      {reinforcementNotice && (
        <div
          role="status"
          className="p-3.5 rounded-xl bg-emerald-50 border border-emerald-200 text-xs font-semibold text-emerald-900 flex items-center justify-between gap-3"
        >
          <span>{reinforcementNotice}</span>
          <button
            type="button"
            onClick={() => setReinforcementNotice(null)}
            className="text-emerald-700 hover:text-emerald-950 font-bold cursor-pointer"
          >
            Cerrar
          </button>
        </div>
      )}

      {!loading && !loadingCourses && !error && dashboard && (
        <>
          {/* Top Active Alerts section */}
          <section
            data-tour="dash-alerts"
            aria-label="Alertas activas"
            className="bg-white border border-slate-200/90 rounded-2xl p-5 shadow-card space-y-3"
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bell className="w-4 h-4 text-[#c81414]" />
                <h2 className="text-sm font-bold text-slate-900">
                  Alertas activas ({activeAlerts.length})
                </h2>
              </div>
              <span className="text-xs text-slate-500">
                Individuales y grupales (miércoles 20:00 / sábado 10:00)
              </span>
            </div>

            {activeAlerts.length === 0 ? (
              <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-xl px-3.5 py-2.5 font-semibold inline-flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" />
                Sin alertas pendientes esta semana.
              </p>
            ) : (
              <div className="space-y-2">
                {activeAlerts.map((alert) => (
                  <div
                    key={alert.id}
                    className={`flex flex-wrap items-center justify-between gap-3 px-4 py-3 rounded-xl border ${
                      alert.severity === 'high'
                        ? 'bg-rose-50/70 border-rose-200 text-rose-950'
                        : 'bg-amber-50/70 border-amber-200 text-amber-950'
                    }`}
                  >
                    <div className="flex items-start gap-2.5 min-w-0">
                      <AlertTriangle
                        className={`w-4 h-4 mt-0.5 flex-shrink-0 ${
                          alert.severity === 'high'
                            ? 'text-rose-600'
                            : 'text-amber-600'
                        }`}
                      />
                      <div className="text-xs sm:text-sm">
                        <span className="font-bold mr-2 uppercase text-[11px]">
                          {alert.alert_type === 'high_error_group'
                            ? 'Alerta grupal'
                            : alert.alert_type === 'inactive_student'
                              ? 'Inactividad'
                              : 'Alto error'}
                        </span>
                        <span>{alert.message}</span>
                      </div>
                    </div>
                    <button
                      type="button"
                      disabled={resolvingAlertId === alert.id}
                      onClick={() => void handleResolveAlert(alert.id)}
                      className="px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-xs font-bold text-slate-800 hover:bg-slate-50 disabled:opacity-50"
                    >
                      Marcar como vista
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Tabs: Seguimiento semanal, Ejercicios generados, Resúmenes para familias, Comunicaciones */}
          <div
            data-tour="dash-tabs"
            className="inline-flex flex-wrap items-center gap-1.5 bg-white p-1.5 rounded-2xl border border-slate-200/90 shadow-xs"
          >
            <button
              type="button"
              data-tour="dash-tab-matrix"
              onClick={() => setActiveTab('matrix')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-all cursor-pointer ${
                activeTab === 'matrix'
                  ? 'bg-sky-600 text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <Users className="w-4 h-4" />
              Matriz semanal ({dashboard.students.length})
            </button>
            <button
              type="button"
              data-tour="dash-tab-packs"
              onClick={() => setActiveTab('packs')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-all cursor-pointer ${
                activeTab === 'packs'
                  ? 'bg-sky-600 text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <FileEdit className="w-4 h-4" />
              Ejercicios generados ({generatedPacks.length})
            </button>
            <button
              type="button"
              data-tour="dash-tab-families"
              onClick={() => setActiveTab('families')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-all cursor-pointer ${
                activeTab === 'families'
                  ? 'bg-sky-600 text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <Mail className="w-4 h-4" />
              Resúmenes para familias ({summaries.length})
            </button>
            <button
              type="button"
              data-tour="dash-tab-comms"
              onClick={() => {
                setCommStudentId(null);
                setActiveTab('communications');
              }}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-all cursor-pointer ${
                activeTab === 'communications'
                  ? 'bg-sky-600 text-white shadow-xs'
                  : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`}
            >
              <MessageSquare className="w-4 h-4" />
              Comunicaciones
            </button>
          </div>

          {activeTab === 'matrix' ? (
            <div className="bg-white border border-slate-200/90 rounded-2xl overflow-hidden shadow-card">
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="bg-slate-100/80 border-b border-slate-200 text-[11px] font-extrabold uppercase tracking-wider text-slate-600">
                      <th className="px-4 py-3">Alumno</th>
                      <th className="px-3 py-3">Banda privada</th>
                      {DAY_HEADERS.map((d) => (
                        <th key={d} className="px-2 py-3 text-center">
                          {d}
                        </th>
                      ))}
                      <th className="px-3 py-3 text-center">Quiz Viernes</th>
                      <th className="px-3 py-3 text-center">Racha</th>
                      <th className="px-4 py-3 text-right">Acciones</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-sm">
                    {dashboard.students.map((row) => (
                      <tr
                        key={row.student_id}
                        className="hover:bg-slate-50/80 transition-colors"
                      >
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setCommStudentId(row.student_id);
                                setActiveTab('communications');
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-xs font-bold text-emerald-800 hover:bg-emerald-100 cursor-pointer"
                            >
                              <MessageSquare className="w-3.5 h-3.5" />
                              Mensaje
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setReinforcementTarget({
                                  studentId: row.student_id,
                                  studentName: row.full_name,
                                  preselectedItemId: null,
                                })
                              }
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-xs font-bold text-indigo-800 hover:bg-indigo-100 cursor-pointer"
                            >
                              <Target className="w-3.5 h-3.5" />
                              Refuerzo
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleOpenMirror(row)}
                              className="font-bold text-slate-900 hover:text-[#0d3471] text-left"
                            >
                              {row.full_name}
                            </button>
                            {row.active_alerts_count > 0 && (
                              <span className="px-2 py-0.5 rounded-full bg-rose-100 text-rose-800 text-[10px] font-extrabold">
                                {row.active_alerts_count} alerta
                                {row.active_alerts_count > 1 ? 's' : ''}
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-3 py-3">
                          <span className="px-2.5 py-0.5 rounded-full text-xs font-bold uppercase bg-slate-100 text-slate-700">
                            {row.learning_band}
                          </span>
                        </td>
                        {row.days.slice(0, 4).map((cell) => (
                          <td
                            key={cell.day_index}
                            className="px-2 py-3 text-center"
                          >
                            {cell.status === 'completed' ? (
                              <CheckCircle2 className="w-5 h-5 text-emerald-600 mx-auto" />
                            ) : (
                              <span className="inline-block w-2.5 h-2.5 rounded-full bg-slate-200" />
                            )}
                          </td>
                        ))}
                        <td className="px-3 py-3 text-center font-bold">
                          {row.friday_quiz_score !== null ? (
                            <span
                              className={
                                row.friday_quiz_score >= 80
                                  ? 'text-emerald-700'
                                  : 'text-amber-700'
                              }
                            >
                              {Math.round(row.friday_quiz_score)}%
                            </span>
                          ) : (
                            <span className="text-slate-400">—</span>
                          )}
                        </td>
                        <td className="px-3 py-3 text-center">
                          <span className="inline-flex items-center gap-1 font-bold text-orange-700">
                            <Flame className="w-4 h-4" />
                            {row.current_streak}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <div className="inline-flex items-center gap-2">
                            <button
                              type="button"
                              disabled={copyingStudentId === row.student_id}
                              onClick={() => void handleCopyWeeklyLink(row)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-slate-200 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                            >
                              {copiedStudentId === row.student_id ? (
                                <>
                                  <Check className="w-3.5 h-3.5 text-emerald-600" />
                                  Copiado
                                </>
                              ) : (
                                <>
                                  <Copy className="w-3.5 h-3.5" />
                                  Copiar enlace semanal
                                </>
                              )}
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setCommStudentId(row.student_id);
                                setActiveTab('communications');
                              }}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-emerald-200 bg-emerald-50 text-xs font-bold text-emerald-800 hover:bg-emerald-100 cursor-pointer"
                            >
                              <MessageSquare className="w-3.5 h-3.5" />
                              Mensaje
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setReinforcementTarget({
                                  studentId: row.student_id,
                                  studentName: row.full_name,
                                  preselectedItemId: null,
                                })
                              }
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg border border-indigo-200 bg-indigo-50 text-xs font-bold text-indigo-800 hover:bg-indigo-100 cursor-pointer"
                            >
                              <Target className="w-3.5 h-3.5" />
                              Refuerzo
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleOpenMirror(row)}
                              className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[#0d3471] text-white text-xs font-bold hover:bg-[#092654]"
                            >
                              <Eye className="w-3.5 h-3.5" />
                              Vista Espejo
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : activeTab === 'packs' ? (
            <div className="space-y-4">
              {/* Filters bar for generated packs */}
              <div className="bg-white border border-slate-200/90 rounded-2xl p-4 shadow-card flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs font-bold text-slate-500 mr-1">
                    Día:
                  </span>
                  {(['all', 1, 2, 3, 4, 5] as const).map((day) => (
                    <button
                      key={String(day)}
                      type="button"
                      onClick={() => setPackDayFilter(day)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                        packDayFilter === day
                          ? 'bg-[#0d3471] text-white'
                          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                      }`}
                    >
                      {day === 'all'
                        ? 'Todos'
                        : `${WEEKDAY_NAMES[day - 1]}${day === 5 ? ' ★' : ''}`}
                    </button>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-xs font-bold text-slate-500 mr-1">
                    Banda:
                  </span>
                  {(['all', 'support', 'core', 'plus'] as const).map((band) => (
                    <button
                      key={band}
                      type="button"
                      onClick={() => setPackBandFilter(band)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold uppercase cursor-pointer ${
                        packBandFilter === band
                          ? 'bg-sky-600 text-white'
                          : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                      }`}
                    >
                      {band === 'all' ? 'Todas' : band}
                    </button>
                  ))}
                </div>
              </div>

              {filteredGeneratedPacks.length === 0 ? (
                <div className="bg-white border border-slate-200/90 rounded-2xl p-10 text-center space-y-2 shadow-card">
                  <FileEdit className="w-8 h-8 text-slate-300 mx-auto" />
                  <p className="text-sm font-bold text-slate-800">
                    No hay ejercicios generados para el filtro seleccionado
                  </p>
                  <p className="text-xs text-slate-500">
                    Cuando publiques la semana o un día desde Deberes IA, los
                    packs generados aparecerán aquí para revisarlos y editarlos.
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  {filteredGeneratedPacks.map((pack) => {
                    const dayName =
                      WEEKDAY_NAMES[pack.day_index - 1] ??
                      `Día ${pack.day_index}`;
                    const isCompleted = pack.status === 'completed';
                    return (
                      <div
                        key={pack.id}
                        className="bg-white border border-slate-200/90 rounded-2xl overflow-hidden shadow-card"
                      >
                        <div className="px-5 py-3.5 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
                          <div>
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-[#0d3471] text-white">
                                {dayName}
                              </span>
                              <span className="px-2 py-0.5 rounded-md text-[11px] font-bold uppercase bg-sky-100 text-sky-900">
                                {pack.band_snapshot}
                              </span>
                              <span className="text-xs font-bold text-slate-900">
                                {pack.student_full_name}
                              </span>
                              <span
                                className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                                  isCompleted
                                    ? 'bg-emerald-100 text-emerald-800'
                                    : pack.status === 'in_progress'
                                      ? 'bg-amber-100 text-amber-800'
                                      : 'bg-slate-200 text-slate-700'
                                }`}
                              >
                                {pack.status}
                              </span>
                            </div>
                            <p className="text-xs text-slate-600 mt-1">
                              <strong>
                                {pack.pack_title || 'Pack de práctica'}
                              </strong>{' '}
                              · {pack.exercises_json.length} ejercicios · ~
                              {pack.estimated_minutes} min · {pack.target_date}
                            </p>
                          </div>

                          <button
                            type="button"
                            disabled={isCompleted}
                            title={
                              isCompleted
                                ? 'Este pack ya fue completado por el alumno'
                                : 'Editar los ejercicios de este pack'
                            }
                            onClick={() =>
                              setEditingPack({
                                pack,
                                defaultApplyToBand: true,
                              })
                            }
                            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                          >
                            <Pencil className="w-3.5 h-3.5" />
                            {isCompleted ? 'Completado' : 'Editar ejercicios'}
                          </button>
                        </div>

                        <div className="divide-y divide-slate-100">
                          {pack.exercises_json.map((ex, idx) => (
                            <div
                              key={`${pack.id}-${ex.exercise_id}-${idx}`}
                              className="p-4 space-y-2"
                            >
                              <ExerciseTeacherPreview
                                exercise={ex}
                                index={idx}
                              />
                              {(ex.hint || ex.explanation) && (
                                <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
                                  {ex.hint && (
                                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200/80 text-amber-900">
                                      <Lightbulb className="w-3 h-3 text-amber-600" />
                                      <strong>Pista:</strong> {ex.hint}
                                    </span>
                                  )}
                                  {ex.explanation && (
                                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-50 border border-slate-200 text-slate-600">
                                      <strong>Explicación:</strong>{' '}
                                      {String(ex.explanation)}
                                    </span>
                                  )}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          ) : activeTab === 'families' ? (
            <FamilySummariesTab
              summaries={summaries}
              onSaveEdit={handleSaveSummaryEdit}
              onSendSummary={handleSendSummary}
            />
          ) : (
            <CommunicationsPanel
              mode="teacher"
              courseId={dashboard.course_id}
              students={dashboard.students.map((s) => ({
                studentId: s.student_id,
                studentName: s.full_name,
                courseId: dashboard.course_id,
                courseName: dashboard.course_name,
              }))}
              preselectedStudentId={commStudentId}
            />
          )}
        </>
      )}

      {/* Mirror View slide-over drawer */}
      <StudentMirrorDrawer
        isOpen={mirrorOpen}
        loading={mirrorLoading}
        error={mirrorError}
        mirror={mirrorData}
        onClose={() => setMirrorOpen(false)}
        onEditPack={(pack) =>
          setEditingPack({
            pack,
            defaultApplyToBand: false,
          })
        }
        onSendReinforcement={
          mirrorData
            ? (itemId) => {
                setReinforcementTarget({
                  studentId: mirrorData.student_id,
                  studentName: mirrorData.full_name,
                  preselectedItemId: itemId ?? null,
                });
              }
            : undefined
        }
      />

      {/* Generated Homework Pack Visual Editor Modal */}
      <HomeworkPackEditorModal
        isOpen={Boolean(editingPack)}
        pack={editingPack?.pack ?? null}
        defaultApplyToBand={editingPack?.defaultApplyToBand ?? true}
        onClose={() => setEditingPack(null)}
        onSave={handleSaveEditedPack}
      />

      {/* Individual Reinforcement Modal */}
      {dashboard && reinforcementTarget && (
        <SendReinforcementModal
          isOpen={Boolean(reinforcementTarget)}
          onClose={() => setReinforcementTarget(null)}
          courseId={dashboard.course_id}
          curriculumProfileId={
            courses.find((c) => c.id === dashboard.course_id)
              ?.curriculum_profile_id ?? null
          }
          studentId={reinforcementTarget.studentId}
          studentName={reinforcementTarget.studentName}
          preselectedItemId={reinforcementTarget.preselectedItemId}
          monitoringClient={client}
          onSent={(pack) => {
            setReinforcementNotice(
              `Refuerzo "${pack.pack_title}" (${pack.exercise_count} ejercicios) enviado a ${reinforcementTarget.studentName}.`,
            );
          }}
        />
      )}
    </div>
  );
};
