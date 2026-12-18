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
  Lock,
  RefreshCw,
  Save,
  Search,
  Send,
  Sparkles,
  Sun,
  X,
} from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { EmptyState } from '../../../components/ui/EmptyState';
import { LoadingSpinner } from '../../../components/ui/LoadingSpinner';
import { useToast } from '../../../contexts/ToastContext';
import type { HomeworkApiClient } from '../api/homeworkApi';
import {
  getStoredAccessToken,
  HomeworkApiError,
  HttpHomeworkApiClient,
  resolveApiBaseUrl,
} from '../api/homeworkApi';
import { CourseBandsDrawer } from '../components/CourseBandsDrawer';
import { CurriculumUnitAccordion } from '../components/CurriculumUnitAccordion';
import { PublishWeeklyLogModal } from '../components/PublishWeeklyLogModal';
import type {
  CurriculumItemTree,
  CurriculumProfileSummary,
  CurriculumProfileTree,
  CurriculumUnitTree,
  HomeworkCourseOption,
  SeasonalPeriodType,
  SeasonSubFilter,
  TermFilter,
  UnitTypeFilter,
  WeekdayIndex,
  WeeklyClassLog,
} from '../types/homework';
import {
  getSeasonMeta,
  getTermNestedFestivities,
} from '../utils/seasonalUtils';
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

type PlanningScope = 'week' | WeekdayIndex;

const WEEKDAYS_META: ReadonlyArray<{
  index: WeekdayIndex;
  short: string;
  label: string;
  fullLabel: string;
}> = [
  { index: 1, short: 'Mon', label: 'Monday', fullLabel: 'Monday (Day 1)' },
  { index: 2, short: 'Tue', label: 'Tuesday', fullLabel: 'Tuesday (Day 2)' },
  { index: 3, short: 'Wed', label: 'Wednesday', fullLabel: 'Wednesday (Day 3)' },
  { index: 4, short: 'Thu', label: 'Thursday', fullLabel: 'Thursday (Day 4)' },
  { index: 5, short: 'Fri', label: 'Friday ★', fullLabel: 'Friday (Mini-Quiz)' },
];

function emptyDayItemsMap(): Record<WeekdayIndex, string[]> {
  return { 1: [], 2: [], 3: [], 4: [], 5: [] };
}

function emptyDayNotesMap(): Record<WeekdayIndex, string> {
  return { 1: '', 2: '', 3: '', 4: '', 5: '' };
}

function hydrateDayItems(
  raw?: Record<string, string[]>,
): Record<WeekdayIndex, string[]> {
  const base = emptyDayItemsMap();
  if (!raw) return base;
  for (const day of [1, 2, 3, 4, 5] as const) {
    const entries = raw[String(day)];
    if (Array.isArray(entries)) {
      base[day] = Array.from(new Set(entries));
    }
  }
  return base;
}

function hydrateDayNotes(
  raw?: Record<string, string>,
): Record<WeekdayIndex, string> {
  const base = emptyDayNotesMap();
  if (!raw) return base;
  for (const day of [1, 2, 3, 4, 5] as const) {
    const value = raw[String(day)];
    if (typeof value === 'string') {
      base[day] = value;
    }
  }
  return base;
}

function getEffectivePublishedDays(log: WeeklyClassLog | null): number[] {
  if (!log || log.status !== 'published') return [];
  if (Array.isArray(log.published_days) && log.published_days.length > 0) {
    return Array.from(new Set(log.published_days)).sort((a, b) => a - b);
  }
  return [1, 2, 3, 4, 5];
}

export const WeeklyLogChecklistPage: React.FC<WeeklyLogChecklistPageProps> = ({
  apiClient: injectedClient,
}) => {
  const apiClient = useMemo(
    () =>
      injectedClient ??
      new HttpHomeworkApiClient({
        baseUrl: resolveApiBaseUrl(),
        getToken: getStoredAccessToken,
      }),
    [injectedClient],
  );
  const { showToast } = useToast();

  // Courses & profiles state
  const [courseOptions, setCourseOptions] = useState<HomeworkCourseOption[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState<string>('');
  const [profiles, setProfiles] = useState<CurriculumProfileSummary[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>('');
  const [weekStartDate, setWeekStartDate] = useState<string>(() =>
    getCurrentMondayIsoDate(),
  );

  // Tree & weekly log state (supports full-week AND per-day marking/publishing)
  const [profileTree, setProfileTree] = useState<CurriculumProfileTree | null>(
    null,
  );
  const [weeklyLogs, setWeeklyLogs] = useState<WeeklyClassLog[]>([]);
  const [activeScope, setActiveScope] = useState<PlanningScope>('week');
  const [weekItemIds, setWeekItemIds] = useState<string[]>([]);
  const [dayItemsByDay, setDayItemsByDay] =
    useState<Record<WeekdayIndex, string[]>>(emptyDayItemsMap);
  const [teacherNotes, setTeacherNotes] = useState<string>('');
  const [dayNotesByDay, setDayNotesByDay] =
    useState<Record<WeekdayIndex, string>>(emptyDayNotesMap);
  const [isDirty, setIsDirty] = useState<boolean>(false);

  // Filters & accordion state
  const [unitTypeFilter, setUnitTypeFilter] = useState<UnitTypeFilter>('all');
  const [termFilter, setTermFilter] = useState<TermFilter>('all');
  const [seasonSubFilter, setSeasonSubFilter] =
    useState<SeasonSubFilter>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [expandedUnitIds, setExpandedUnitIds] = useState<ReadonlySet<string>>(
    () => new Set(),
  );

  // Seasonal (Christmas / Easter / Summer) plan publisher state
  const [summerSessions, setSummerSessions] = useState<number>(10);
  const [summerOpenPreEnrolled, setSummerOpenPreEnrolled] =
    useState<boolean>(true);
  const [isPublishingSeasonal, setIsPublishingSeasonal] =
    useState<boolean>(false);

  // UI states (Loading / Error / Success / Modals)
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(true);
  const [isLoadingWorkspace, setIsLoadingWorkspace] = useState<boolean>(false);
  const [pageError, setPageError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [successNotice, setSuccessNotice] = useState<string | null>(null);
  const [isSavingDraft, setIsSavingDraft] = useState<boolean>(false);
  const [isPublishModalOpen, setIsPublishModalOpen] = useState<boolean>(false);
  const [publishTargetScope, setPublishTargetScope] =
    useState<PlanningScope>('week');
  const [isPublishing, setIsPublishing] = useState<boolean>(false);
  const [publishError, setPublishError] = useState<string | null>(null);
  const [isBandsDrawerOpen, setIsBandsDrawerOpen] = useState<boolean>(false);
  const [rosterStudentCount, setRosterStudentCount] = useState<number | null>(
    null,
  );

  // 1. Bootstrap available profiles & courses from real API
  const bootstrap = useCallback(async () => {
    setIsBootstrapping(true);
    setPageError(null);
    try {
      const [loadedProfiles, loadedCourses] = await Promise.all([
        apiClient.listProfiles(),
        apiClient.listTeacherCourses
          ? apiClient.listTeacherCourses()
          : Promise.resolve<HomeworkCourseOption[]>([]),
      ]);
      setProfiles(loadedProfiles);

      const defaultProfileId = loadedProfiles[0]?.id ?? '';
      setCourseOptions(loadedCourses);
      const firstCourse = loadedCourses[0];
      setSelectedCourseId((prev) =>
        prev && loadedCourses.some((c) => c.id === prev)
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
          : 'Could not load the AI Homework curriculum catalogue.';
      setPageError(message);
    } finally {
      setIsBootstrapping(false);
    }
  }, [apiClient]);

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
          : 'Could not load the course curriculum tree.';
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
      const nextDayItems = hydrateDayItems(activeWeekLog.day_items);
      const hasAnyDayItems = Object.values(nextDayItems).some(
        (ids) => ids.length > 0,
      );
      const nextWeekIds =
        activeWeekLog.week_item_ids !== undefined
          ? [...activeWeekLog.week_item_ids]
          : hasAnyDayItems
            ? []
            : [...activeWeekLog.curriculum_item_ids];
      setWeekItemIds(nextWeekIds);
      setDayItemsByDay(nextDayItems);
      setTeacherNotes(activeWeekLog.teacher_notes ?? '');
      setDayNotesByDay(hydrateDayNotes(activeWeekLog.day_notes));
    } else {
      setWeekItemIds([]);
      setDayItemsByDay(emptyDayItemsMap());
      setTeacherNotes('');
      setDayNotesByDay(emptyDayNotesMap());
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

  const publishedDays = useMemo(
    () => getEffectivePublishedDays(activeWeekLog),
    [activeWeekLog],
  );
  const publishedDaysSet = useMemo(
    () => new Set(publishedDays),
    [publishedDays],
  );
  const isFullWeekPublished = publishedDays.length === 5;
  const hasPartialPublish =
    publishedDays.length > 0 && publishedDays.length < 5;

  // All unique items across full-week + all specific weekdays
  const allUniqueItemIds = useMemo(() => {
    const ordered: string[] = [...weekItemIds];
    for (const day of [1, 2, 3, 4, 5] as const) {
      ordered.push(...dayItemsByDay[day]);
    }
    return Array.from(new Set(ordered));
  }, [weekItemIds, dayItemsByDay]);

  // Items currently editable by the checkboxes in the active scope
  const activeScopeItemIds = useMemo(
    () =>
      activeScope === 'week' ? weekItemIds : dayItemsByDay[activeScope],
    [activeScope, weekItemIds, dayItemsByDay],
  );

  const selectedItemSet = useMemo(
    () => new Set(activeScopeItemIds),
    [activeScopeItemIds],
  );

  const weekItemIdSet = useMemo(() => new Set(weekItemIds), [weekItemIds]);

  // Map of itemId -> weekday short chips ("L", "M", "X", "J", "V") shown in tree
  const itemDayTags = useMemo(() => {
    const map = new Map<string, string[]>();
    for (const meta of WEEKDAYS_META) {
      for (const id of dayItemsByDay[meta.index]) {
        const list = map.get(id) ?? [];
        list.push(meta.short);
        map.set(id, list);
      }
    }
    return map;
  }, [dayItemsByDay]);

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

  const resolveEffectiveItemIdsForScope = useCallback(
    (scope: PlanningScope): string[] => {
      if (scope === 'week') {
        return allUniqueItemIds;
      }
      if (scope === 5) {
        return Array.from(
          new Set([
            ...dayItemsByDay[5],
            ...weekItemIds,
            ...dayItemsByDay[1],
            ...dayItemsByDay[2],
            ...dayItemsByDay[3],
            ...dayItemsByDay[4],
          ]),
        );
      }
      return Array.from(new Set([...dayItemsByDay[scope], ...weekItemIds]));
    },
    [allUniqueItemIds, dayItemsByDay, weekItemIds],
  );

  const selectedItemsDetailed = useMemo(
    () =>
      activeScopeItemIds
        .map((id) => allItemsById.get(id))
        .filter((item): item is CurriculumItemTree => item !== undefined),
    [allItemsById, activeScopeItemIds],
  );

  const activeScopeEffectiveIds = useMemo(
    () => resolveEffectiveItemIdsForScope(activeScope),
    [activeScope, resolveEffectiveItemIdsForScope],
  );

  const publishModalItemsDetailed = useMemo(
    () =>
      resolveEffectiveItemIdsForScope(publishTargetScope)
        .map((id) => allItemsById.get(id))
        .filter((item): item is CurriculumItemTree => item !== undefined),
    [allItemsById, publishTargetScope, resolveEffectiveItemIdsForScope],
  );

  const publishModalNotes = useMemo(() => {
    if (publishTargetScope === 'week') return teacherNotes;
    const daily = dayNotesByDay[publishTargetScope].trim();
    const weekly = teacherNotes.trim();
    if (weekly && daily) return `${weekly}\n\nDaily focus: ${daily}`;
    return daily || weekly;
  }, [dayNotesByDay, publishTargetScope, teacherNotes]);

  const termNestedFestivities = useMemo(
    () =>
      termFilter === 'all'
        ? []
        : getTermNestedFestivities(profileTree?.units ?? [], termFilter),
    [profileTree, termFilter],
  );

  const isSpecificFestivityTab =
    seasonSubFilter !== 'all' && seasonSubFilter !== 'regular';

  const unitTypeCounts = useMemo(
    () =>
      countItemsByUnitType(
        profileTree?.units ?? [],
        termFilter,
        seasonSubFilter,
      ),
    [profileTree, termFilter, seasonSubFilter],
  );

  const filteredUnits = useMemo(
    () =>
      filterCurriculumTree(profileTree?.units ?? [], {
        unitType: isSpecificFestivityTab || termFilter === 4 ? 'all' : unitTypeFilter,
        term: termFilter,
        seasonSubFilter,
        searchQuery,
      }),
    [
      profileTree,
      unitTypeFilter,
      termFilter,
      seasonSubFilter,
      searchQuery,
      isSpecificFestivityTab,
    ],
  );

  const activeSeasonalPeriod: SeasonalPeriodType | null = useMemo(() => {
    if (termFilter === 4) {
      return isSpecificFestivityTab ? seasonSubFilter : 'summer';
    }
    if (isSpecificFestivityTab) {
      return seasonSubFilter;
    }
    return null;
  }, [termFilter, seasonSubFilter, isSpecificFestivityTab]);

  const activeSeasonMeta = useMemo(
    () => (activeSeasonalPeriod ? getSeasonMeta(activeSeasonalPeriod) : null),
    [activeSeasonalPeriod],
  );

  // Reset nested festivity filter if profile changes and current tag is no longer present
  useEffect(() => {
    if (
      termFilter !== 'all' &&
      seasonSubFilter !== 'all' &&
      seasonSubFilter !== 'regular' &&
      !termNestedFestivities.some((f) => f.tag === seasonSubFilter)
    ) {
      setSeasonSubFilter(termFilter === 4 ? 'summer' : 'all');
    }
  }, [termFilter, seasonSubFilter, termNestedFestivities]);

  const handleSelectAnnualSummaryItems = () => {
    if (!profileTree) return;
    const summaryIds = profileTree.units.flatMap((u) =>
      u.items.slice(0, u.unit_type === 'summer_review' ? u.items.length : 1).map((i) => i.id),
    );
    const unique = Array.from(new Set(summaryIds));
    if (activeScope === 'week') {
      setWeekItemIds(unique);
    } else {
      setDayItemsByDay((prev) => ({ ...prev, [activeScope]: unique }));
    }
    setIsDirty(true);
    setSuccessNotice(
      `Selected ${unique.length} key items from the entire year (T1+T2+T3+Summer).`,
    );
  };

  const handlePublishSeasonalPlan = async () => {
    if (!activeSeasonalPeriod || !selectedProfileId || !apiClient.upsertSeasonalPlan) {
      return;
    }
    const itemsToUse =
      allUniqueItemIds.length > 0
        ? allUniqueItemIds
        : filteredUnits.flatMap((u) => u.items.map((i) => i.id));
    if (itemsToUse.length === 0) {
      setActionError('Select at least one curriculum item to publish this special activity.');
      return;
    }
    setIsPublishingSeasonal(true);
    setActionError(null);
    setSuccessNotice(null);
    try {
      const meta = activeSeasonMeta ?? getSeasonMeta(activeSeasonalPeriod);
      const isSummerPlan = activeSeasonalPeriod === 'summer';
      const termSuffix =
        termFilter === 1 || termFilter === 2 || termFilter === 3
          ? ` (T${termFilter})`
          : '';
      const planTitle = isSummerPlan
        ? `Summer · Annual Review (${profileTree?.code ?? 'Level'})`
        : `${meta.label} Special${termSuffix}`;
      const published = await apiClient.upsertSeasonalPlan({
        course_id: isSummerPlan ? null : (selectedCourseId || null),
        curriculum_profile_id: selectedProfileId,
        period_type: activeSeasonalPeriod,
        title: planTitle,
        description: isSummerPlan
          ? 'Comprehensive review activities covering everything learnt during the year (also available for pre-enrolled new students).'
          : `Themed ${meta.label} activities.`,
        curriculum_item_ids: itemsToUse,
        total_sessions: isSummerPlan ? summerSessions : 2,
        is_published: true,
        open_for_pre_enrolled: isSummerPlan ? summerOpenPreEnrolled : false,
      });
      const msg = `Plan "${published.title}" published successfully (${published.curriculum_item_ids.length} items).`;
      setSuccessNotice(msg);
      showToast('success', 'Special activity published', msg);
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'Could not publish the special activity.';
      setActionError(message);
      showToast('error', 'Error publishing', message);
    } finally {
      setIsPublishingSeasonal(false);
    }
  };

  // Selection handlers (scoped to full week or active weekday)
  const handleToggleItem = useCallback(
    (itemId: string) => {
      if (activeScope === 'week') {
        setWeekItemIds((prev) =>
          prev.includes(itemId)
            ? prev.filter((id) => id !== itemId)
            : [...prev, itemId],
        );
      } else {
        setDayItemsByDay((prev) => {
          const current = prev[activeScope];
          const next = current.includes(itemId)
            ? current.filter((id) => id !== itemId)
            : [...current, itemId];
          return { ...prev, [activeScope]: next };
        });
      }
      setIsDirty(true);
      setActionError(null);
      setSuccessNotice(null);
    },
    [activeScope],
  );

  const handleToggleUnitItems = useCallback(
    (unit: CurriculumUnitTree, selectAll: boolean) => {
      const unitIds = unit.items.map((item) => item.id);
      const applyToggle = (prev: string[]) => {
        if (selectAll) {
          const set = new Set(prev);
          for (const id of unitIds) {
            set.add(id);
          }
          return Array.from(set);
        }
        const removeSet = new Set(unitIds);
        return prev.filter((id) => !removeSet.has(id));
      };

      if (activeScope === 'week') {
        setWeekItemIds(applyToggle);
      } else {
        setDayItemsByDay((prev) => ({
          ...prev,
          [activeScope]: applyToggle(prev[activeScope]),
        }));
      }
      setIsDirty(true);
      setActionError(null);
      setSuccessNotice(null);
    },
    [activeScope],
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
        'Select a course before saving the weekly log.',
      );
    }

    const normalizedNotes =
      teacherNotes.trim().length > 0 ? teacherNotes.trim() : null;

    const serializedDayItems: Record<string, string[]> = {};
    for (const day of [1, 2, 3, 4, 5] as const) {
      if (dayItemsByDay[day].length > 0) {
        serializedDayItems[String(day)] = dayItemsByDay[day];
      }
    }
    const serializedDayNotes: Record<string, string> = {};
    for (const day of [1, 2, 3, 4, 5] as const) {
      const trimmed = dayNotesByDay[day].trim();
      if (trimmed.length > 0) {
        serializedDayNotes[String(day)] = trimmed;
      }
    }

    let saved: WeeklyClassLog;
    if (activeWeekLog) {
      saved = await apiClient.updateWeeklyLog(activeWeekLog.id, {
        curriculum_item_ids: weekItemIds,
        week_item_ids: weekItemIds,
        day_items: serializedDayItems,
        day_notes: serializedDayNotes,
        teacher_notes: normalizedNotes,
      });
    } else {
      saved = await apiClient.createWeeklyLog({
        course_id: selectedCourseId,
        week_start_date: weekStartDate,
        curriculum_item_ids: weekItemIds,
        week_item_ids: weekItemIds,
        day_items: serializedDayItems,
        day_notes: serializedDayNotes,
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
    dayItemsByDay,
    dayNotesByDay,
    selectedCourseId,
    teacherNotes,
    weekItemIds,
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
          ? 'Changes to the published weekly log saved successfully.'
          : 'Weekly draft saved successfully.';
      setSuccessNotice(notice);
      showToast('success', 'Log saved', notice);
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
          : 'Could not save the weekly draft.';
      setActionError(message);
      showToast('error', 'Error saving', message);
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
      const published =
        publishTargetScope === 'week'
          ? await apiClient.publishWeeklyLog(currentLog.id)
          : await apiClient.publishWeeklyLog(currentLog.id, {
              day_indices: [publishTargetScope],
            });

      setWeeklyLogs((prev) =>
        prev.map((l) => (l.id === published.id ? published : l)),
      );
      setIsDirty(false);
      setIsPublishModalOpen(false);

      const targetDayMeta =
        publishTargetScope === 'week'
          ? null
          : WEEKDAYS_META.find((d) => d.index === publishTargetScope);
      const message = targetDayMeta
        ? `${targetDayMeta.fullLabel} of week ${formatWeekRangeLabel(weekStartDate)} published successfully.`
        : `Weekly log for ${formatWeekRangeLabel(weekStartDate)} published (${published.curriculum_item_ids.length} items).`;
      setSuccessNotice(message);
      showToast('success', 'Homework published', message);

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
          : 'Could not publish the weekly log.';
      setPublishError(message);
      showToast('error', 'Error publishing', message);
    } finally {
      setIsPublishing(false);
    }
  };

  const isPublishedWeek = activeWeekLog?.status === 'published';
  const activeDayMeta =
    activeScope === 'week'
      ? null
      : (WEEKDAYS_META.find((d) => d.index === activeScope) ?? null);
  const publishTargetDayMeta =
    publishTargetScope === 'week'
      ? null
      : (WEEKDAYS_META.find((d) => d.index === publishTargetScope) ?? null);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-white rounded-2xl border border-slate-200/90 border-l-4 border-l-[#0d3471] p-5 shadow-card flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-3">
            <span className="w-10 h-10 rounded-xl bg-[#0d3471] text-white flex items-center justify-center shadow-xs flex-shrink-0">
              <ClipboardCheck className="w-5 h-5" />
            </span>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
                  AI Homework — Covered This Week
                </h1>
                {activeWeekLog ? (
                  <span
                    className={`text-[11px] font-bold uppercase tracking-wider px-2.5 py-0.5 rounded-full border ${
                      isFullWeekPublished
                        ? 'bg-emerald-50 text-emerald-800 border-emerald-200'
                        : hasPartialPublish
                          ? 'bg-sky-50 text-sky-800 border-sky-200'
                          : 'bg-amber-50 text-amber-800 border-amber-200'
                    }`}
                  >
                    {isFullWeekPublished
                      ? 'Week published'
                      : hasPartialPublish
                        ? `Published (${publishedDays.length}/5 days)`
                        : 'Draft'}
                  </span>
                ) : (
                  <span className="text-[11px] font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full border bg-slate-100 text-slate-600 border-slate-200">
                    Not started
                  </span>
                )}
              </div>
              <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
                Tick the topics covered per day or for the full week and publish flexibly.
              </p>
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/homework/dashboard"
            data-tour="hw-dashboard-link"
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-white hover:border-[#0d3471]/40 transition-colors shadow-2xs"
          >
            <BarChart3 className="w-4 h-4 text-[#0d3471]" />
            Tracking & Families
          </Link>
          <span data-tour="hw-bands-btn" className="inline-flex">
            <Button
              type="button"
              variant="outline"
              size="md"
              icon={<Lock className="w-4 h-4 text-[#0d3471]" />}
              disabled={!selectedCourseId}
              onClick={() => setIsBandsDrawerOpen(true)}
            >
              Course Bands
              {rosterStudentCount !== null && (
                <span className="ml-1 px-1.5 py-0.5 text-[11px] rounded-full bg-slate-100 text-slate-700 font-semibold">
                  {rosterStudentCount}
                </span>
              )}
            </Button>
          </span>
        </div>
      </div>

      {/* Course & Week selectors */}
      <div
        data-tour="hw-selectors"
        className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-card grid grid-cols-1 lg:grid-cols-12 gap-4 items-end"
      >
        {/* Course selector */}
        <div className="lg:col-span-5">
          <label
            htmlFor="homework-course-select"
            className="block text-xs font-semibold text-slate-700 mb-1.5"
          >
            Course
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
              <option value="">No courses available</option>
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
              Curriculum level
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
            Active week (Monday)
          </label>
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center rounded-xl border border-slate-200 bg-slate-50/70 p-0.5">
              <button
                type="button"
                aria-label="Previous week"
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
                This week
              </button>
              <button
                type="button"
                aria-label="Next week"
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
            aria-label="Dismiss error alert"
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
            aria-label="Dismiss success notice"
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
            Loading curriculum catalogue and weekly log...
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
              Could not load the weekly view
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
            Retry
          </Button>
        </div>
      ) : !profileTree || profileTree.units.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="No curriculum items available"
          description="There are no curriculum units loaded for this level yet. Upload or import a curriculum to populate the catalogue."
          actionLabel="Reload catalogue"
          onAction={() => {
            void bootstrap();
          }}
        />
      ) : (
        <div className="space-y-4">
          {/* Flexible Week / Day-by-Day Scope Bar */}
          <div
            data-tour="hw-scope-bar"
            className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-card space-y-2.5"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs font-bold text-slate-800">
                What would you like to mark and publish?
              </div>
              <span className="text-[11px] text-slate-500">
                You can work day by day or mark the entire week at once.
              </span>
            </div>
            <div
              role="tablist"
              aria-label="Weekly or daily scope"
              className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2"
            >
              {/* Full week tab */}
              <button
                type="button"
                role="tab"
                aria-selected={activeScope === 'week'}
                onClick={() => setActiveScope('week')}
                className={`flex flex-col items-start gap-1 rounded-xl border px-3 py-2 text-left transition-all cursor-pointer ${
                  activeScope === 'week'
                    ? 'bg-[#0d3471] text-white border-[#0d3471] shadow-xs'
                    : 'bg-slate-50/80 text-slate-700 border-slate-200 hover:bg-white hover:border-[#0d3471]/40'
                }`}
              >
                <div className="w-full flex items-center justify-between gap-1">
                  <span className="text-xs font-extrabold">Full week</span>
                  {isFullWeekPublished && (
                    <CheckCircle2
                      className={`w-3.5 h-3.5 flex-shrink-0 ${
                        activeScope === 'week'
                          ? 'text-emerald-300'
                          : 'text-emerald-600'
                      }`}
                    />
                  )}
                </div>
                <span
                  className={`text-[10px] font-semibold ${
                    activeScope === 'week' ? 'text-sky-100' : 'text-slate-500'
                  }`}
                >
                  {allUniqueItemIds.length}{' '}
                  {allUniqueItemIds.length === 1 ? 'item' : 'items'}
                  {hasPartialPublish ? ` · ${publishedDays.length}/5 pub.` : ''}
                </span>
              </button>

              {/* Mon-Fri individual day tabs */}
              {WEEKDAYS_META.map((dayMeta) => {
                const isSelectedDay = activeScope === dayMeta.index;
                const isDayPub = publishedDaysSet.has(dayMeta.index);
                const dayCount = dayItemsByDay[dayMeta.index].length;
                return (
                  <button
                    key={dayMeta.index}
                    type="button"
                    role="tab"
                    aria-selected={isSelectedDay}
                    onClick={() => setActiveScope(dayMeta.index)}
                    className={`flex flex-col items-start gap-1 rounded-xl border px-3 py-2 text-left transition-all cursor-pointer ${
                      isSelectedDay
                        ? 'bg-[#0d3471] text-white border-[#0d3471] shadow-xs'
                        : isDayPub
                          ? 'bg-emerald-50/70 text-emerald-900 border-emerald-200 hover:bg-emerald-50'
                          : 'bg-slate-50/80 text-slate-700 border-slate-200 hover:bg-white hover:border-[#0d3471]/40'
                    }`}
                  >
                    <div className="w-full flex items-center justify-between gap-1">
                      <span className="text-xs font-extrabold">
                        {dayMeta.label}
                      </span>
                      {isDayPub ? (
                        <CheckCircle2
                          className={`w-3.5 h-3.5 flex-shrink-0 ${
                            isSelectedDay
                              ? 'text-emerald-300'
                              : 'text-emerald-600'
                          }`}
                        />
                      ) : (
                        <span
                          className={`w-2 h-2 rounded-full ${
                            dayCount > 0
                              ? isSelectedDay
                                ? 'bg-amber-300'
                                : 'bg-amber-400'
                              : 'bg-slate-300'
                          }`}
                        />
                      )}
                    </div>
                    <span
                      className={`text-[10px] font-semibold ${
                        isSelectedDay
                          ? 'text-sky-100'
                          : isDayPub
                            ? 'text-emerald-700'
                            : 'text-slate-500'
                      }`}
                    >
                      {dayCount > 0
                        ? `${dayCount} ${dayCount === 1 ? 'item' : 'items'}`
                        : dayMeta.index === 5
                          ? 'Weekly review'
                          : weekItemIds.length > 0
                            ? 'Inherits week'
                            : 'Unmarked'}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Left column: Search, Tabs & Collapsible Curriculum Tree */}
          <div className="xl:col-span-8 space-y-4">
            {/* Filter & instant search bar */}
            <div
              data-tour="hw-filters"
              className="bg-white rounded-2xl border border-slate-200/90 p-4 shadow-card space-y-3"
            >
              <div className="flex flex-col sm:flex-row gap-3">
                {/* Instant search */}
                <div className="relative flex-1">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search by topic, code, or vocabulary (e.g. mustn't, BM1, shopping)..."
                    aria-label="Search curriculum items"
                    className="w-full rounded-xl border border-slate-200 bg-slate-50/50 pl-9 pr-9 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  />
                  {searchQuery && (
                    <button
                      type="button"
                      onClick={() => setSearchQuery('')}
                      aria-label="Clear search"
                      className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 text-slate-400 hover:text-slate-700 cursor-pointer"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  )}
                </div>

                {/* Term & Summer selector */}
                <div className="inline-flex flex-wrap items-center rounded-xl bg-slate-100 p-1 gap-1 self-start">
                  {(['all', 1, 2, 3, 4] as const).map((term) => (
                    <button
                      key={String(term)}
                      type="button"
                      onClick={() => {
                        setTermFilter(term);
                        setSeasonSubFilter(term === 4 ? 'summer' : 'all');
                        if (term === 4) {
                          setUnitTypeFilter('all');
                        }
                      }}
                      className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                        termFilter === term
                          ? term === 4
                            ? 'bg-orange-500 text-white shadow-2xs'
                            : 'bg-white text-[#0d3471] shadow-2xs'
                          : 'text-slate-600 hover:text-slate-900'
                      }`}
                    >
                      {term === 'all' ? (
                        'All'
                      ) : term === 4 ? (
                        <>
                          <Sun className="w-3.5 h-3.5" />
                          Summer
                        </>
                      ) : (
                        `T${term}`
                      )}
                    </button>
                  ))}
                </div>
              </div>

              {/* Dynamic Nested Festivity & Vacation Sub-Tabs inside T1 / T2 / T3 / Summer */}
              {termFilter !== 'all' && termNestedFestivities.length > 0 && (
                <div
                  role="tablist"
                  aria-label="Nested festivity and holiday tabs"
                  className="flex flex-wrap items-center gap-1.5 pt-1 border-t border-slate-100"
                >
                  <span className="text-[11px] font-bold text-slate-400 uppercase mr-1">
                    {termFilter === 4
                      ? 'Holidays:'
                      : `Term ${termFilter}:`}
                  </span>
                  {termFilter !== 4 ? (
                    <>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={seasonSubFilter === 'all'}
                        onClick={() => setSeasonSubFilter('all')}
                        className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                          seasonSubFilter === 'all'
                            ? 'bg-[#0d3471] text-white shadow-2xs'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        All T{termFilter}
                      </button>
                      <button
                        type="button"
                        role="tab"
                        aria-selected={seasonSubFilter === 'regular'}
                        onClick={() => setSeasonSubFilter('regular')}
                        className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                          seasonSubFilter === 'regular'
                            ? 'bg-[#0d3471] text-white shadow-2xs'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        Regular content
                      </button>
                    </>
                  ) : (
                    termNestedFestivities.length > 1 && (
                      <button
                        type="button"
                        role="tab"
                        aria-selected={seasonSubFilter === 'all'}
                        onClick={() => {
                          setSeasonSubFilter('all');
                          setUnitTypeFilter('all');
                        }}
                        className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                          seasonSubFilter === 'all'
                            ? 'bg-orange-500 text-white shadow-2xs'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        All Summer
                      </button>
                    )
                  )}

                  {termNestedFestivities.map((fest) => {
                    const isSelected = seasonSubFilter === fest.tag;
                    const isSummerTag = fest.tag === 'summer';
                    return (
                      <button
                        key={fest.tag}
                        type="button"
                        role="tab"
                        aria-selected={isSelected}
                        onClick={() => {
                          setSeasonSubFilter(fest.tag);
                          setUnitTypeFilter('all');
                        }}
                        className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                          isSelected
                            ? isSummerTag
                              ? 'bg-orange-500 text-white shadow-2xs'
                              : 'bg-rose-600 text-white shadow-2xs'
                            : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                        }`}
                      >
                        <span>
                          {fest.emoji} {fest.label}
                        </span>
                        <span
                          className={`px-1.5 py-0.2 rounded-full text-[10px] font-bold ${
                            isSelected
                              ? 'bg-white/25 text-white'
                              : 'bg-white text-slate-600'
                          }`}
                        >
                          {fest.count}
                        </span>
                      </button>
                    );
                  })}
                </div>
              )}

              {/* Special Seasonal Plan Publisher Card (Any Festivity or Summer Vacation) */}
              {activeSeasonalPeriod && activeSeasonMeta && (
                <div
                  className={`rounded-2xl border p-4 space-y-3 ${
                    activeSeasonalPeriod === 'summer'
                      ? 'bg-orange-50/70 border-orange-200'
                      : 'bg-rose-50/60 border-rose-200'
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1">
                      <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-1.5">
                        {activeSeasonalPeriod === 'summer' ? (
                          <>
                            <Sun className="w-4 h-4 text-orange-600" />
                            Summer Special Plan (Annual Review)
                          </>
                        ) : (
                          `${activeSeasonMeta.emoji} ${activeSeasonMeta.label} Special Activities${
                            termFilter === 1 || termFilter === 2 || termFilter === 3
                              ? ` (T${termFilter})`
                              : ''
                          }`
                        )}
                      </h3>
                      <p className="text-xs text-slate-600">
                        {activeSeasonalPeriod === 'summer'
                          ? 'Comprehensive review of everything covered during the year. Also accessible to pre-enrolled new students before the course begins.'
                          : `Publish a themed ${activeSeasonMeta.label} activity pack for the whole group.`}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      {activeSeasonalPeriod === 'summer' && (
                        <Button
                          type="button"
                          variant="outline"
                          size="sm"
                          onClick={handleSelectAnnualSummaryItems}
                        >
                          Select annual summary (T1+T2+T3)
                        </Button>
                      )}
                      <Button
                        type="button"
                        variant="primary"
                        size="sm"
                        isLoading={isPublishingSeasonal}
                        icon={<Send className="w-3.5 h-3.5" />}
                        onClick={() => void handlePublishSeasonalPlan()}
                      >
                        {activeSeasonalPeriod === 'summer'
                          ? 'Publish Summer Plan'
                          : `Publish ${activeSeasonMeta.label}`}
                      </Button>
                    </div>
                  </div>

                  {activeSeasonalPeriod === 'summer' && (
                    <div className="flex flex-wrap items-center gap-4 pt-1 border-t border-orange-200/70 text-xs">
                      <label className="inline-flex items-center gap-2 font-semibold text-slate-700">
                        Summer missions:
                        <select
                          value={summerSessions}
                          onChange={(e) => setSummerSessions(Number(e.target.value))}
                          className="rounded-lg border border-orange-200 bg-white px-2 py-1 text-xs font-bold text-slate-800"
                        >
                          {[5, 8, 10, 12, 15].map((n) => (
                            <option key={n} value={n}>
                              {n} sessions
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="inline-flex items-center gap-2 font-semibold text-slate-800 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={summerOpenPreEnrolled}
                          onChange={(e) =>
                            setSummerOpenPreEnrolled(e.target.checked)
                          }
                          className="rounded border-orange-300 text-orange-600 focus:ring-orange-500"
                        />
                        Also enable for pre-enrolled new students
                      </label>
                    </div>
                  )}
                </div>
              )}

              {/* Category tabs (Booklet / Bridging / Phonics only; Festivities & Summer live in nested term tabs) + Expand/Collapse */}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1 border-t border-slate-100">
                {activeSeasonalPeriod && activeSeasonMeta ? (
                  <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full border ${
                        activeSeasonalPeriod === 'summer'
                          ? 'bg-orange-50 text-orange-800 border-orange-200'
                          : 'bg-rose-50 text-rose-800 border-rose-200'
                      }`}
                    >
                      <span>{activeSeasonMeta.emoji}</span>
                      <span>{activeSeasonMeta.label}</span>
                    </span>
                    <span className="text-slate-400">·</span>
                    <span>
                      {filteredUnits.reduce((acc, u) => acc + u.items.length, 0)}{' '}
                      activities
                    </span>
                  </div>
                ) : (
                  <div
                    role="tablist"
                    aria-label="Filter by unit type"
                    className="flex flex-wrap items-center gap-1.5"
                  >
                    {(
                      [
                        { key: 'all', label: 'All', count: unitTypeCounts.all },
                        {
                          key: 'book',
                          label: 'Book / Booklet',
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
                )}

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
                    Expand all
                  </button>
                  <span className="text-slate-300">·</span>
                  <button
                    type="button"
                    onClick={() => setExpandedUnitIds(new Set())}
                    className="text-slate-500 hover:text-[#0d3471] font-medium cursor-pointer"
                  >
                    Collapse
                  </button>
                </div>
              </div>
            </div>

            {/* Filtered units list or empty search state */}
            {filteredUnits.length === 0 ? (
              <EmptyState
                icon={Search}
                title="No matching curriculum items"
                description="No items match the current filter or search query."
                actionLabel="Clear filters"
                onAction={() => {
                  setUnitTypeFilter('all');
                  setTermFilter('all');
                  setSeasonSubFilter('all');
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
                    itemDayTags={
                      activeScope === 'week' ? itemDayTags : undefined
                    }
                    inheritedWeekItemIds={
                      activeScope !== 'week' ? weekItemIdSet : undefined
                    }
                  />
                ))}
              </div>
            )}
          </div>

          {/* Right column: Sticky Weekly Summary, Notes & Actions */}
          <aside
            data-tour="hw-summary-panel"
            className="xl:col-span-4 xl:sticky xl:top-20 space-y-4"
          >
            <div className="bg-white rounded-2xl border border-slate-200/90 border-t-4 border-t-[#0d3471] p-5 shadow-card space-y-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#0d3471]" />
                  <h2 className="text-sm font-bold text-slate-900">
                    {activeDayMeta
                      ? `Summary · ${activeDayMeta.label}`
                      : 'Weekly summary'}
                  </h2>
                </div>
                <span className="text-xs font-bold px-2.5 py-0.5 rounded-full bg-[#0d3471]/10 text-[#0d3471]">
                  {activeScopeEffectiveIds.length}{' '}
                  {activeScopeEffectiveIds.length === 1 ? 'item' : 'items'}
                </span>
              </div>

              {/* Context helper when editing a specific day */}
              {activeDayMeta && (
                <div className="rounded-xl bg-sky-50/70 border border-sky-200/80 px-3 py-2 text-[11px] text-sky-900 leading-relaxed">
                  {activeDayMeta.index === 5 ? (
                    <span>
                      The <strong>Friday Mini-Quiz</strong> automatically
                      combines all{' '}
                      <strong>{activeScopeEffectiveIds.length}</strong> items
                      marked during the week. You can also tick extra items
                      specifically for Friday.
                    </span>
                  ) : (
                    <span>
                      Tick the topics covered on{' '}
                      <strong>{activeDayMeta.label}</strong>
                      {weekItemIds.length > 0
                        ? ` (+ ${weekItemIds.length} inherited from "Full week")`
                        : ''}
                      .
                    </span>
                  )}
                </div>
              )}

              {/* Selected chips */}
              {selectedItemsDetailed.length === 0 ? (
                <p className="text-xs text-slate-500 bg-slate-50 border border-dashed border-slate-200 rounded-xl p-3">
                  {activeDayMeta
                    ? activeScopeEffectiveIds.length > 0
                      ? `This day already has ${activeScopeEffectiveIds.length} item(s) inherited from the week. You can add items specific to ${activeDayMeta.label} or publish directly.`
                      : `Tick at least one curriculum item for ${activeDayMeta.label}.`
                    : allUniqueItemIds.length > 0
                      ? `You have ${allUniqueItemIds.length} item(s) marked on specific days. You can add general items for the full week or publish directly.`
                      : 'Tick at least one curriculum item to prepare this week’s homework.'}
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
                          aria-label={`Remove ${item.code}`}
                          className="text-[#0d3471]/60 hover:text-[#c81414] cursor-pointer"
                        >
                          <X className="w-3 h-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                  {!isFullWeekPublished && (
                    <button
                      type="button"
                      onClick={() => {
                        if (activeScope === 'week') {
                          setWeekItemIds([]);
                        } else {
                          setDayItemsByDay((prev) => ({
                            ...prev,
                            [activeScope]: [],
                          }));
                        }
                        setIsDirty(true);
                      }}
                      className="text-[11px] font-medium text-slate-500 hover:text-[#c81414] cursor-pointer"
                    >
                      {activeDayMeta
                        ? `Clear ${activeDayMeta.label} selection`
                        : 'Clear selection'}
                    </button>
                  )}
                </div>
              )}

              {/* Compact per-day overview when viewing Full Week */}
              {activeScope === 'week' &&
                (Object.values(dayItemsByDay).some((ids) => ids.length > 0) ||
                  publishedDays.length > 0) && (
                  <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-2.5 space-y-1.5">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                      Status by day (Mon–Fri)
                    </div>
                    <div className="grid grid-cols-5 gap-1">
                      {WEEKDAYS_META.map((meta) => {
                        const isPub = publishedDaysSet.has(meta.index);
                        const cnt = dayItemsByDay[meta.index].length;
                        return (
                          <button
                            key={meta.index}
                            type="button"
                            onClick={() => setActiveScope(meta.index)}
                            className={`rounded-lg px-1.5 py-1 text-center text-[10px] font-bold border cursor-pointer transition-colors ${
                              isPub
                                ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
                                : cnt > 0
                                  ? 'bg-amber-50 text-amber-800 border-amber-200'
                                  : 'bg-white text-slate-500 border-slate-200 hover:border-slate-300'
                            }`}
                            title={`${meta.fullLabel}: ${isPub ? 'Published' : 'Pending'}${cnt > 0 ? ` (${cnt} specific items)` : ''}`}
                          >
                            <div>{meta.short}</div>
                            <div className="text-[9px] font-semibold">
                              {isPub ? '✓' : cnt > 0 ? `${cnt}` : '—'}
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

              {/* Teacher notes (weekly or per-day) */}
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label
                    htmlFor="homework-teacher-notes"
                    className="text-xs font-semibold text-slate-700"
                  >
                    {activeDayMeta
                      ? `Focus or note for ${activeDayMeta.label}`
                      : 'Weekly focus or common mistake'}
                  </label>
                  <span className="text-[11px] text-slate-400">
                    {(activeScope === 'week'
                      ? teacherNotes
                      : dayNotesByDay[activeScope]
                    ).length}
                    /{MAX_TEACHER_NOTES_LENGTH}
                  </span>
                </div>
                <textarea
                  id="homework-teacher-notes"
                  rows={4}
                  maxLength={MAX_TEACHER_NOTES_LENGTH}
                  value={
                    activeScope === 'week'
                      ? teacherNotes
                      : dayNotesByDay[activeScope]
                  }
                  onChange={(e) => {
                    const val = e.target.value;
                    if (activeScope === 'week') {
                      setTeacherNotes(val);
                    } else {
                      setDayNotesByDay((prev) => ({
                        ...prev,
                        [activeScope]: val,
                      }));
                    }
                    setIsDirty(true);
                    setSuccessNotice(null);
                  }}
                  placeholder={
                    activeDayMeta
                      ? `Optional: focus or common mistake covered on ${activeDayMeta.label}...`
                      : "Optional: e.g. Emphasise the difference between mustn't and don't have to..."
                  }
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
                  {isPublishedWeek ? 'Save changes' : 'Save draft'}
                </Button>

                {activeDayMeta ? (
                  <>
                    {publishedDaysSet.has(activeDayMeta.index) ? (
                      <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-3.5 py-2.5 text-xs text-emerald-800 flex items-center gap-2">
                        <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                        <span>
                          <strong>{activeDayMeta.label}</strong> is already
                          published for students.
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
                          activeScopeEffectiveIds.length === 0 ||
                          isSavingDraft ||
                          isPublishing
                        }
                        onClick={() => {
                          setPublishError(null);
                          setPublishTargetScope(activeDayMeta.index);
                          setIsPublishModalOpen(true);
                        }}
                      >
                        Publish {activeDayMeta.label}
                      </Button>
                    )}

                    {!isFullWeekPublished && (
                      <Button
                        type="button"
                        variant="outline"
                        size="sm"
                        className="w-full"
                        icon={<Send className="w-3.5 h-3.5" />}
                        disabled={
                          !selectedCourseId ||
                          allUniqueItemIds.length === 0 ||
                          isSavingDraft ||
                          isPublishing
                        }
                        onClick={() => {
                          setPublishError(null);
                          setPublishTargetScope('week');
                          setIsPublishModalOpen(true);
                        }}
                      >
                        {hasPartialPublish
                          ? `Publish rest of week (${5 - publishedDays.length} days)`
                          : 'Publish full week'}
                      </Button>
                    )}
                  </>
                ) : isFullWeekPublished ? (
                  <div className="rounded-xl border border-emerald-200 bg-emerald-50/80 px-3.5 py-2.5 text-xs text-emerald-800 flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                    <span>
                      Week published on{' '}
                      <strong>
                        {activeWeekLog?.published_at
                          ? new Date(activeWeekLog.published_at).toLocaleString(
                              'en-GB',
                              {
                                dateStyle: 'short',
                                timeStyle: 'short',
                              },
                            )
                          : 'today'}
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
                      allUniqueItemIds.length === 0 ||
                      isSavingDraft ||
                      isPublishing
                    }
                    onClick={() => {
                      setPublishError(null);
                      setPublishTargetScope('week');
                      setIsPublishModalOpen(true);
                    }}
                  >
                    {hasPartialPublish
                      ? `Publish rest of week (${5 - publishedDays.length} days)`
                      : 'Publish weekly homework'}
                  </Button>
                )}

                {publishedDays.length > 0 && selectedCourseId && (
                  <Link
                    to={`/homework/dashboard?tab=packs&courseId=${encodeURIComponent(selectedCourseId)}`}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-[#0d3471]/30 bg-sky-50/70 px-3.5 py-2 text-xs font-bold text-[#0d3471] hover:bg-sky-100/80 transition-colors"
                  >
                    <BookOpen className="w-3.5 h-3.5" />
                    View & edit generated exercises
                  </Link>
                )}
              </div>
            </div>
          </aside>
        </div>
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
            : 'Selected course'
        }
        weekStartDate={weekStartDate}
        selectedItems={publishModalItemsDetailed}
        teacherNotes={publishModalNotes}
        isSubmitting={isPublishing}
        errorMessage={publishError}
        targetScopeLabel={publishTargetDayMeta?.fullLabel ?? null}
        confirmLabel={
          publishTargetDayMeta
            ? `Publish ${publishTargetDayMeta.label}`
            : hasPartialPublish
              ? `Publish rest of week (${5 - publishedDays.length} days)`
              : 'Publish weekly homework'
        }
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
