import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  BarChart3,
  BookOpen,
  Calendar,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Info,
  Lock,
  RefreshCw,
  Save,
  Search,
  Send,
  Sparkles,
  X,
} from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { EmptyState } from '../../../components/ui/EmptyState';
import { LoadingSpinner } from '../../../components/ui/LoadingSpinner';
import { useAuth } from '../../../contexts/AuthContext';
import { useData } from '../../../contexts/DataContext';
import { useToast } from '../../../contexts/ToastContext';
import type { HomeworkApiClient } from '../api/homeworkApi';
import { HomeworkApiError } from '../api/homeworkApi';
import { createDefaultHomeworkApiClient } from '../api/homeworkPreviewClient';
import { CourseBandsDrawer } from '../components/CourseBandsDrawer';
import { CurriculumUnitAccordion } from '../components/CurriculumUnitAccordion';
import { PublishWeeklyLogModal } from '../components/PublishWeeklyLogModal';
import type {
  CurriculumItemTree,
  CurriculumProfileSummary,
  CurriculumProfileTree,
  CurriculumUnitTree,
  HomeworkCourseOption,
  TermFilter,
  UnitTypeFilter,
  WeeklyClassLog,
} from '../types/homework';
import {
  countItemsByUnitType,
  filterCurriculumTree,
} from '../utils/treeUtils';
import {
  formatWeekRangeLabel,
  getCurrentMondayIsoDate,
  shiftMondayIsoDate,
  toMondayIsoDate,
} from '../utils/weekUtils';

export interface WeeklyLogChecklistPageProps {
  apiClient?: HomeworkApiClient;
}

const MAX_TEACHER_NOTES_LENGTH = 2000;

export const WeeklyLogChecklistPage: React.FC<WeeklyLogChecklistPageProps> = ({
  apiClient: injectedClient,
}) => {
  const apiClient = useMemo(
    () => injectedClient ?? createDefaultHomeworkApiClient(),
    [injectedClient],
  );
  const { currentUser, role } = useAuth();
  const { courses: dataCourses } = useData();
  const { showToast } = useToast();

  // Courses & profiles state
  const [courseOptions, setCourseOptions] = useState<HomeworkCourseOption[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<string>('');
  const [profiles, setProfiles] = useState<CurriculumProfileSummary[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('');
  const [weekStartDate, setWeekStartDate] = useState<string>(() =>
    getCurrentMondayIsoDate(),
  );

  // Tree & weekly log state
  const [profileTree, setProfileTree] = useState<CurriculumProfileTree | null>(
    null,
  );
  const [weeklyLogs, setWeeklyLogs] = useState<WeeklyClassLog[]>([]);
  const [selectedItemIds, setSelectedItemIds] = useState<string[]>([]);
  const [teacherNotes, setTeacherNotes] = useState<string>('');
  const [isDirty, setIsDirty] = useState<boolean>(false);

  // Filters & accordion state
  const [unitTypeFilter, setUnitTypeFilter] = useState<UnitTypeFilter>('all');
  const [termFilter, setTermFilter] = useState<TermFilter>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [expandedUnitIds, setExpandedUnitIds] = useState<ReadonlySet<string>>(
    () => new Set(),
  );

  // UI states (Loading / Error / Success / Modals)
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(true);
  const [isLoadingWorkspace, setIsLoadingWorkspace] = useState<boolean>(false);
  const [pageError, setPageError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [successNotice, setSuccessNotice] = useState<string | null>(null);
  const [isSavingDraft, setIsSavingDraft] = useState<boolean>(false);
  const [isPublishModalOpen, setIsPublishModalOpen] = useState<boolean>(false);
  const [isPublishing, setIsPublishing] = useState<boolean>(false);
  const [publishError, setPublishError] = useState<string | null>(null);
  const [isBandsDrawerOpen, setIsBandsDrawerOpen] = useState<boolean>(false);
  const [rosterStudentCount, setRosterStudentCount] = useState<number | null>(
    null,
  );

  // 1. Bootstrap available profiles & courses
  const bootstrap = useCallback(async () => {
    setIsBootstrapping(true);
    setPageError(null);
    try {
      const [loadedProfiles, previewCourses] = await Promise.all([
        apiClient.listProfiles(),
        apiClient.listTeacherCourses
          ? apiClient.listTeacherCourses()
          : Promise.resolve<HomeworkCourseOption[]>([]),
      ]);
      setProfiles(loadedProfiles);

      const defaultProfileId = loadedProfiles[0]?.id ?? '';
      let resolvedCourses: HomeworkCourseOption[] = previewCourses;

      if (resolvedCourses.length === 0) {
        const visibleCourses =
          role === 'admin'
            ? dataCourses
            : dataCourses.filter(
                (course) => !currentUser || course.teacherId === currentUser.id,
              );
        resolvedCourses = visibleCourses.map((course) => ({
          id: course.id,
          code: course.code,
          name: course.name,
          level: course.level,
          curriculum_profile_id: defaultProfileId || null,
        }));
      }

      setCourseOptions(resolvedCourses);
      const firstCourse = resolvedCourses[0];
      setSelectedCourseId((prev) =>
        prev && resolvedCourses.some((c) => c.id === prev)
          ? prev
          : (firstCourse?.id ?? ''),
      );
      setSelectedProfileId((prev) =>
        prev && loadedProfiles.some((p) => p.id === prev)
          ? prev
          : (firstCourse?.curriculum_profile_id ?? defaultProfileId),
      );
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cargar el catálogo curricular de Deberes IA.';
      setPageError(message);
    } finally {
      setIsBootstrapping(false);
    }
  }, [apiClient, currentUser, dataCourses, role]);

  useEffect(() => {
    void bootstrap();
  }, [bootstrap]);

  // 2. Load curriculum tree (with covered_weeks) & course weekly log history
  const loadCourseWorkspace = useCallback(async () => {
    if (!selectedProfileId) {
      setProfileTree(null);
      setWeeklyLogs([]);
      return;
    }
    setIsLoadingWorkspace(true);
    setPageError(null);
    setActionError(null);
    try {
      const [tree, logs] = await Promise.all([
        apiClient.getProfileTree(
          selectedProfileId,
          selectedCourseId || undefined,
        ),
        selectedCourseId
          ? apiClient.listWeeklyLogs(selectedCourseId)
          : Promise.resolve<WeeklyClassLog[]>([]),
      ]);
      setProfileTree(tree);
      setWeeklyLogs(logs);
      setExpandedUnitIds(new Set(tree.units.map((u) => u.id)));
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cargar el árbol curricular del curso.';
      setPageError(message);
    } finally {
      setIsLoadingWorkspace(false);
    }
  }, [apiClient, selectedCourseId, selectedProfileId]);

  useEffect(() => {
    if (!isBootstrapping && selectedProfileId) {
      void loadCourseWorkspace();
    }
  }, [isBootstrapping, selectedProfileId, loadCourseWorkspace]);

  // Active log matching selected week_start_date
  const activeWeekLog = useMemo(
    () =>
      weeklyLogs.find((log) => log.week_start_date === weekStartDate) ?? null,
    [weeklyLogs, weekStartDate],
  );

  // Sync editor selection & notes whenever active week or course log changes
  useEffect(() => {
    if (activeWeekLog) {
      setSelectedItemIds([...activeWeekLog.curriculum_item_ids]);
      setTeacherNotes(activeWeekLog.teacher_notes ?? '');
    } else {
      setSelectedItemIds([]);
      setTeacherNotes('');
    }
    setIsDirty(false);
    setActionError(null);
    setSuccessNotice(null);
  }, [activeWeekLog, selectedCourseId, weekStartDate]);

  // Derived collections
  const selectedCourse = useMemo(
    () => courseOptions.find((c) => c.id === selectedCourseId) ?? null,
    [courseOptions, selectedCourseId],
  );

  const selectedItemSet = useMemo(
    () => new Set(selectedItemIds),
    [selectedItemIds],
  );

  const allItemsById = useMemo(() => {
    const map = new Map<string, CurriculumItemTree>();
    if (!profileTree) {
      return map;
    }
    for (const unit of profileTree.units) {
      for (const item of unit.items) {
        map.set(item.id, item);
      }
    }
    return map;
  }, [profileTree]);

  const selectedItemsDetailed = useMemo(
    () =>
      selectedItemIds
        .map((id) => allItemsById.get(id))
        .filter((item): item is CurriculumItemTree => item !== undefined),
    [allItemsById, selectedItemIds],
  );

  const unitTypeCounts = useMemo(
    () => countItemsByUnitType(profileTree?.units ?? [], termFilter),
    [profileTree, termFilter],
  );

  const filteredUnits = useMemo(
    () =>
      filterCurriculumTree(profileTree?.units ?? [], {
        unitType: unitTypeFilter,
        term: termFilter,
        searchQuery,
      }),
    [profileTree, unitTypeFilter, termFilter, searchQuery],
  );

  // Selection handlers
  const handleToggleItem = useCallback((itemId: string) => {
    setSelectedItemIds((prev) =>
      prev.includes(itemId)
        ? prev.filter((id) => id !== itemId)
        : [...prev, itemId],
    );
    setIsDirty(true);
    setActionError(null);
    setSuccessNotice(null);
  }, []);

  const handleToggleUnitItems = useCallback(
    (unit: CurriculumUnitTree, selectAll: boolean) => {
      const unitIds = unit.items.map((item) => item.id);
      setSelectedItemIds((prev) => {
        if (selectAll) {
          const set = new Set(prev);
          for (const id of unitIds) {
            set.add(id);
          }
          return Array.from(set);
        }
        const removeSet = new Set(unitIds);
        return prev.filter((id) => !removeSet.has(id));
      });
      setIsDirty(true);
      setActionError(null);
      setSuccessNotice(null);
    },
    [],
  );

  const handleToggleExpand = useCallback((unitId: string) => {
    setExpandedUnitIds((prev) => {
      const next = new Set(prev);
      if (next.has(unitId)) {
        next.delete(unitId);
      } else {
        next.add(unitId);
      }
      return next;
    });
  }, []);

  // Persistence helper: creates or updates the WeeklyClassLog for the active week
  const persistWeeklyLog = useCallback(async (): Promise<WeeklyClassLog> => {
    if (!selectedCourseId) {
      throw new HomeworkApiError(
        400,
        'COURSE_REQUIRED',
        'Selecciona un curso antes de guardar el parte semanal.',
      );
    }

    const normalizedNotes =
      teacherNotes.trim().length > 0 ? teacherNotes.trim() : null;

    let saved: WeeklyClassLog;
    if (activeWeekLog) {
      saved = await apiClient.updateWeeklyLog(activeWeekLog.id, {
        curriculum_item_ids: selectedItemIds,
        teacher_notes: normalizedNotes,
      });
    } else {
      saved = await apiClient.createWeeklyLog({
        course_id: selectedCourseId,
        week_start_date: weekStartDate,
        curriculum_item_ids: selectedItemIds,
        teacher_notes: normalizedNotes,
      });
    }

    setWeeklyLogs((prev) => {
      const exists = prev.some((l) => l.id === saved.id);
      const next = exists
        ? prev.map((l) => (l.id === saved.id ? saved : l))
        : [saved, ...prev];
      return next.sort((a, b) =>
        b.week_start_date.localeCompare(a.week_start_date),
      );
    });
    setIsDirty(false);
    return saved;
  }, [
    activeWeekLog,
    apiClient,
    selectedCourseId,
    selectedItemIds,
    teacherNotes,
    weekStartDate,
  ]);

  const handleSaveDraft = async () => {
    setIsSavingDraft(true);
    setActionError(null);
    setSuccessNotice(null);
    try {
      const saved = await persistWeeklyLog();
      const notice =
        saved.status === 'published'
          ? 'Cambios del parte publicado guardados correctamente.'
          : 'Borrador semanal guardado correctamente.';
      setSuccessNotice(notice);
      showToast('success', 'Parte guardado', notice);
      // Refresh tree coverage badges quietly
      if (selectedProfileId) {
        const refreshedTree = await apiClient.getProfileTree(
          selectedProfileId,
          selectedCourseId || undefined,
        );
        setProfileTree(refreshedTree);
      }
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo guardar el borrador semanal.';
      setActionError(message);
      showToast('error', 'Error al guardar', message);
    } finally {
      setIsSavingDraft(false);
    }
  };

  const handleConfirmPublish = async () => {
    setIsPublishing(true);
    setPublishError(null);
    setActionError(null);
    setSuccessNotice(null);
    try {
      const currentLog =
        !activeWeekLog || isDirty ? await persistWeeklyLog() : activeWeekLog;
      const published = await apiClient.publishWeeklyLog(currentLog.id);

      setWeeklyLogs((prev) =>
        prev.map((l) => (l.id === published.id ? published : l)),
      );
      setIsDirty(false);
      setIsPublishModalOpen(false);

      const message = `Parte de la semana ${formatWeekRangeLabel(weekStartDate)} publicado (${published.curriculum_item_ids.length} ítems).`;
      setSuccessNotice(message);
      showToast('success', 'Deberes publicados', message);

      if (selectedProfileId) {
        const refreshedTree = await apiClient.getProfileTree(
          selectedProfileId,
          selectedCourseId || undefined,
        );
        setProfileTree(refreshedTree);
      }
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo publicar el parte semanal.';
      setPublishError(message);
      showToast('error', 'Error al publicar', message);
    } finally {
      setIsPublishing(false);
    }
  };

  const isPublishedWeek = activeWeekLog?.status === 'published';

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <span className="w-9 h-9 rounded-xl bg-[#0d3471] text-white flex items-center justify-center shadow-xs">
              <ClipboardCheck className="w-5 h-5" />
            </span>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
                  Deberes IA — Visto esta semana
                </h1>
                {activeWeekLog ? (
                  <span
                    className={`text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${
                      isPublishedWeek
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : 'bg-amber-50 text-amber-800 border-amber-200'
                    }`}
                  >
                    {isPublishedWeek ? 'Publicado' : 'Borrador'}
                  </span>
                ) : (
                  <span className="text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full border bg-slate-100 text-slate-600 border-slate-200">
                    Sin iniciar
                  </span>
                )}
              </div>
              <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
                Marca los contenidos trabajados en clase y publica el parte semanal en menos de 60 segundos.
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/homework/dashboard"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
          >
            <BarChart3 className="w-4 h-4 text-[#0d3471]" />
            Seguimiento y Familias
          </Link>
          <Button
            type="button"
            variant="outline"
            size="md"
            icon={<Lock className="w-4 h-4 text-[#0d3471]" />}
            disabled={!selectedCourseId}
            onClick={() => setIsBandsDrawerOpen(true)}
          >
            Bandas del curso
            {rosterStudentCount !== null && (
              <span className="ml-1 px-1.5 py-0.5 text-[11px] rounded-full bg-slate-100 text-slate-700 font-semibold">
                {rosterStudentCount}
              </span>
            )}
          </Button>
        </div>
      </div>

      {/* Dev-only preview mode notice (never shown in PROD) */}
      {apiClient.mode === 'dev_preview' && (
        <div className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-blue-50/70 px-4 py-2.5 text-xs text-[#0d3471]">
          <Info className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <span>
            <strong>Modo vista previa local (desarrollo):</strong> trabajando con currículo GET 3 de muestra sin token JWT activo. Con sesión JWT real se conectará directamente a{' '}
            <code className="font-mono">/api/v1/homework</code>.
          </span>
        </div>
      )}

      {/* Course & Week selectors */}
      <div className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-2xs grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
        {/* Course selector */}
        <div className="lg:col-span-5">
          <label
            htmlFor="homework-course-select"
            className="block text-xs font-semibold text-slate-700 mb-1.5"
          >
            Curso
          </label>
          <select
            id="homework-course-select"
            value={selectedCourseId}
            disabled={isBootstrapping || courseOptions.length === 0}
            onChange={(e) => {
              const nextCourseId = e.target.value;
              setSelectedCourseId(nextCourseId);
              setRosterStudentCount(null);
              const nextCourse = courseOptions.find(
                (c) => c.id === nextCourseId,
              );
              if (nextCourse?.curriculum_profile_id) {
                setSelectedProfileId(nextCourse.curriculum_profile_id);
              }
            }}
            className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#0d3471] focus:border-[#0d3471] disabled:bg-slate-50"
          >
            {courseOptions.length === 0 ? (
              <option value="">Sin cursos disponibles</option>
            ) : (
              courseOptions.map((course) => (
                <option key={course.id} value={course.id}>
                  {course.code} — {course.name}
                </option>
              ))
            )}
          </select>
        </div>

        {/* Curriculum profile selector (multi-level support) */}
        {profiles.length > 1 && (
          <div className="lg:col-span-2">
            <label
              htmlFor="homework-profile-select"
              className="block text-xs font-semibold text-slate-700 mb-1.5"
            >
              Nivel curricular
            </label>
            <select
              id="homework-profile-select"
              value={selectedProfileId}
              onChange={(e) => setSelectedProfileId(e.target.value)}
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            >
              {profiles.map((profile) => (
                <option key={profile.id} value={profile.id}>
                  {profile.code}
                </option>
              ))}
            </select>
          </div>
        )}

        {/* Week selector (always Monday) */}
        <div className={profiles.length > 1 ? 'lg:col-span-5' : 'lg:col-span-7'}>
          <label
            htmlFor="homework-week-input"
            className="block text-xs font-semibold text-slate-700 mb-1.5"
          >
            Semana activa (lunes)
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center rounded-xl border border-slate-200 bg-slate-50/70 p-0.5">
              <button
                type="button"
                aria-label="Semana anterior"
                onClick={() =>
                  setWeekStartDate((prev) => shiftMondayIsoDate(prev, -1))
                }
                className="p-1.5 rounded-lg text-slate-600 hover:bg-white hover:text-[#0d3471] transition-colors cursor-pointer"
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
              <button
                type="button"
                onClick={() => setWeekStartDate(getCurrentMondayIsoDate())}
                className="px-2.5 py-1 text-xs font-semibold text-slate-700 hover:text-[#0d3471] cursor-pointer"
              >
                Esta semana
              </button>
              <button
                type="button"
                aria-label="Semana siguiente"
                onClick={() =>
                  setWeekStartDate((prev) => shiftMondayIsoDate(prev, 1))
                }
                className="p-1.5 rounded-lg text-slate-600 hover:bg-white hover:text-[#0d3471] transition-colors cursor-pointer"
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>

            <div className="relative">
              <Calendar className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
              <input
                id="homework-week-input"
                type="date"
                value={weekStartDate}
                onChange={(e) => {
                  if (e.target.value) {
                    setWeekStartDate(toMondayIsoDate(e.target.value));
                  }
                }}
                className="rounded-xl border border-slate-200 bg-white pl-9 pr-3 py-1.5 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
              />
            </div>

            <span className="text-xs font-medium text-slate-600">
              {formatWeekRangeLabel(weekStartDate)}
            </span>
          </div>
        </div>
      </div>

      {/* Feedback alerts */}
      {actionError && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
        >
          <AlertCircle className="w-5 h-5 text-[#c81414] flex-shrink-0 mt-0.5" />
          <span className="flex-1">{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError(null)}
            aria-label="Cerrar aviso de error"
            className="text-red-500 hover:text-red-800 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {successNotice && (
        <div
          role="status"
          className="flex items-center gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          <CheckCircle2 className="w-5 h-5 text-emerald-600 flex-shrink-0" />
          <span className="flex-1 font-medium">{successNotice}</span>
          <button
            type="button"
            onClick={() => setSuccessNotice(null)}
            aria-label="Cerrar aviso de éxito"
            className="text-emerald-600 hover:text-emerald-900 cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Main Content Area: Loading / Error / Empty / Split Checklist Workspace */}
      {isBootstrapping || isLoadingWorkspace ? (
        <div className="bg-white rounded-2xl border border-slate-200 p-14 flex flex-col items-center justify-center gap-3 text-slate-500">
          <LoadingSpinner size="lg" />
          <p className="text-sm font-medium">
            Cargando catálogo curricular y parte semanal...
          </p>
        </div>
      ) : pageError ? (
        <div
          role="alert"
          className="bg-white rounded-2xl border border-red-200 p-10 text-center space-y-4"
        >
          <div className="w-12 h-12 rounded-2xl bg-red-50 border border-red-200 flex items-center justify-center text-[#c81414] mx-auto">
            <AlertCircle className="w-6 h-6" />
          </div>
          <div className="space-y-1 max-w-md mx-auto">
            <h2 className="text-base font-semibold text-slate-900">
              No se pudo cargar la vista semanal
            </h2>
            <p className="text-sm text-slate-600">{pageError}</p>
          </div>
          <Button
            type="button"
            variant="primary"
            size="sm"
            icon={<RefreshCw className="w-4 h-4" />}
            onClick={() => {
              if (!selectedProfileId) {
                void bootstrap();
              } else {
                void loadCourseWorkspace();
              }
            }}
          >
            Reintentar
          </Button>
        </div>
      ) : !profileTree || profileTree.units.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="Sin contenidos curriculares disponibles"
          description="Todavía no hay unidades curriculares cargadas para este nivel. Ejecuta el seed curricular para poblar el catálogo."
          actionLabel="Recargar catálogo"
          onAction={() => {
            void bootstrap();
          }}
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Left column: Search, Tabs & Collapsible Curriculum Tree */}
          <div className="xl:col-span-8 space-y-4">
            {/* Filter & instant search bar */}
            <div className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-2xs space-y-3">
              <div className="flex flex-col sm:flex-row gap-3">
                {/* Instant search */}
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Buscar por tema, código o vocabulario (ej. mustn't, BM1, shopping)..."
                    aria-label="Buscar contenidos curriculares"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-9 pr-9 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  />
                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => setSearchQuery('')}
                      aria-label="Limpiar búsqueda"
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-slate-400 hover:text-slate-700 cursor-pointer"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                </div>

                {/* Term selector */}
                <div className="inline-flex items-center rounded-xl bg-slate-100 p-1 gap-1 self-start">
                  {(['all', 1, 2, 3] as const).map((term) => (
                    <button
                      key={String(term)}
                      type="button"
                      onClick={() => setTermFilter(term)}
                      className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                        termFilter === term
                          ? 'bg-white text-[#0d3471] shadow-2xs'
                          : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {term === 'all' ? 'Todos' : `T${term}`}
                    </button>
                  ))}
                </div>
              </div>

              {/* Category tabs (Booklet / Bridging / Phonics) + Expand/Collapse */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-100">
                <div
                  role="tablist"
                  aria-label="Filtrar por tipo de unidad"
                  className="flex flex-wrap items-center gap-1.5"
                >
                  {(
                    [
                      { key: 'all', label: 'Todos', count: unitTypeCounts.all },
                      {
                        key: 'book',
                        label: 'Libro / Booklet',
                        count: unitTypeCounts.book,
                      },
                      {
                        key: 'bridging',
                        label: 'Bridging',
                        count: unitTypeCounts.bridging,
                      },
                      {
                        key: 'phonics',
                        label: 'Phonics',
                        count: unitTypeCounts.phonics,
                      },
                    ] as const
                  ).map((tab) => {
                    const isActive = unitTypeFilter === tab.key;
                    return (
                      <button
                        key={tab.key}
                        type="button"
                        role="tab"
                        aria-selected={isActive}
                        onClick={() => setUnitTypeFilter(tab.key)}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold transition-all cursor-pointer ${
                          isActive
                            ? 'bg-[#0d3471] text-white shadow-2xs'
                            : 'bg-slate-100/80 text-slate-600 hover:bg-slate-200/80 hover:text-slate-900'
                        }`}
                      >
                        <span>{tab.label}</span>
                        <span
                          className={`px-1.5 py-0.2 rounded-full text-[11px] ${
                            isActive
                              ? 'bg-white/20 text-white'
                              : 'bg-white text-slate-600'
                          }`}
                        >
                          {tab.count}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div className="flex items-center gap-2 text-xs">
                  <button
                    type="button"
                    onClick={() =>
                      setExpandedUnitIds(
                        new Set(filteredUnits.map((u) => u.id)),
                      )
                    }
                    className="text-slate-500 hover:text-[#0d3471] font-medium cursor-pointer"
                  >
                    Expandir todo
                  </button>
                  <span className="text-slate-300">·</span>
                  <button
                    type="button"
                    onClick={() => setExpandedUnitIds(new Set())}
                    className="text-slate-500 hover:text-[#0d3471] font-medium cursor-pointer"
                  >
                    Colapsar
                  </button>
                </div>
              </div>
            </div>

            {/* Filtered units list or empty search state */}
            {filteredUnits.length === 0 ? (
              <EmptyState
                icon={Search}
                title="Sin coincidencias en el currículo"
                description="No hay ítems que coincidan con el filtro o búsqueda actual."
                actionLabel="Limpiar filtros"
                onAction={() => {
                  setUnitTypeFilter('all');
                  setTermFilter('all');
                  setSearchQuery('');
                }}
              />
            ) : (
              <div className="space-y-3">
                {filteredUnits.map((unit) => (
                  <CurriculumUnitAccordion
                    key={unit.id}
                    unit={unit}
                    isExpanded={
                      searchQuery.trim().length > 0 ||
                      expandedUnitIds.has(unit.id)
                    }
                    onToggleExpand={handleToggleExpand}
                    selectedItemIds={selectedItemSet}
                    onToggleItem={handleToggleItem}
                    onToggleUnitItems={handleToggleUnitItems}
                    activeWeekStartDate={weekStartDate}
                    disabled={isSavingDraft || isPublishing}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Right column: Sticky Weekly Summary, Notes & Actions */}
          <aside className="xl:col-span-4 xl:sticky xl:top-20 space-y-4">
            <div className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-2xs space-y-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#0d3471]" />
                  <h2 className="text-sm font-bold text-slate-900">
                    Resumen de la semana
                  </h2>
                </div>
                <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#0d3471]/10 text-[#0d3471]">
                  {selectedItemIds.length}{' '}
                  {selectedItemIds.length === 1 ? 'ítem' : 'ítems'}
                </span>
              </div>

              {/* Selected chips */}
              {selectedItemsDetailed.length === 0 ? (
                <p className="text-xs text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-3">
                  Marca al menos un ítem del árbol curricular para preparar los deberes de esta semana.
                </p>
              ) : (
                <div className="space-y-2">
                  <div className="flex flex-wrap gap-1.5 max-h-40 overflow-y-auto pr-1">
                    {selectedItemsDetailed.map((item) => (
                      <span
                        key={item.id}
                        className="inline-flex items-center gap-1 text-[11px] font-medium bg-blue-50 text-[#0d3471] border border-blue-200/80 px-2 py-1 rounded-lg"
                      >
                        <span className="font-mono font-semibold">
                          {item.code}
                        </span>
                        <button
                          type="button"
                          onClick={() => handleToggleItem(item.id)}
                          aria-label={`Quitar ${item.code}`}
                          className="text-[#0d3471]/60 hover:text-[#c81414] cursor-pointer"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  {!isPublishedWeek && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedItemIds([]);
                        setIsDirty(true);
                      }}
                      className="text-[11px] font-medium text-slate-500 hover:text-[#c81414] cursor-pointer"
                    >
                      Limpiar selección
                    </button>
                  )}
                </div>
              )}

              {/* Teacher notes */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label
                    htmlFor="homework-teacher-notes"
                    className="text-xs font-semibold text-slate-700"
                  >
                    Foco o error frecuente de esta semana
                  </label>
                  <span className="text-[11px] text-slate-400">
                    {teacherNotes.length}/{MAX_TEACHER_NOTES_LENGTH}
                  </span>
                </div>
                <textarea
                  id="homework-teacher-notes"
                  rows={4}
                  maxLength={MAX_TEACHER_NOTES_LENGTH}
                  value={teacherNotes}
                  onChange={(e) => {
                    setTeacherNotes(e.target.value);
                    setIsDirty(true);
                    setSuccessNotice(null);
                  }}
                  placeholder="Opcional: ej. Insistir en la diferencia entre mustn't y don't have to..."
                  className="w-full rounded-xl border border-slate-200 bg-slate-50/50 px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471] resize-y"
                />
              </div>

              {/* Action buttons */}
              <div className="space-y-2.5 pt-2 border-t border-slate-100">
                <Button
                  type="button"
                  variant="outline"
                  size="md"
                  className="w-full"
                  icon={<Save className="w-4 h-4" />}
                  isLoading={isSavingDraft}
                  disabled={!selectedCourseId || isPublishing}
                  onClick={() => {
                    void handleSaveDraft();
                  }}
                >
                  {isPublishedWeek ? 'Guardar cambios' : 'Guardar borrador'}
                </Button>

                {isPublishedWeek ? (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-3.5 py-2.5 text-xs text-emerald-800 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                    <span>
                      Semana publicada el{' '}
                      <strong>
                        {activeWeekLog?.published_at
                          ? new Date(activeWeekLog.published_at).toLocaleString(
                              'es-ES',
                              {
                                dateStyle: 'short',
                                timeStyle: 'short',
                              },
                            )
                          : 'hoy'}
                      </strong>
                      .
                    </span>
                  </div>
                ) : (
                  <Button
                    type="button"
                    variant="primary"
                    size="md"
                    className="w-full"
                    icon={<Send className="w-4 h-4" />}
                    disabled={
                      !selectedCourseId ||
                      selectedItemIds.length === 0 ||
                      isSavingDraft ||
                      isPublishing
                    }
                    onClick={() => {
                      setPublishError(null);
                      setIsPublishModalOpen(true);
                    }}
                  >
                    Publicar deberes de la semana
                  </Button>
                )}
              </div>
            </div>
          </aside>
        </div>
      )}

      {/* Confirmation modal for publishing */}
      <PublishWeeklyLogModal
        isOpen={isPublishModalOpen}
        onClose={() => setIsPublishModalOpen(false)}
        onConfirm={handleConfirmPublish}
        courseName={
          selectedCourse
            ? `${selectedCourse.code} — ${selectedCourse.name}`
            : 'Curso seleccionado'
        }
        weekStartDate={weekStartDate}
        selectedItems={selectedItemsDetailed}
        teacherNotes={teacherNotes}
        isSubmitting={isPublishing}
        errorMessage={publishError}
      />

      {/* Private learning bands slide-over drawer */}
      <CourseBandsDrawer
        isOpen={isBandsDrawerOpen}
        onClose={() => setIsBandsDrawerOpen(false)}
        courseId={selectedCourseId || null}
        courseName={
          selectedCourse
            ? `${selectedCourse.code} — ${selectedCourse.name}`
            : ''
        }
        apiClient={apiClient}
        onRosterLoaded={setRosterStudentCount}
      />
    </div>
  );
};
