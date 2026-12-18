import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  Lock,
  RefreshCw,
  ShieldAlert,
  Users,
  X,
} from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { EmptyState } from '../../../components/ui/EmptyState';
import { LoadingSpinner } from '../../../components/ui/LoadingSpinner';
import { useToast } from '../../../contexts/ToastContext';
import type { HomeworkApiClient } from '../api/homeworkApi';
import { HomeworkApiError } from '../api/homeworkApi';
import type {
  CourseRosterResponse,
  CourseRosterStudent,
  LearningBand,
} from '../types/homework';
import {
  applyOptimisticBand,
  countBandDistribution,
  revertOptimisticBand,
} from '../utils/treeUtils';

export const PRIVATE_BAND_DISCLAIMER =
  'Internal teacher use only: this band is never visible to students or families';

export interface CourseBandsDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  courseId: string | null;
  courseName: string;
  apiClient: HomeworkApiClient;
  onRosterLoaded?: (studentCount: number) => void;
}

const BAND_OPTIONS: ReadonlyArray<{
  value: LearningBand;
  label: string;
  activeClass: string;
}> = [
  {
    value: 'support',
    label: 'Support',
    activeClass: 'bg-amber-500 text-white border-amber-500 shadow-2xs',
  },
  {
    value: 'core',
    label: 'Core',
    activeClass: 'bg-[#0d3471] text-white border-[#0d3471] shadow-2xs',
  },
  {
    value: 'plus',
    label: 'Plus',
    activeClass: 'bg-emerald-600 text-white border-emerald-600 shadow-2xs',
  },
];

export const CourseBandsDrawer: React.FC<CourseBandsDrawerProps> = ({
  isOpen,
  onClose,
  courseId,
  courseName,
  apiClient,
  onRosterLoaded,
}) => {
  const { showToast } = useToast();
  const [roster, setRoster] = useState<CourseRosterResponse | null>(null);
  const [students, setStudents] = useState<CourseRosterStudent[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [mutationError, setMutationError] = useState<string | null>(null);
  const [lastSavedNotice, setLastSavedNotice] = useState<string | null>(null);
  const [savingStudentIds, setSavingStudentIds] = useState<ReadonlySet<string>>(
    () => new Set(),
  );

  const loadRoster = useCallback(async () => {
    if (!courseId) {
      setRoster(null);
      setStudents([]);
      return;
    }
    setIsLoading(true);
    setLoadError(null);
    setMutationError(null);
    try {
      const data = await apiClient.getCourseRoster(courseId);
      setRoster(data);
      setStudents(data.students);
      onRosterLoaded?.(data.students.length);
    } catch (err) {
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'Could not load the private student list.';
      setLoadError(message);
    } finally {
      setIsLoading(false);
    }
  }, [apiClient, courseId, onRosterLoaded]);

  useEffect(() => {
    if (isOpen && courseId) {
      void loadRoster();
    }
  }, [isOpen, courseId, loadRoster]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  const handleBandChange = async (
    student: CourseRosterStudent,
    nextBand: LearningBand,
  ) => {
    if (!courseId || student.learning_band === nextBand) {
      return;
    }
    setMutationError(null);
    setLastSavedNotice(null);

    const { updated, previousBand } = applyOptimisticBand(
      students,
      student.student_id,
      nextBand,
    );
    if (previousBand === null) {
      return;
    }

    // Optimistic UI update
    setStudents(updated);
    setSavingStudentIds((prev) => {
      const next = new Set(prev);
      next.add(student.student_id);
      return next;
    });

    try {
      const saved = await apiClient.updateStudentBand(
        courseId,
        student.student_id,
        { learning_band: nextBand },
      );
      setStudents((current) =>
        current.map((s) =>
          s.student_id === student.student_id
            ? {
                ...s,
                learning_band: saved.learning_band,
                updated_at: saved.updated_at,
              }
            : s,
        ),
      );
      const bandLabel =
        BAND_OPTIONS.find((opt) => opt.value === saved.learning_band)?.label ??
        saved.learning_band;
      setLastSavedNotice(
        `${student.full_name}'s band updated to ${bandLabel}.`,
      );
      showToast(
        'success',
        'Band updated',
        `${student.full_name} → ${bandLabel} (internal teacher use)`,
      );
    } catch (err) {
      // Rollback optimistic update on failure
      setStudents((current) =>
        revertOptimisticBand(current, student.student_id, previousBand),
      );
      const message =
        err instanceof HomeworkApiError
          ? err.message
          : 'Could not update the band. The previous value has been restored.';
      setMutationError(message);
      showToast('error', 'Error saving band', message);
    } finally {
      setSavingStudentIds((prev) => {
        const next = new Set(prev);
        next.delete(student.student_id);
        return next;
      });
    }
  };

  if (!isOpen) {
    return null;
  }

  const distribution = countBandDistribution(students);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="course-bands-drawer-title"
    >
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs transition-opacity"
        onClick={onClose}
      />

      {/* Drawer panel */}
      <aside className="relative z-10 w-full max-w-lg bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col">
        {/* Header */}
        <div className="px-6 py-4 border-b border-slate-200 bg-slate-50/70 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <span className="w-7 h-7 rounded-lg bg-[#0d3471]/10 text-[#0d3471] flex items-center justify-center flex-shrink-0">
                <Lock className="w-4 h-4" />
              </span>
              <h2
                id="course-bands-drawer-title"
                className="text-base font-bold text-slate-900 truncate"
              >
                Course learning bands
              </h2>
            </div>
            <p className="text-xs text-slate-500 mt-1 truncate">
              {roster ? `${roster.course_code} · ${roster.course_name}` : courseName}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close learning bands drawer"
            className="rounded-lg p-1.5 text-slate-400 hover:text-slate-700 hover:bg-slate-200/70 transition-colors cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Mandatory privacy disclaimer */}
        <div className="px-6 py-3 bg-amber-50 border-b border-amber-200/90 flex items-start gap-2.5">
          <ShieldAlert className="w-4 h-4 text-amber-700 flex-shrink-0 mt-0.5" />
          <p className="text-xs font-semibold text-amber-900 leading-snug">
            {PRIVATE_BAND_DISCLAIMER}
          </p>
        </div>

        {/* Distribution summary bar */}
        {!isLoading && !loadError && students.length > 0 && (
          <div className="px-6 py-3 border-b border-slate-100 bg-white flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="text-slate-500 font-medium">
              {students.length} {students.length === 1 ? 'student' : 'students'}
            </span>
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-800 border border-amber-200 font-semibold">
                Support: {distribution.support}
              </span>
              <span className="px-2 py-0.5 rounded-full bg-blue-50 text-[#0d3471] border border-blue-200 font-semibold">
                Core: {distribution.core}
              </span>
              <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold">
                Plus: {distribution.plus}
              </span>
            </div>
          </div>
        )}

        {/* Feedback banners */}
        {mutationError && (
          <div
            role="alert"
            className="mx-6 mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <AlertCircle className="w-4 h-4 text-[#c81414] flex-shrink-0 mt-0.5" />
            <span>{mutationError}</span>
          </div>
        )}
        {lastSavedNotice && !mutationError && (
          <div
            role="status"
            className="mx-6 mt-4 flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs text-emerald-800"
          >
            <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
            <span>{lastSavedNotice}</span>
          </div>
        )}

        {/* Drawer content */}
        <div className="flex-1 overflow-y-auto p-6">
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-16 gap-3 text-slate-500">
              <LoadingSpinner size="lg" />
              <p className="text-xs font-medium">Loading course students...</p>
            </div>
          ) : loadError ? (
            <div
              role="alert"
              className="rounded-2xl border border-red-200 bg-red-50/80 p-5 text-center space-y-3"
            >
              <AlertCircle className="w-7 h-7 text-[#c81414] mx-auto" />
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-red-900">
                  Could not load student list
                </h3>
                <p className="text-xs text-red-700">{loadError}</p>
              </div>
              <Button
                type="button"
                variant="outline"
                size="sm"
                icon={<RefreshCw className="w-3.5 h-3.5" />}
                onClick={() => {
                  void loadRoster();
                }}
              >
                Retry
              </Button>
            </div>
          ) : students.length === 0 ? (
            <EmptyState
              icon={Users}
              title="No enrolled students"
              description="This course does not have any active students to assign a learning band to yet."
            />
          ) : (
            <ul className="space-y-3">
              {students.map((student) => {
                const isSaving = savingStudentIds.has(student.student_id);
                return (
                  <li
                    key={student.student_id}
                    className="rounded-xl border border-slate-200/90 bg-white p-3.5 shadow-2xs flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-slate-900 truncate">
                          {student.full_name}
                        </span>
                        {isSaving && (
                          <LoadingSpinner size="sm" className="border-[#0d3471]" />
                        )}
                      </div>
                      <span className="text-[11px] text-slate-500 capitalize">
                        Enrolment: {student.status}
                      </span>
                    </div>

                    <div
                      role="group"
                      aria-label={`Learning band for ${student.full_name}`}
                      className="inline-flex rounded-xl bg-slate-100 p-1 gap-1 self-start sm:self-auto"
                    >
                      {BAND_OPTIONS.map((option) => {
                        const isActive = student.learning_band === option.value;
                        return (
                          <button
                            key={option.value}
                            type="button"
                            disabled={isSaving}
                            aria-pressed={isActive}
                            onClick={() => {
                              void handleBandChange(student, option.value);
                            }}
                            className={`px-2.5 py-1.5 text-xs font-semibold rounded-lg border transition-all cursor-pointer disabled:opacity-60 disabled:cursor-wait ${
                              isActive
                                ? option.activeClass
                                : 'border-transparent text-slate-600 hover:text-slate-900 hover:bg-white/70'
                            }`}
                          >
                            {option.label}
                          </button>
                        );
                      })}
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {/* Footer */}
        <div className="px-6 py-3.5 border-t border-slate-200 bg-slate-50/70 flex items-center justify-between gap-3">
          <span className="text-[11px] text-slate-500">
            Changes are saved immediately on the server.
          </span>
          <Button type="button" variant="secondary" size="sm" onClick={onClose}>
            Close
          </Button>
        </div>
      </aside>
    </div>
  );
};
