import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Clock,
  Download,
  FileJson,
  FolderKanban,
  Pencil,
  RefreshCw,
  Sparkles,
  Upload,
} from 'lucide-react';
import { LoadingSpinner } from '../../../components/ui/LoadingSpinner';
import type { CurriculumProfileSummary } from '../../homework/types/homework';
import { curriculumAdminApi } from '../api/curriculumAdminApi';
import { CurriculumDraftEditor } from '../components/CurriculumDraftEditor';
import { CurriculumJsonImportModal } from '../components/CurriculumJsonImportModal';
import { CurriculumUploadModal } from '../components/CurriculumUploadModal';
import { IngestionProgressBanner } from '../components/IngestionProgressBanner';
import { PublishedCurriculumEditor } from '../components/PublishedCurriculumEditor';
import type {
  CurriculumIngestionJobDetail,
  CurriculumIngestionJobSummary,
  CurriculumIngestionStatus,
  CurriculumProfileEditorResponse,
} from '../types/curriculumIngest';

interface ProfileCardData {
  profile: CurriculumProfileSummary;
  unitsCount: number;
  itemsCount: number;
}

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

export const CurriculumManagementPage: React.FC = () => {
  const [profilesData, setProfilesData] = useState<ProfileCardData[]>([]);
  const [jobs, setJobs] = useState<CurriculumIngestionJobSummary[]>([]);
  const [activeJob, setActiveJob] =
    useState<CurriculumIngestionJobDetail | null>(null);
  const [editingProfile, setEditingProfile] =
    useState<CurriculumProfileEditorResponse | null>(null);
  const [loadingEditId, setLoadingEditId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [updatingProfile, setUpdatingProfile] =
    useState<CurriculumProfileSummary | null>(null);
  const [jsonModalOpen, setJsonModalOpen] = useState(false);
  const [exportingId, setExportingId] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const [profiles, recentJobs] = await Promise.all([
        curriculumAdminApi.listProfiles(),
        curriculumAdminApi.listIngestionJobs(20),
      ]);

      const enriched = await Promise.all(
        profiles.map(async (profile) => {
          try {
            const tree = await curriculumAdminApi.getProfileTree(profile.id);
            const unitsCount = tree.units.length;
            const itemsCount = tree.units.reduce(
              (acc, u) => acc + u.items.length,
              0,
            );
            return { profile, unitsCount, itemsCount };
          } catch {
            return { profile, unitsCount: 0, itemsCount: 0 };
          }
        }),
      );

      setProfilesData(enriched);
      setJobs(recentJobs);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No se pudieron cargar los currículos.',
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleExportProfile = async (profile: CurriculumProfileSummary) => {
    setExportingId(profile.id);
    setError(null);
    try {
      const seed = await curriculumAdminApi.exportProfileJson(profile.id);
      const blob = new Blob([JSON.stringify(seed, null, 2) + '\n'], {
        type: 'application/json',
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `${profile.code.toLowerCase()}_curriculum.json`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No se pudo exportar el currículo en JSON.',
      );
    } finally {
      setExportingId(null);
    }
  };

  const handleOpenManualEdit = async (profile: CurriculumProfileSummary) => {
    setLoadingEditId(profile.id);
    setError(null);
    try {
      const editorData = await curriculumAdminApi.getProfileForEdit(profile.id);
      setEditingProfile(editorData);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No se pudo abrir el editor manual del currículo.',
      );
    } finally {
      setLoadingEditId(null);
    }
  };

  const handleOpenJob = async (jobId: string) => {
    setError(null);
    try {
      const detail = await curriculumAdminApi.getIngestionJob(jobId);
      setActiveJob(detail);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No se pudo abrir el borrador de ingesta.',
      );
    }
  };

  const handleJobCreated = (job: CurriculumIngestionJobDetail) => {
    setActiveJob(job);
    void loadAll();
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

  // Manual Published Curriculum Editor view
  if (editingProfile) {
    return (
      <div className="max-w-6xl mx-auto space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => {
              setEditingProfile(null);
              void loadAll();
            }}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0d3471] hover:underline cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            Volver a Currículos y Booklets
          </button>
          <div className="text-xs text-slate-500">
            Edición manual de currículo publicado ·{' '}
            <span className="font-mono font-semibold text-slate-700">
              {editingProfile.seed_json.profile.code}
            </span>
          </div>
        </div>

        <PublishedCurriculumEditor
          editorData={editingProfile}
          onSaved={() => void loadAll()}
        />
      </div>
    );
  }

  // Active Draft / Progress view
  if (activeJob) {
    return (
      <div className="max-w-6xl mx-auto space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => {
              setActiveJob(null);
              void loadAll();
            }}
            className="inline-flex items-center gap-1.5 text-xs font-bold text-[#0d3471] hover:underline cursor-pointer"
          >
            <ArrowLeft className="w-4 h-4" />
            Volver a Currículos y Booklets
          </button>
          <div className="text-xs text-slate-500">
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
            setUpdatingProfile(null);
            setUploadModalOpen(true);
          }}
        />

        {activeJob.draft_json && (
          <CurriculumDraftEditor
            job={activeJob}
            onJobUpdated={handleJobUpdated}
            onPublished={() => void loadAll()}
          />
        )}
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      {/* Header */}
      <div className="rounded-2xl bg-gradient-to-r from-[#061734] via-[#0a2754] to-[#0d3471] text-white p-6 shadow-lg flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-full bg-white/10 text-sky-200 text-[11px] font-bold mb-2">
            <FolderKanban className="w-3.5 h-3.5" />
            Catálogo Curricular Multi-Nivel
          </div>
          <h1 className="text-xl font-extrabold tracking-tight">
            Currículos y Booklets
          </h1>
          <p className="text-xs text-sky-100/90 mt-1 max-w-2xl leading-relaxed">
            Transforma booklets PDF, módulos Bridging y guías docentes en currículos
            estructurados con IA (privacidad ZDR y revisión antes de publicar) o
            importa/exporta JSON sincronizado con Git.
          </p>
        </div>

        <div
          data-tour="curr-actions"
          className="flex flex-wrap items-center gap-2.5 flex-shrink-0"
        >
          <button
            type="button"
            onClick={() => setJsonModalOpen(true)}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-white/10 hover:bg-white/20 text-white border border-white/15 cursor-pointer"
          >
            <FileJson className="w-4 h-4" />
            Importar JSON
          </button>
          <button
            type="button"
            onClick={() => {
              setUpdatingProfile(null);
              setUploadModalOpen(true);
            }}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-xs font-bold bg-white text-[#061734] hover:bg-sky-50 shadow-md cursor-pointer"
          >
            <Sparkles className="w-4 h-4 text-[#0d3471]" />
            Cargar Booklet / Planificación con IA
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 font-medium">
          {error}
        </div>
      )}

      {isLoading ? (
        <div className="py-16 flex flex-col items-center justify-center gap-3 text-slate-500">
          <LoadingSpinner size="lg" />
          <p className="text-xs font-semibold">Cargando catálogo curricular...</p>
        </div>
      ) : (
        <>
          {/* Profiles Grid */}
          <section data-tour="curr-profiles" className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-slate-900">
                Perfiles curriculares activos ({profilesData.length})
              </h2>
              <button
                type="button"
                onClick={() => void loadAll()}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-800 cursor-pointer"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Actualizar
              </button>
            </div>

            {profilesData.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center space-y-2">
                <BookOpen className="w-8 h-8 text-slate-400 mx-auto" />
                <p className="text-sm font-bold text-slate-800">
                  Aún no hay perfiles curriculares cargados
                </p>
                <p className="text-xs text-slate-500">
                  Sube tu primer booklet PDF o importa un archivo JSON para empezar.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {profilesData.map(({ profile, unitsCount, itemsCount }) => (
                  <div
                    key={profile.id}
                    className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs hover:shadow-md transition-shadow flex flex-col justify-between gap-4"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span className="inline-flex items-center px-2.5 py-0.5 rounded-md font-mono text-xs font-bold bg-[#0d3471]/10 text-[#0d3471]">
                            {profile.code}
                          </span>
                          <h3 className="text-sm font-bold text-slate-900 mt-1.5">
                            {profile.name}
                          </h3>
                        </div>
                        <span className="px-2.5 py-1 rounded-full text-[11px] font-bold bg-sky-50 text-sky-800 border border-sky-200 flex-shrink-0">
                          {profile.cefr_level}
                        </span>
                      </div>

                      <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                        <div className="rounded-xl bg-slate-50 border border-slate-100 py-2">
                          <span className="text-[10px] uppercase font-bold text-slate-400 block">
                            Unidades
                          </span>
                          <strong className="text-sm text-slate-900">
                            {unitsCount}
                          </strong>
                        </div>
                        <div className="rounded-xl bg-slate-50 border border-slate-100 py-2">
                          <span className="text-[10px] uppercase font-bold text-slate-400 block">
                            Ítems
                          </span>
                          <strong className="text-sm text-slate-900">
                            {itemsCount}
                          </strong>
                        </div>
                        <div className="rounded-xl bg-slate-50 border border-slate-100 py-2">
                          <span className="text-[10px] uppercase font-bold text-slate-400 block">
                            Edad
                          </span>
                          <strong className="text-sm text-slate-900">
                            {profile.age_min}–{profile.age_max} años
                          </strong>
                        </div>
                      </div>
                    </div>

                    <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        disabled={loadingEditId === profile.id}
                        onClick={() => void handleOpenManualEdit(profile)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] cursor-pointer"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                        {loadingEditId === profile.id
                          ? 'Abriendo...'
                          : 'Editar a mano'}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setUpdatingProfile(profile);
                          setUploadModalOpen(true);
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-[#0d3471]/10 text-[#0d3471] hover:bg-[#0d3471]/15 cursor-pointer"
                      >
                        <Upload className="w-3.5 h-3.5" />
                        Actualizar con archivos (IA)
                      </button>
                      <button
                        type="button"
                        disabled={exportingId === profile.id}
                        onClick={() => void handleExportProfile(profile)}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold border border-slate-300 text-slate-700 hover:bg-slate-50 cursor-pointer"
                      >
                        <Download className="w-3.5 h-3.5" />
                        {exportingId === profile.id
                          ? 'Exportando...'
                          : 'Exportar JSON'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Recent Ingestion Jobs */}
          <section data-tour="curr-jobs" className="space-y-3">
            <h2 className="text-sm font-bold text-slate-900">
              Importaciones recientes ({jobs.length})
            </h2>

            {jobs.length === 0 ? (
              <div className="rounded-2xl border border-slate-200 bg-white p-6 text-xs text-slate-500 flex items-center gap-2.5">
                <Clock className="w-4 h-4 text-slate-400" />
                No hay importaciones con IA registradas todavía. Cuando subas
                documentos aparecerán aquí para retomar la revisión en cualquier
                momento.
              </div>
            ) : (
              <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500 border-b border-slate-200">
                      <tr>
                        <th className="px-4 py-3 font-bold">Perfil</th>
                        <th className="px-4 py-3 font-bold">Estado</th>
                        <th className="px-4 py-3 font-bold">Documentos</th>
                        <th className="px-4 py-3 font-bold">Autor / Fecha</th>
                        <th className="px-4 py-3 font-bold text-right">Acción</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {jobs.map((job) => {
                        const badge = STATUS_BADGES[job.status];
                        return (
                          <tr key={job.id} className="hover:bg-slate-50/70">
                            <td className="px-4 py-3">
                              <span className="font-mono font-bold text-slate-900">
                                {job.target_profile_code}
                              </span>
                              <span className="ml-2 text-[10px] uppercase font-semibold text-slate-500">
                                {job.mode === 'update' ? 'actualización' : 'nuevo'}
                              </span>
                            </td>
                            <td className="px-4 py-3">
                              <span
                                className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${badge.className}`}
                              >
                                {job.status === 'published' && (
                                  <CheckCircle2 className="w-3 h-3" />
                                )}
                                {badge.label}
                              </span>
                              {job.warnings_count > 0 && (
                                <span className="ml-1.5 text-[10px] font-semibold text-amber-700">
                                  ({job.warnings_count} avisos)
                                </span>
                              )}
                            </td>
                            <td className="px-4 py-3 text-slate-600">
                              {job.source_files_meta.length} archivo(s)
                            </td>
                            <td className="px-4 py-3 text-slate-500">
                              <div>{job.created_by_name || 'Dirección'}</div>
                              <div className="text-[10px]">
                                {new Date(job.created_at).toLocaleString('es-ES')}
                              </div>
                            </td>
                            <td className="px-4 py-3 text-right">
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
        </>
      )}

      {/* Modals */}
      <CurriculumUploadModal
        isOpen={uploadModalOpen}
        existingProfile={updatingProfile}
        onClose={() => setUploadModalOpen(false)}
        onJobCreated={handleJobCreated}
      />

      <CurriculumJsonImportModal
        isOpen={jsonModalOpen}
        onClose={() => setJsonModalOpen(false)}
        onImported={() => void loadAll()}
      />
    </div>
  );
};
