import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  BarChart3,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  Clock,
  Download,
  FileJson,
  FolderKanban,
  GraduationCap,
  Layers,
  Link2,
  Pencil,
  Plus,
  RefreshCw,
  Sparkles,
  Upload,
  UserPlus,
  Users,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useAuth } from '../../contexts/AuthContext';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import type {
  CurriculumProfileSummary,
  CurriculumProfileTree,
} from '../homework/types/homework';
import { curriculumAdminApi } from '../curriculum/api/curriculumAdminApi';
import { CurriculumDraftEditor } from '../curriculum/components/CurriculumDraftEditor';
import { CurriculumJsonImportModal } from '../curriculum/components/CurriculumJsonImportModal';
import { CurriculumUploadModal } from '../curriculum/components/CurriculumUploadModal';
import { IngestionProgressBanner } from '../curriculum/components/IngestionProgressBanner';
import { PublishedCurriculumEditor } from '../curriculum/components/PublishedCurriculumEditor';
import type {
  CurriculumIngestionJobDetail,
  CurriculumIngestionJobSummary,
  CurriculumIngestionStatus,
  CurriculumProfileEditorResponse,
} from '../curriculum/types/curriculumIngest';
import { adminApi, type CourseSummary } from '../../services/adminApi';
import { CourseMembersModal } from './CourseMembersModal';

const STATUS_BADGES: Record<
  CurriculumIngestionStatus,
  { label: string; className: string }
> = {
  queued: {
    label: 'En cola',
    className: 'bg-sky-50 text-sky-800 border-sky-200',
  },
  processing: {
    label: 'Procesando IA',
    className: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  },
  ready_for_review: {
    label: 'Listo para revisar',
    className: 'bg-amber-50 text-amber-900 border-amber-200',
  },
  published: {
    label: 'Publicado',
    className: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  failed: {
    label: 'Error',
    className: 'bg-rose-50 text-rose-800 border-rose-200',
  },
};

export const CourseDetailPage: React.FC = () => {
  const { courseId } = useParams<{ courseId: string }>();
  const navigate = useNavigate();
  const { role } = useAuth();
  const isAdmin = role === 'admin' || role === 'superadmin';
  const canManageCurriculum = isAdmin || role === 'teacher';
  const { showToast } = useToast();

  const [course, setCourse] = useState<CourseSummary | null>(null);
  const [profiles, setProfiles] = useState<CurriculumProfileSummary[]>([]);
  const [profileTree, setProfileTree] = useState<CurriculumProfileTree | null>(
    null,
  );
  const [jobs, setJobs] = useState<CurriculumIngestionJobSummary[]>([]);
  const [activeJob, setActiveJob] =
    useState<CurriculumIngestionJobDetail | null>(null);
  const [editingProfile, setEditingProfile] =
    useState<CurriculumProfileEditorResponse | null>(null);
  const [isOpeningManualEdit, setIsOpeningManualEdit] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedProfileId, setSelectedProfileId] = useState<string>('');
  const [isSavingProfile, setIsSavingProfile] = useState(false);
  const [isExportingJson, setIsExportingJson] = useState(false);

  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [uploadTargetProfile, setUploadTargetProfile] =
    useState<CurriculumProfileSummary | null>(null);
  const [jsonModalOpen, setJsonModalOpen] = useState(false);
  const [membersModalOpen, setMembersModalOpen] = useState(false);

  const [expandedUnitIds, setExpandedUnitIds] = useState<
    Record<string, boolean>
  >({});

  const loadWorkspace = useCallback(async () => {
    if (!courseId) return;
    setLoading(true);
    setError(null);
    try {
      const loadedCourse = await adminApi.getCourse(courseId);
      setCourse(loadedCourse);
      setSelectedProfileId(loadedCourse.curriculum_profile_id ?? '');

      const [loadedProfiles, loadedJobs, loadedTree] = await Promise.all([
        canManageCurriculum
          ? curriculumAdminApi.listProfiles()
          : Promise.resolve([]),
        canManageCurriculum
          ? curriculumAdminApi.listIngestionJobs(20, courseId)
          : Promise.resolve([]),
        loadedCourse.curriculum_profile_id
          ? curriculumAdminApi
              .getProfileTree(loadedCourse.curriculum_profile_id)
              .catch(() => null)
          : Promise.resolve(null),
      ]);

      setProfiles(loadedProfiles);
      setJobs(loadedJobs);
      setProfileTree(loadedTree);
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo cargar la información del curso.',
      );
    } finally {
      setLoading(false);
    }
  }, [courseId, canManageCurriculum]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const assignedProfile = useMemo<CurriculumProfileSummary | null>(() => {
    if (!course?.curriculum_profile_id) return null;
    return (
      profiles.find((p) => p.id === course.curriculum_profile_id) ??
      profileTree ??
      null
    );
  }, [course?.curriculum_profile_id, profiles, profileTree]);

  const courseContext = useMemo(
    () =>
      course
        ? {
            id: course.id,
            code: course.code,
            name: course.name,
            level: course.level,
          }
        : null,
    [course],
  );

  const totalItems = useMemo(
    () =>
      profileTree?.units.reduce((acc, u) => acc + u.items.length, 0) ?? 0,
    [profileTree],
  );

  const handleAssignExistingProfile = async () => {
    if (!course) return;
    const nextProfileId = selectedProfileId || null;
    if (nextProfileId === course.curriculum_profile_id) return;
    setIsSavingProfile(true);
    try {
      await curriculumAdminApi.assignCourseCurriculumProfile(
        course.id,
        nextProfileId,
      );
      const selectedProfileObj = profiles.find((p) => p.id === nextProfileId);
      showToast(
        'success',
        nextProfileId
          ? 'Perfil curricular asignado'
          : 'Perfil curricular desvinculado',
        nextProfileId
          ? `El curso "${course.name}" ahora usa ${selectedProfileObj?.code ?? 'el perfil seleccionado'}.`
          : `Se quitó el perfil curricular de "${course.name}".`,
      );
      await loadWorkspace();
    } catch (err) {
      showToast(
        'error',
        'No se pudo actualizar el perfil',
        err instanceof HomeworkApiError
          ? err.message
          : 'Inténtalo de nuevo en unos segundos.',
      );
    } finally {
      setIsSavingProfile(false);
    }
  };

  const handleOpenManualEdit = async () => {
    if (!assignedProfile) return;
    setIsOpeningManualEdit(true);
    try {
      const editorData = await curriculumAdminApi.getProfileForEdit(
        assignedProfile.id,
      );
      setEditingProfile(editorData);
    } catch (err) {
      showToast(
        'error',
        'No se pudo abrir el editor manual',
        err instanceof Error
          ? err.message
          : 'Error cargando el currículo para edición manual.',
      );
    } finally {
      setIsOpeningManualEdit(false);
    }
  };

  const handleExportProfileJson = async () => {
    if (!assignedProfile) return;
    setIsExportingJson(true);
    try {
      const seed = await curriculumAdminApi.exportProfileJson(
        assignedProfile.id,
      );
      const blob = new Blob([JSON.stringify(seed, null, 2) + '\n'], {
        type: 'application/json',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${assignedProfile.code.toLowerCase()}_curriculum.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      showToast(
        'error',
        'Error al exportar JSON',
        err instanceof Error
          ? err.message
          : 'No se pudo exportar el currículo en JSON.',
      );
    } finally {
      setIsExportingJson(false);
    }
  };

  const handleOpenJob = async (jobId: string) => {
    try {
      const detail = await curriculumAdminApi.getIngestionJob(jobId);
      setActiveJob(detail);
    } catch (err) {
      showToast(
        'error',
        'No se pudo abrir el borrador',
        err instanceof Error
          ? err.message
          : 'Error cargando el detalle del borrador.',
      );
    }
  };

  const handleJobCreated = (job: CurriculumIngestionJobDetail) => {
    setActiveJob(job);
    void loadWorkspace();
  };

  const handleJobUpdated = useCallback(
    (updated: CurriculumIngestionJobDetail) => {
      setActiveJob(updated);
      setJobs((prev) =>
        prev.map((j) =>
          j.id === updated.id
            ? {
                ...j,
                status: updated.status,
                warnings_count: updated.warnings_json.length,
                validation_errors_count: updated.validation_errors.length,
                model_used: updated.model_used,
                error_message: updated.error_message,
                published_at: updated.published_at,
              }
            : j,
        ),
      );
    },
    [],
  );

  if (loading && !course) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-12 flex flex-col items-center gap-3 text-slate-500">
        <LoadingSpinner size="lg" />
        <span className="text-xs font-semibold">Cargando curso...</span>
      </div>
    );
  }

  if (error || !course) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-10 text-center space-y-3">
        <AlertCircle className="w-10 h-10 text-rose-500 mx-auto" />
        <p className="text-sm font-bold text-slate-800">
          {error ?? 'Curso no encontrado.'}
        </p>
        <div className="flex items-center justify-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => navigate('/courses')}
            icon={<ArrowLeft className="w-4 h-4" />}
          >
            Volver a Cursos
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => void loadWorkspace()}
            icon={<RefreshCw className="w-4 h-4" />}
          >
            Reintentar
          </Button>
        </div>
      </div>
    );
  }

  // Manual Published Curriculum Editor inside the course workspace
  if (editingProfile) {
    return (
      <div className="max-w-6xl mx-auto space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => {
              setEditingProfile(null);
              void loadWorkspace();
            }}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0d3471] hover:underline cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            Volver al curso {course.name}
          </button>
          <div className="text-xs text-slate-500">
            Curso <strong className="text-slate-800">{course.code}</strong> ·
            Edición manual de{' '}
            <span className="font-mono font-semibold text-slate-700">
              {editingProfile.seed_json.profile.code}
            </span>
          </div>
        </div>

        <PublishedCurriculumEditor
          editorData={editingProfile}
          onSaved={() => {
            showToast(
              'success',
              'Currículo actualizado',
              'Los cambios manuales se guardaron correctamente.',
            );
            void loadWorkspace();
          }}
        />
      </div>
    );
  }

  // Active AI ingestion / draft review inside the course workspace
  if (activeJob) {
    return (
      <div className="max-w-6xl mx-auto space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => {
              setActiveJob(null);
              void loadWorkspace();
            }}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0d3471] hover:underline cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            Volver al curso {course.name}
          </button>
          <div className="text-xs text-slate-500">
            Curso <strong className="text-slate-800">{course.code}</strong> ·
            Job <span className="font-mono">{activeJob.id.slice(0, 8)}</span> ·
            Modo{' '}
            <strong className="text-slate-700">
              {activeJob.mode === 'update' ? 'Actualización' : 'Creación'}
            </strong>
          </div>
        </div>

        <IngestionProgressBanner
          job={activeJob}
          onJobUpdated={handleJobUpdated}
          onRetryNewUpload={() => {
            setActiveJob(null);
            setUploadTargetProfile(
              activeJob.mode === 'update' ? assignedProfile : null,
            );
            setUploadModalOpen(true);
          }}
        />

        {activeJob.draft_json && (
          <CurriculumDraftEditor
            job={activeJob}
            courseContext={courseContext}
            onJobUpdated={handleJobUpdated}
            onPublished={() => {
              showToast(
                'success',
                'Currículo publicado y vinculado',
                `El currículo ha quedado publicado y asignado al curso "${course.name}".`,
              );
              void loadWorkspace();
            }}
          />
        )}
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Back breadcrumb */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => navigate('/courses')}
          className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-500 hover:text-[#0d3471] transition-colors cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4" />
          Volver al listado de cursos
        </button>

        {canManageCurriculum && (
          <Link
            to="/curriculum"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-[#0d3471]"
          >
            <FolderKanban className="w-3.5 h-3.5" />
            Ver catálogo global de Currículos y Booklets
          </Link>
        )}
      </div>

      {/* Course Header */}
      <div className="rounded-2xl bg-gradient-to-r from-[#061734] via-[#0a2754] to-[#0d3471] text-white p-6 shadow-lg flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="px-2.5 py-0.5 rounded-md text-[11px] font-bold uppercase bg-white/15 text-white">
              {course.level}
            </span>
            <span className="px-2.5 py-0.5 rounded-md font-mono text-[11px] font-semibold bg-white/10 text-sky-200">
              {course.code}
            </span>
            <span className="text-[11px] text-sky-200">
              Periodo {course.academic_period}
            </span>
            {course.curriculum_profile_code ? (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-400/20 text-emerald-200 border border-emerald-300/30">
                <CheckCircle2 className="w-3 h-3" />
                Currículo: {course.curriculum_profile_code}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-amber-400/20 text-amber-200 border border-amber-300/30">
                Sin perfil curricular asignado
              </span>
            )}
            {!course.is_active && (
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-slate-400/25 text-slate-200">
                Inactivo
              </span>
            )}
          </div>
          <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight">
            {course.name}
          </h1>
          <p className="text-xs text-sky-100/85">
            {course.teachers.length > 0
              ? `Docente(s): ${course.teachers.map((t) => t.full_name).join(', ')}`
              : 'Sin docente asignado todavía'}{' '}
            · {course.student_count} alumno
            {course.student_count === 1 ? '' : 's'} matriculado
            {course.student_count === 1 ? '' : 's'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 flex-shrink-0">
          {course.is_active && (
            <>
              <Link
                to="/homework"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-white/10 hover:bg-white/20 text-white border border-white/15"
              >
                <ClipboardCheck className="w-3.5 h-3.5" />
                Deberes IA
              </Link>
              <Link
                to="/homework/dashboard"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-white/10 hover:bg-white/20 text-white border border-white/15"
              >
                <BarChart3 className="w-3.5 h-3.5" />
                Seguimiento
              </Link>
            </>
          )}
          {isAdmin && (
            <button
              type="button"
              onClick={() => setMembersModalOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-white text-[#061734] hover:bg-sky-50 shadow-sm cursor-pointer"
            >
              <UserPlus className="w-3.5 h-3.5" />
              Docentes y alumnos
            </button>
          )}
        </div>
      </div>

      {/* Main Section: Curriculum & Course Materials */}
      <section className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-6 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4 border-b border-slate-100">
          <div className="flex items-center gap-3">
            <span className="w-9 h-9 rounded-xl bg-[#0d3471]/10 text-[#0d3471] flex items-center justify-center flex-shrink-0">
              <BookOpen className="w-5 h-5" />
            </span>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Currículo, Planificación y Booklets del curso
              </h2>
              <p className="text-xs text-slate-500">
                Sube archivos del curso (PDF, DOCX, TXT, MD) para generar o
                actualizar su currículo con IA, importa un JSON o vincula un
                perfil existente.
              </p>
            </div>
          </div>

          {canManageCurriculum && (
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => setJsonModalOpen(true)}
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-slate-300 text-slate-700 hover:bg-slate-50 cursor-pointer"
              >
                <FileJson className="w-4 h-4 text-[#0d3471]" />
                Importar JSON
              </button>
              <button
                type="button"
                onClick={() => {
                  setUploadTargetProfile(assignedProfile);
                  setUploadModalOpen(true);
                }}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] shadow-sm cursor-pointer"
              >
                <Sparkles className="w-4 h-4 text-sky-300" />
                {assignedProfile
                  ? 'Cargar materiales / Actualizar con IA'
                  : 'Cargar Booklets / Planificación con IA'}
              </button>
            </div>
          )}
        </div>

        {/* Empty Curriculum State vs Assigned Profile */}
        {!assignedProfile ? (
          <div className="rounded-2xl border-2 border-dashed border-sky-200 bg-sky-50/50 p-6 space-y-5">
            <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
              <div className="space-y-1">
                <h3 className="text-sm font-bold text-slate-900">
                  Este curso todavía no tiene perfil curricular asignado
                </h3>
                <p className="text-xs text-slate-600 max-w-2xl leading-relaxed">
                  Puedes subir directamente los booklets, módulos bridging,
                  phonics o guías de planificación docente para que la IA cree
                  el currículo de este curso y lo vincule automáticamente al
                  publicar, o bien asignar un perfil que ya exista en el
                  catálogo.
                </p>
              </div>
              {canManageCurriculum && (
                <button
                  type="button"
                  onClick={() => {
                    setUploadTargetProfile(null);
                    setUploadModalOpen(true);
                  }}
                  className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] shadow-sm flex-shrink-0 cursor-pointer"
                >
                  <Upload className="w-4 h-4" />
                  Subir planificación / booklets
                </button>
              )}
            </div>

            {canManageCurriculum && profiles.length > 0 && (
              <div className="pt-4 border-t border-sky-200/70 flex flex-col sm:flex-row sm:items-end gap-3">
                <div className="flex-1">
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    O asignar un perfil curricular existente del catálogo
                  </label>
                  <select
                    value={selectedProfileId}
                    onChange={(e) => setSelectedProfileId(e.target.value)}
                    className="w-full px-3 py-2 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  >
                    <option value="">Selecciona un perfil existente...</option>
                    {profiles.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.code} — {p.name} ({p.cefr_level})
                      </option>
                    ))}
                  </select>
                </div>
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  disabled={!selectedProfileId || isSavingProfile}
                  isLoading={isSavingProfile}
                  onClick={() => void handleAssignExistingProfile()}
                  icon={<Link2 className="w-3.5 h-3.5" />}
                >
                  Vincular perfil
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-4">
            {/* Assigned Profile Summary Card */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 space-y-4">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-md font-mono text-xs font-bold bg-[#0d3471]/10 text-[#0d3471]">
                      {assignedProfile.code}
                    </span>
                    <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-sky-50 text-sky-800 border border-sky-200">
                      {assignedProfile.cefr_level}
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {assignedProfile.age_min}–{assignedProfile.age_max} años ·{' '}
                      {profileTree?.units.length ?? 0} unidades · {totalItems}{' '}
                      ítems
                    </span>
                  </div>
                  <h3 className="text-sm font-bold text-slate-900 mt-1.5">
                    {assignedProfile.name}
                  </h3>
                </div>

                {canManageCurriculum && (
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      disabled={isOpeningManualEdit}
                      onClick={() => void handleOpenManualEdit()}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] cursor-pointer"
                    >
                      <Pencil className="w-3.5 h-3.5" />
                      {isOpeningManualEdit ? 'Abriendo...' : 'Editar a mano'}
                    </button>
                    <button
                      type="button"
                      disabled={isExportingJson}
                      onClick={() => void handleExportProfileJson()}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 cursor-pointer"
                    >
                      <Download className="w-3.5 h-3.5" />
                      {isExportingJson ? 'Exportando...' : 'Exportar JSON'}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setUploadTargetProfile(null);
                        setUploadModalOpen(true);
                      }}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-white border border-[#0d3471]/30 text-[#0d3471] hover:bg-sky-50 cursor-pointer"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      Crear nuevo perfil desde archivos
                    </button>
                  </div>
                )}
              </div>

              {/* Switch or unlink existing profile (Admin & Teacher) */}
              {canManageCurriculum && (
                <div className="pt-3 border-t border-slate-200/80 flex flex-col sm:flex-row sm:items-center gap-2.5">
                  <label className="text-xs font-semibold text-slate-600 flex-shrink-0">
                    Perfil asignado al curso:
                  </label>
                  <select
                    value={selectedProfileId}
                    onChange={(e) => setSelectedProfileId(e.target.value)}
                    className="flex-1 px-3 py-1.5 text-xs rounded-xl border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  >
                    <option value="">Sin perfil curricular</option>
                    {profiles.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.code} — {p.name} ({p.cefr_level})
                      </option>
                    ))}
                  </select>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={
                      selectedProfileId ===
                        (course.curriculum_profile_id ?? '') || isSavingProfile
                    }
                    isLoading={isSavingProfile}
                    onClick={() => void handleAssignExistingProfile()}
                  >
                    Guardar cambio
                  </Button>
                </div>
              )}
            </div>

            {/* Curriculum Units Preview Accordion */}
            {profileTree && profileTree.units.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5" />
                  Unidades del currículo activo ({profileTree.units.length})
                </h3>
                <div className="divide-y divide-slate-100 rounded-2xl border border-slate-200 overflow-hidden">
                  {profileTree.units.map((unit) => {
                    const isOpen = Boolean(expandedUnitIds[unit.id]);
                    return (
                      <div key={unit.id} className="bg-white">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedUnitIds((prev) => ({
                              ...prev,
                              [unit.id]: !prev[unit.id],
                            }))
                          }
                          className="w-full px-4 py-3 flex items-center justify-between gap-2 text-left hover:bg-slate-50 transition-colors cursor-pointer"
                        >
                          <div className="flex items-center gap-2 min-w-0">
                            {isOpen ? (
                              <ChevronDown className="w-4 h-4 text-slate-400 flex-shrink-0" />
                            ) : (
                              <ChevronRight className="w-4 h-4 text-slate-400 flex-shrink-0" />
                            )}
                            <span className="font-mono text-[11px] font-bold text-[#0d3471] bg-[#0d3471]/10 px-2 py-0.5 rounded">
                              {unit.code}
                            </span>
                            <span className="text-xs font-bold text-slate-800 truncate">
                              {unit.title}
                            </span>
                          </div>
                          <span className="text-[11px] text-slate-500 flex-shrink-0">
                            T{unit.term} · {unit.unit_type} ·{' '}
                            {unit.items.length} ítems
                          </span>
                        </button>
                        {isOpen && (
                          <div className="px-4 pb-3 pt-1 bg-slate-50/70 space-y-1.5">
                            {unit.items.map((item) => (
                              <div
                                key={item.id}
                                className="flex items-center justify-between gap-2 px-3 py-1.5 rounded-lg bg-white border border-slate-200/80 text-xs"
                              >
                                <div className="flex items-center gap-2 min-w-0">
                                  <span className="font-mono text-[10px] font-bold text-slate-500">
                                    {item.code}
                                  </span>
                                  <span className="text-slate-800 font-medium truncate">
                                    {item.title}
                                  </span>
                                </div>
                                <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded bg-slate-100 text-slate-600 flex-shrink-0">
                                  {item.item_type}
                                </span>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </section>

      {/* Course Ingestion Jobs History (Admin & Teacher) */}
      {canManageCurriculum && (
        <section className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-6 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900">
              Cargas de archivos e importaciones de este curso ({jobs.length})
            </h2>
            <button
              type="button"
              onClick={() => void loadWorkspace()}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 cursor-pointer"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Actualizar
            </button>
          </div>

          {jobs.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-4 text-xs text-slate-500 flex items-center gap-2.5">
              <Clock className="w-4 h-4 text-slate-400 flex-shrink-0" />
              Aún no se han cargado documentos con IA para este curso. Usa el
              botón superior para subir booklets o planificaciones y revisar el
              borrador aquí mismo.
            </div>
          ) : (
            <div className="rounded-xl border border-slate-200 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
                    <tr>
                      <th className="px-4 py-2.5 font-bold">Perfil</th>
                      <th className="px-4 py-2.5 font-bold">Estado</th>
                      <th className="px-4 py-2.5 font-bold">Documentos</th>
                      <th className="px-4 py-2.5 font-bold">Fecha</th>
                      <th className="px-4 py-2.5 font-bold text-right">
                        Acción
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {jobs.map((job) => {
                      const badge = STATUS_BADGES[job.status];
                      return (
                        <tr key={job.id} className="hover:bg-slate-50/70">
                          <td className="px-4 py-2.5">
                            <span className="font-mono font-bold text-slate-900">
                              {job.target_profile_code}
                            </span>
                            <span className="ml-2 text-[10px] uppercase font-semibold text-slate-500">
                              {job.mode === 'update'
                                ? 'actualización'
                                : 'nuevo'}
                            </span>
                          </td>
                          <td className="px-4 py-2.5">
                            <span
                              className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badge.className}`}
                            >
                              {job.status === 'published' && (
                                <CheckCircle2 className="w-3 h-3" />
                              )}
                              {badge.label}
                            </span>
                          </td>
                          <td className="px-4 py-2.5 text-slate-600">
                            {job.source_files_meta.length} archivo(s)
                          </td>
                          <td className="px-4 py-2.5 text-slate-500">
                            {new Date(job.created_at).toLocaleString('es-ES')}
                          </td>
                          <td className="px-4 py-2.5 text-right">
                            <button
                              type="button"
                              onClick={() => void handleOpenJob(job.id)}
                              className="px-3 py-1.5 rounded-lg text-xs font-bold text-[#0d3471] bg-[#0d3471]/10 hover:bg-[#0d3471]/15 cursor-pointer"
                            >
                              {job.status === 'ready_for_review'
                                ? 'Revisar borrador'
                                : job.status === 'queued' ||
                                    job.status === 'processing'
                                  ? 'Ver progreso'
                                  : 'Ver detalle'}
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Teachers & Students Summary */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-5 space-y-3">
          <div className="flex items-center justify-between pb-2.5 border-b border-slate-100">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <GraduationCap className="w-4 h-4 text-[#0d3471]" />
              Docentes asignados ({course.teachers.length})
            </h3>
            {isAdmin && (
              <button
                type="button"
                onClick={() => setMembersModalOpen(true)}
                className="text-xs font-bold text-[#0d3471] hover:underline cursor-pointer"
              >
                Gestionar
              </button>
            )}
          </div>
          {course.teachers.length === 0 ? (
            <p className="text-xs text-slate-400 py-3">
              No hay docentes asignados a este curso.
            </p>
          ) : (
            <div className="space-y-2">
              {course.teachers.map((teacher) => (
                <div
                  key={teacher.id}
                  className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between"
                >
                  <div>
                    <p className="text-xs font-bold text-slate-800">
                      {teacher.full_name}
                    </p>
                    {teacher.email && (
                      <p className="text-[11px] text-slate-500">
                        {teacher.email}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-2xl border border-slate-200/90 shadow-card p-5 space-y-3">
          <div className="flex items-center justify-between pb-2.5 border-b border-slate-100">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Users className="w-4 h-4 text-sky-600" />
              Alumnos matriculados ({course.student_count})
            </h3>
            {isAdmin && (
              <button
                type="button"
                onClick={() => setMembersModalOpen(true)}
                className="text-xs font-bold text-[#0d3471] hover:underline cursor-pointer"
              >
                Gestionar
              </button>
            )}
          </div>
          {course.students.length === 0 ? (
            <p className="text-xs text-slate-400 py-3">
              No hay alumnos matriculados todavía.
            </p>
          ) : (
            <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
              {course.students.map((student) => (
                <div
                  key={student.id}
                  className="px-3 py-2 rounded-xl bg-slate-50 border border-slate-100 flex items-center justify-between gap-2"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-slate-800 truncate">
                      {student.full_name}
                    </p>
                    <p className="text-[11px] text-slate-500 truncate">
                      {student.student_access_code
                        ? `Código: ${student.student_access_code}`
                        : student.email || 'Sin correo'}
                    </p>
                  </div>
                  {student.status === 'pre_enrolled' && (
                    <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded bg-amber-50 text-amber-800 border border-amber-200">
                      Pre-matrícula
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Modals */}
      {canManageCurriculum && (
        <>
          <CurriculumUploadModal
            isOpen={uploadModalOpen}
            existingProfile={uploadTargetProfile}
            courseContext={courseContext}
            onClose={() => setUploadModalOpen(false)}
            onJobCreated={handleJobCreated}
          />

          <CurriculumJsonImportModal
            isOpen={jsonModalOpen}
            courseContext={courseContext}
            onClose={() => setJsonModalOpen(false)}
            onImported={() => {
              showToast(
                'success',
                'Currículo JSON importado y vinculado',
                `El currículo quedó importado y asignado al curso "${course.name}".`,
              );
              void loadWorkspace();
            }}
          />
        </>
      )}

      {isAdmin && (
        <CourseMembersModal
          isOpen={membersModalOpen}
          onClose={() => setMembersModalOpen(false)}
          course={course}
          onUpdated={(updated) => setCourse(updated)}
        />
      )}
    </div>
  );
};
