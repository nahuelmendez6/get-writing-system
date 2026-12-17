import React, { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  BookOpen,
  ClipboardCheck,
  EyeOff,
  FolderOpen,
  GraduationCap,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  UserPlus,
  Users,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import {
  adminApi,
  type CourseStatusFilter,
  type CourseSummary,
} from '../../services/adminApi';
import { CourseMembersModal } from './CourseMembersModal';
import { CourseModal } from './CourseModal';

export const CourseListPage: React.FC = () => {
  const navigate = useNavigate();
  const { role } = useAuth();
  const isAdmin = role === 'admin' || role === 'superadmin';
  const { showToast } = useToast();

  const [courses, setCourses] = useState<CourseSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState('');
  const [statusFilter, setStatusFilter] =
    useState<CourseStatusFilter>('active');
  const [togglingCourseId, setTogglingCourseId] = useState<string | null>(null);
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [membersModalCourse, setMembersModalCourse] =
    useState<CourseSummary | null>(null);

  const loadCourses = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const loaded = await adminApi.listCourses(
        isAdmin ? { status: statusFilter } : undefined,
      );
      setCourses(loaded);
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cargar el listado de cursos.',
      );
    } finally {
      setLoading(false);
    }
  }, [isAdmin, statusFilter]);

  useEffect(() => {
    void loadCourses();
  }, [loadCourses]);

  const visibleCourses = courses.filter((course) => {
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    return (
      course.name.toLowerCase().includes(q) ||
      course.code.toLowerCase().includes(q) ||
      (course.curriculum_profile_code ?? '').toLowerCase().includes(q) ||
      course.teachers.some((t) => t.full_name.toLowerCase().includes(q))
    );
  });

  const handleCourseUpdated = (updated: CourseSummary) => {
    setCourses((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
    setMembersModalCourse(updated);
  };

  const handleToggleCourseActive = async (course: CourseSummary) => {
    const nextActive = !course.is_active;
    setTogglingCourseId(course.id);
    try {
      const updated = await adminApi.updateCourse(course.id, {
        is_active: nextActive,
      });
      if (
        (statusFilter === 'active' && !updated.is_active) ||
        (statusFilter === 'inactive' && updated.is_active)
      ) {
        setCourses((prev) => prev.filter((c) => c.id !== updated.id));
      } else {
        setCourses((prev) =>
          prev.map((c) => (c.id === updated.id ? updated : c)),
        );
      }
      if (membersModalCourse?.id === updated.id) {
        setMembersModalCourse(updated);
      }
      showToast(
        nextActive ? 'success' : 'info',
        nextActive ? 'Curso reactivado' : 'Curso deshabilitado',
        nextActive
          ? `El curso "${course.name}" vuelve a estar activo y visible.`
          : `El curso "${course.name}" quedó deshabilitado y ya no aparecerá en la plataforma. Puedes consultarlo filtrando por Inactivos.`,
      );
    } catch (err) {
      showToast(
        'error',
        'Error al actualizar curso',
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cambiar el estado del curso.',
      );
    } finally {
      setTogglingCourseId(null);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div
        data-tour="courses-header"
        className="bg-white rounded-2xl border border-slate-200/90 border-l-4 border-l-emerald-600 p-5 shadow-card flex flex-col sm:flex-row sm:items-center justify-between gap-4"
      >
        <div className="flex items-center gap-3">
          <span className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shadow-xs flex-shrink-0">
            <BookOpen className="w-5 h-5" />
          </span>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
              {isAdmin ? 'Gestión de Cursos' : 'Mis Cursos'}
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-0.5">
              {isAdmin
                ? 'Administra cursos, perfiles curriculares (GET 3), docentes asignados y matrículas.'
                : 'Cursos asignados conectados a Deberes IA y seguimiento semanal.'}
            </p>
          </div>
        </div>

        {isAdmin && (
          <Button
            variant="primary"
            size="sm"
            onClick={() => setIsCreateModalOpen(true)}
            icon={<Plus className="w-4 h-4" />}
          >
            Nuevo curso
          </Button>
        )}
      </div>

      {/* Search & Status Filter */}
      <div
        data-tour="courses-filters"
        className="bg-white p-4 rounded-2xl border border-slate-200/90 shadow-card flex flex-col md:flex-row md:items-center justify-between gap-3"
      >
        <div className="relative flex-1 max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Buscar por nombre, código, perfil o docente..."
            className="w-full pl-9 pr-4 py-2 text-xs rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
          />
        </div>
        <div className="flex flex-wrap items-center justify-between md:justify-end gap-3">
          {isAdmin && (
            <div className="flex items-center gap-1.5">
              <span className="text-xs text-slate-400 font-semibold mr-1">
                Estado:
              </span>
              {(
                [
                  { id: 'active', label: 'Activos' },
                  { id: 'inactive', label: 'Inactivos' },
                  { id: 'all', label: 'Todos' },
                ] as const
              ).map((option) => (
                <button
                  key={option.id}
                  type="button"
                  onClick={() => setStatusFilter(option.id)}
                  className={`px-3 py-1 rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                    statusFilter === option.id
                      ? 'bg-[#0d3471] text-white'
                      : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                  }`}
                >
                  {option.label}
                </button>
              ))}
            </div>
          )}
          <span className="text-xs font-semibold text-slate-500">
            {visibleCourses.length} curso{visibleCourses.length === 1 ? '' : 's'}
          </span>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="p-4 rounded-2xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800 flex items-center justify-between gap-3"
        >
          <span>{error}</span>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void loadCourses()}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Reintentar
          </Button>
        </div>
      )}

      {loading ? (
        <div className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-12 flex flex-col items-center gap-3 text-slate-500">
          <LoadingSpinner size="md" />
          <span className="text-xs font-medium">Cargando cursos...</span>
        </div>
      ) : visibleCourses.length === 0 ? (
        <div className="text-center py-12 bg-white rounded-2xl border border-slate-200/90 shadow-card space-y-2">
          <BookOpen className="w-10 h-10 text-slate-300 mx-auto" />
          <h3 className="text-sm font-semibold text-slate-700">
            {isAdmin && statusFilter === 'inactive'
              ? 'No hay cursos inactivos'
              : 'No hay cursos disponibles'}
          </h3>
          <p className="text-xs text-slate-400">
            {isAdmin
              ? statusFilter === 'inactive'
                ? 'Los cursos que deshabilites aparecerán en esta sección.'
                : 'Crea un curso y asígnalo a un perfil curricular para empezar.'
              : 'Aún no tienes cursos asignados en tu cuenta.'}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {visibleCourses.map((course) => (
            <div
              key={course.id}
              className={`bg-white rounded-3xl border border-slate-200/90 border-t-4 ${
                course.is_active
                  ? 'border-t-[#0d3471]'
                  : 'border-t-slate-400 opacity-85'
              } shadow-card hover:shadow-lg hover:-translate-y-0.5 transition-all p-5 flex flex-col justify-between`}
            >
              <div>
                <div className="flex items-center justify-between gap-2 mb-3">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-[11px] font-bold uppercase px-2 py-0.5 rounded-md bg-[#0d3471]/10 text-[#0d3471]">
                      {course.level}
                    </span>
                    {course.curriculum_profile_code ? (
                      <span className="text-[11px] font-bold uppercase px-2 py-0.5 rounded-md bg-emerald-50 text-emerald-700 border border-emerald-200">
                        {course.curriculum_profile_code}
                      </span>
                    ) : (
                      <span className="text-[11px] font-bold px-2 py-0.5 rounded-md bg-amber-50 text-amber-800 border border-amber-200">
                        Sin currículo
                      </span>
                    )}
                    {!course.is_active && (
                      <span className="text-[11px] font-bold uppercase px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 border border-slate-300">
                        Inactivo
                      </span>
                    )}
                  </div>
                  <span className="font-mono text-[11px] font-semibold text-slate-600 bg-slate-100 border border-slate-200/80 px-2 py-0.5 rounded">
                    {course.code}
                  </span>
                </div>

                <Link
                  to={`/courses/${course.id}`}
                  className="block group"
                >
                  <h3 className="text-base font-bold text-slate-900 group-hover:text-[#0d3471] leading-snug transition-colors">
                    {course.name}
                  </h3>
                </Link>
                <p className="text-xs text-slate-500 mt-1">
                  Periodo {course.academic_period}
                </p>

                <div className="mt-4 p-3 rounded-xl bg-slate-50/90 border border-slate-200/70 space-y-2 text-xs text-slate-600">
                  <div className="flex items-center gap-2">
                    <GraduationCap className="w-4 h-4 text-[#0d3471] flex-shrink-0" />
                    <span className="truncate">
                      <strong>Docente:</strong>{' '}
                      {course.teachers.length > 0
                        ? course.teachers.map((t) => t.full_name).join(', ')
                        : 'Sin asignar'}
                    </span>
                  </div>
                  <div className="flex items-center gap-2">
                    <Users className="w-4 h-4 text-sky-600 flex-shrink-0" />
                    <span>
                      <strong>{course.student_count}</strong> alumno
                      {course.student_count === 1 ? '' : 's'} matriculado
                      {course.student_count === 1 ? '' : 's'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-5 pt-4 border-t border-slate-100 flex flex-wrap items-center gap-2">
                {(isAdmin || role === 'teacher') && (
                  <Link
                    to={`/courses/${course.id}`}
                    className={`w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold transition-colors ${
                      !course.curriculum_profile_id && isAdmin
                        ? 'bg-sky-50 border border-sky-300 text-[#0d3471] hover:bg-sky-100'
                        : 'border border-[#0d3471]/30 text-[#0d3471] hover:bg-[#0d3471]/5'
                    }`}
                  >
                    <FolderOpen className="w-3.5 h-3.5" />
                    {isAdmin
                      ? course.curriculum_profile_id
                        ? 'Abrir curso y currículo'
                        : 'Abrir curso y cargar booklets'
                      : 'Ver detalle y currículo'}
                  </Link>
                )}
                {(isAdmin || role === 'teacher') && course.is_active && (
                  <>
                    <Link
                      to="/homework"
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50 flex-1"
                    >
                      <ClipboardCheck className="w-3.5 h-3.5 text-[#0d3471]" />
                      Deberes IA
                    </Link>
                    <Link
                      to="/homework/dashboard"
                      className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#0d3471] text-white text-xs font-semibold hover:bg-[#092654] flex-1"
                    >
                      <BarChart3 className="w-3.5 h-3.5" />
                      Seguimiento
                    </Link>
                  </>
                )}
                {isAdmin && (
                  <>
                    <button
                      type="button"
                      onClick={() => setMembersModalCourse(course)}
                      className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 text-xs font-semibold text-[#0d3471] hover:bg-sky-50 transition-colors cursor-pointer"
                    >
                      <UserPlus className="w-3.5 h-3.5" />
                      Gestionar docentes y alumnos
                    </button>
                    <button
                      type="button"
                      disabled={togglingCourseId === course.id}
                      onClick={() => void handleToggleCourseActive(course)}
                      className={`w-full inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-xl border text-xs font-semibold transition-colors cursor-pointer disabled:opacity-50 ${
                        course.is_active
                          ? 'border-rose-200 text-rose-700 hover:bg-rose-50'
                          : 'border-emerald-200 bg-emerald-50/70 text-emerald-700 hover:bg-emerald-100/70'
                      }`}
                    >
                      {course.is_active ? (
                        <>
                          <EyeOff className="w-3.5 h-3.5" />
                          {togglingCourseId === course.id
                            ? 'Deshabilitando...'
                            : 'Deshabilitar curso'}
                        </>
                      ) : (
                        <>
                          <RotateCcw className="w-3.5 h-3.5" />
                          {togglingCourseId === course.id
                            ? 'Reactivando...'
                            : 'Reactivar curso'}
                        </>
                      )}
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <CourseModal
        isOpen={isCreateModalOpen}
        onClose={() => setIsCreateModalOpen(false)}
        onSaved={(created, openCourseWorkspace) => {
          if (openCourseWorkspace) {
            navigate(`/courses/${created.id}`);
          } else {
            void loadCourses();
          }
        }}
      />

      <CourseMembersModal
        isOpen={Boolean(membersModalCourse)}
        onClose={() => setMembersModalCourse(null)}
        course={membersModalCourse}
        onUpdated={handleCourseUpdated}
      />
    </div>
  );
};
