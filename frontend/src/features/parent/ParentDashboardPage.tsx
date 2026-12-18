import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Award,
  BookOpen,
  Check,
  Copy,
  Flame,
  GraduationCap,
  MessageSquare,
  Play,
  RefreshCw,
  Sparkles,
  Star,
  Users,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { CommunicationsPanel } from '../communications/CommunicationsPanel';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import {
  parentApi,
  type ParentChildSummary,
  type ParentFamilySummaryItem,
} from '../../services/parentApi';

export const ParentDashboardPage: React.FC = () => {
  const [children, setChildren] = useState<ParentChildSummary[]>([]);
  const [selectedStudentId, setSelectedStudentId] = useState<string>('');
  const [summaries, setSummaries] = useState<ParentFamilySummaryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingSummaries, setLoadingSummaries] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedCode, setCopiedCode] = useState(false);
  const [activeParentTab, setActiveParentTab] = useState<
    'overview' | 'messages'
  >('overview');

  const loadChildren = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await parentApi.listMyChildren();
      setChildren(list);
      setSelectedStudentId((prev) =>
        prev && list.some((c) => c.student_id === prev)
          ? prev
          : (list[0]?.student_id ?? ''),
      );
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'Could not load family information.',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadChildren();
  }, [loadChildren]);

  useEffect(() => {
    if (!selectedStudentId) {
      setSummaries([]);
      return;
    }
    let cancelled = false;
    setLoadingSummaries(true);
    void (async () => {
      try {
        const items = await parentApi.listChildSummaries(selectedStudentId);
        if (!cancelled) setSummaries(items);
      } catch {
        if (!cancelled) setSummaries([]);
      } finally {
        if (!cancelled) setLoadingSummaries(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedStudentId]);

  const activeChild =
    children.find((c) => c.student_id === selectedStudentId) ?? null;

  const handleCopyCode = async (code: string) => {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      await navigator.clipboard.writeText(code);
    }
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 2000);
  };

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="bg-white rounded-2xl border border-slate-200/90 border-l-4 border-l-emerald-600 p-5 shadow-card flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shadow-xs flex-shrink-0">
            <Users className="w-5 h-5" />
          </span>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
              Families Area
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
              Follow your children&apos;s daily practice, view their weekly
              summaries, and message their teachers.
            </p>
          </div>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          icon={<RefreshCw className="w-4 h-4" />}
          onClick={() => void loadChildren()}
        >
          Refresh
        </Button>
      </div>

      {loading && (
        <div className="bg-white rounded-2xl border border-slate-200 p-12 flex flex-col items-center gap-3 text-slate-500">
          <LoadingSpinner size="md" />
          <p className="text-xs font-medium">Loading your children&apos;s profiles...</p>
        </div>
      )}

      {!loading && error && (
        <div
          role="alert"
          className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800"
        >
          {error}
        </div>
      )}

      {!loading && !error && children.length === 0 && (
        <div className="bg-white rounded-2xl border border-slate-200 p-10 text-center space-y-2">
          <GraduationCap className="w-10 h-10 text-slate-300 mx-auto" />
          <h2 className="text-base font-bold text-slate-800">
            No students are linked to your account yet
          </h2>
          <p className="text-xs text-slate-500 max-w-md mx-auto">
            Please ask Get Idiomas administration to link your family account to
            your child&apos;s profile.
          </p>
        </div>
      )}

      {!loading && !error && children.length > 0 && activeChild && (
        <>
          {/* Section tabs: Children & Homework vs Messages with teacher */}
          <div
            data-tour="parent-tabs"
            className="inline-flex items-center gap-1.5 bg-white p-1.5 rounded-2xl border border-slate-200/90 shadow-xs"
          >
            <button
              type="button"
              onClick={() => setActiveParentTab('overview')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-bold transition-all cursor-pointer ${
                activeParentTab === 'overview'
                  ? 'bg-emerald-600 text-white shadow-xs'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <GraduationCap className="w-4 h-4" />
              Children, Homework & Summaries
            </button>
            <button
              type="button"
              onClick={() => setActiveParentTab('messages')}
              className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs sm:text-sm font-bold transition-all cursor-pointer ${
                activeParentTab === 'messages'
                  ? 'bg-emerald-600 text-white shadow-xs'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              <MessageSquare className="w-4 h-4" />
              Messages with teacher
            </button>
          </div>

          {activeParentTab === 'messages' ? (
            <CommunicationsPanel
              mode="parent"
              students={children.flatMap((c) =>
                c.courses.map((course) => ({
                  studentId: c.student_id,
                  studentName: c.full_name,
                  courseId: course.course_id,
                  courseName: course.course_name,
                })),
              )}
            />
          ) : (
            <>
          {/* Child switcher when parent has multiple children */}
          {children.length > 1 && (
            <div className="flex flex-wrap items-center gap-2">
              {children.map((child) => {
                const isSelected = child.student_id === activeChild.student_id;
                return (
                  <button
                    key={child.student_id}
                    type="button"
                    onClick={() => setSelectedStudentId(child.student_id)}
                    className={`inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all cursor-pointer ${
                      isSelected
                        ? 'bg-[#0d3471] text-white shadow-sm'
                        : 'bg-white border border-slate-200 text-slate-700 hover:bg-slate-50'
                    }`}
                  >
                    <GraduationCap className="w-4 h-4" />
                    {child.full_name}
                    {child.school_grade && (
                      <span className="opacity-75">· {child.school_grade}</span>
                    )}
                  </button>
                );
              })}
            </div>
          )}

          {/* Selected child hero card with Direct Homework Launch */}
          <section className="bg-white rounded-3xl border border-slate-200/90 p-6 shadow-card space-y-5">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-xl font-extrabold text-slate-900">
                    {activeChild.full_name}
                  </h2>
                  {activeChild.school_grade && (
                    <span className="px-2.5 py-0.5 rounded-full bg-sky-50 border border-sky-200 text-[#0d3471] text-xs font-bold">
                      {activeChild.school_grade}
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                  {activeChild.courses.map((c) => (
                    <span
                      key={c.course_id}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 text-slate-700 font-semibold"
                    >
                      <BookOpen className="w-3 h-3 text-[#0d3471]" />
                      {c.course_name}
                    </span>
                  ))}
                  {activeChild.student_access_code && (
                    <button
                      type="button"
                      onClick={() =>
                        void handleCopyCode(activeChild.student_access_code!)
                      }
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-50 border border-amber-200 text-amber-900 font-mono font-bold cursor-pointer hover:bg-amber-100"
                    >
                      Code: {activeChild.student_access_code}
                      {copiedCode ? (
                        <Check className="w-3 h-3 text-emerald-600" />
                      ) : (
                        <Copy className="w-3 h-3 opacity-60" />
                      )}
                    </button>
                  )}
                </div>
              </div>

              <Link
                to={`/parent/children/${activeChild.student_id}/homework`}
                className="inline-flex items-center justify-center gap-2 px-5 py-3 rounded-2xl bg-[#0d3471] hover:bg-[#092654] text-white text-sm font-extrabold shadow-md transition-all"
              >
                <Play className="w-4 h-4 fill-white" />
                Open {activeChild.first_name}&apos;s homework
              </Link>
            </div>

            {/* Effort & consistency stats */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="p-4 rounded-2xl bg-orange-50/70 border border-orange-200/80 flex items-center gap-3">
                <Flame className="w-7 h-7 text-orange-500 flex-shrink-0" />
                <div>
                  <p className="text-xl font-black text-orange-700">
                    {activeChild.current_streak}{' '}
                    {activeChild.current_streak === 1 ? 'day' : 'days'}
                  </p>
                  <p className="text-xs font-semibold text-slate-600">
                    Current streak (record: {activeChild.longest_streak})
                  </p>
                </div>
              </div>
              <div className="p-4 rounded-2xl bg-amber-50/70 border border-amber-200/80 flex items-center gap-3">
                <Star className="w-7 h-7 text-amber-500 fill-amber-400 flex-shrink-0" />
                <div>
                  <p className="text-xl font-black text-amber-700">
                    {activeChild.total_stars}
                  </p>
                  <p className="text-xs font-semibold text-slate-600">
                    Effort stars
                  </p>
                </div>
              </div>
              <div className="p-4 rounded-2xl bg-indigo-50/70 border border-indigo-200/80 flex items-center gap-3">
                <Award className="w-7 h-7 text-indigo-600 flex-shrink-0" />
                <div>
                  <p className="text-xl font-black text-indigo-700">
                    {activeChild.badges.length}
                  </p>
                  <p className="text-xs font-semibold text-slate-600">
                    Consistency badges
                  </p>
                </div>
              </div>
            </div>
          </section>

          {/* Weekly family summaries */}
          <section className="space-y-3">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-[#0d3471]" />
              <h3 className="text-sm font-bold text-slate-900">
                {activeChild.first_name}&apos;s weekly summaries
              </h3>
            </div>

            {loadingSummaries ? (
              <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center">
                <LoadingSpinner size="sm" />
              </div>
            ) : summaries.length === 0 ? (
              <div className="bg-white rounded-2xl border border-slate-200 p-8 text-center text-xs text-slate-500">
                No weekly summaries have been published for{' '}
                {activeChild.first_name} yet.
              </div>
            ) : (
              <div className="space-y-4">
                {summaries.map((item) => (
                  <article
                    key={item.id}
                    className="bg-white rounded-2xl border border-slate-200 p-5 shadow-2xs space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2.5">
                      <div>
                        <h4 className="text-sm font-bold text-slate-900">
                          {item.week_label}
                        </h4>
                        <p className="text-xs text-slate-500">
                          {item.course_name}
                        </p>
                      </div>
                      <span className="text-[11px] text-slate-400">
                        {item.week_start_date}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs sm:text-sm">
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                        <p className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                          What we worked on
                        </p>
                        <p className="text-slate-800">
                          {item.summary.what_we_worked_on}
                        </p>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                        <p className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                          Effort and consistency
                        </p>
                        <p className="text-slate-800">
                          {item.summary.effort_and_consistency}
                        </p>
                      </div>
                      <div className="p-3 rounded-xl bg-slate-50 border border-slate-100">
                        <p className="text-[11px] font-bold uppercase text-slate-500 mb-1">
                          Strengths and next steps
                        </p>
                        <p className="text-slate-800">
                          {item.summary.strengths_and_next_steps}
                        </p>
                      </div>
                      <div className="p-3 rounded-xl bg-amber-50/70 border border-amber-200/80">
                        <p className="text-[11px] font-bold uppercase text-amber-800 mb-1">
                          2-minute idea at home
                        </p>
                        <p className="text-slate-900 font-medium">
                          {item.summary.home_tip_2min}
                        </p>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
            </>
          )}
        </>
      )}
    </div>
  );
};
