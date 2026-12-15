import React, { useEffect, useState } from 'react';
import { FolderKanban, Sparkles } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Modal } from '../../components/ui/Modal';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import type { CurriculumProfileSummary } from '../homework/types/homework';
import {
  adminApi,
  type AdminUser,
  type CourseSummary,
} from '../../services/adminApi';
import type { CEFRLevel } from '../../types';

type CurriculumSetupMode = 'existing' | 'upload_inside_course';

interface CourseModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSaved: (created: CourseSummary, openCourseWorkspace: boolean) => void;
}

export const CourseModal: React.FC<CourseModalProps> = ({
  isOpen,
  onClose,
  onSaved,
}) => {
  const { showToast } = useToast();

  const [profiles, setProfiles] = useState<CurriculumProfileSummary[]>([]);
  const [teachers, setTeachers] = useState<AdminUser[]>([]);

  const [name, setName] = useState('');
  const [code, setCode] = useState('');
  const [level, setLevel] = useState<CEFRLevel>('A1');
  const [academicPeriod, setAcademicPeriod] = useState('2026-2027');
  const [setupMode, setSetupMode] = useState<CurriculumSetupMode>('existing');
  const [profileId, setProfileId] = useState('');
  const [teacherId, setTeacherId] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setFormError(null);
    setName('');
    setCode(`GET3-${Date.now().toString().slice(-4)}`);
    setLevel('A1');
    setAcademicPeriod('2026-2027');

    void (async () => {
      try {
        const [loadedProfiles, loadedTeachers] = await Promise.all([
          adminApi.listCurriculumProfiles(),
          adminApi.listUsers({ role: 'teacher' }),
        ]);
        setProfiles(loadedProfiles);
        setTeachers(loadedTeachers.filter((t) => t.is_active));
        if (loadedProfiles.length > 0) {
          setSetupMode('existing');
          setProfileId(loadedProfiles[0].id);
        } else {
          setSetupMode('upload_inside_course');
          setProfileId('');
        }
        setTeacherId(loadedTeachers[0]?.id ?? '');
      } catch {
        setProfiles([]);
        setTeachers([]);
        setSetupMode('upload_inside_course');
      }
    })();
  }, [isOpen]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setIsSubmitting(true);
    try {
      const openInsideCourse = setupMode === 'upload_inside_course';
      const created = await adminApi.createCourse({
        name: name.trim(),
        code: code.trim(),
        level,
        academic_period: academicPeriod.trim(),
        curriculum_profile_id: openInsideCourse ? null : profileId || null,
        teacher_ids: teacherId ? [teacherId] : [],
      });
      showToast(
        'success',
        'Curso creado',
        openInsideCourse
          ? `El curso "${created.name}" se creó. Ya puedes cargar su planificación o booklets desde aquí.`
          : `El curso "${created.name}" se creó correctamente.`,
      );
      onSaved(created, openInsideCourse);
      onClose();
    } catch (err) {
      setFormError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo crear el curso.',
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Crear nuevo curso"
      subtitle="Asigna un perfil curricular existente o crea el curso primero para cargar sus booklets y planificación desde dentro."
      maxWidth="lg"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        {formError && (
          <div
            role="alert"
            className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800"
          >
            {formError}
          </div>
        )}

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Nombre del curso
          </label>
          <input
            type="text"
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Ej. GET 3 Miércoles 17:40"
            className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Código del curso
            </label>
            <input
              type="text"
              required
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="Ej. GET3-WED-1740"
              className="w-full px-3 py-2 text-xs font-mono rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Nivel CEFR
            </label>
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value as CEFRLevel)}
              className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
            >
              <option value="A1">A1</option>
              <option value="A2">A2</option>
              <option value="B1">B1</option>
              <option value="B2">B2</option>
              <option value="C1">C1</option>
              <option value="C2">C2</option>
            </select>
          </div>
        </div>

        <div className="space-y-3">
          <label className="block text-xs font-semibold text-slate-700">
            Currículo del curso (Deberes IA)
          </label>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setSetupMode('existing')}
              className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                setupMode === 'existing'
                  ? 'border-[#0d3471] bg-[#0d3471]/5 ring-1 ring-[#0d3471]/25'
                  : 'border-slate-200 bg-white hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <FolderKanban className="w-4 h-4 text-[#0d3471]" />
                Usar perfil existente
              </div>
              <p className="text-[11px] text-slate-500 mt-1">
                Vincula un perfil ya disponible en el catálogo (o déjalo sin asignar).
              </p>
            </button>
            <button
              type="button"
              onClick={() => setSetupMode('upload_inside_course')}
              className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                setupMode === 'upload_inside_course'
                  ? 'border-[#0d3471] bg-[#0d3471]/5 ring-1 ring-[#0d3471]/25'
                  : 'border-slate-200 bg-white hover:bg-slate-50'
              }`}
            >
              <div className="flex items-center gap-2 text-xs font-bold text-slate-900">
                <Sparkles className="w-4 h-4 text-[#0d3471]" />
                Cargar archivos desde el curso
              </div>
              <p className="text-[11px] text-slate-500 mt-1">
                Crea el curso y ábrelo para subir booklets, planificación o JSON.
              </p>
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {setupMode === 'existing' ? (
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Perfil curricular (Deberes IA)
                </label>
                <select
                  value={profileId}
                  onChange={(e) => setProfileId(e.target.value)}
                  className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
                >
                  <option value="">Sin perfil curricular</option>
                  {profiles.map((profile) => (
                    <option key={profile.id} value={profile.id}>
                      {profile.code} — {profile.name}
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <div className="rounded-xl bg-sky-50 border border-sky-200 px-3 py-2 text-[11px] text-sky-900 flex items-center">
                Al pulsar crear, accederás directamente al curso para subir
                booklets, guías o JSON y vincular su currículo automáticamente.
              </div>
            )}

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                Periodo académico
              </label>
              <input
                type="text"
                required
                value={academicPeriod}
                onChange={(e) => setAcademicPeriod(e.target.value)}
                placeholder="2026-2027"
                className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
              />
            </div>
          </div>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">
            Docente principal (opcional)
          </label>
          <select
            value={teacherId}
            onChange={(e) => setTeacherId(e.target.value)}
            className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-[#0d3471] bg-slate-50 focus:bg-white"
          >
            <option value="">Asignar más adelante</option>
            {teachers.map((t) => (
              <option key={t.id} value={t.id}>
                {t.full_name} ({t.email})
              </option>
            ))}
          </select>
        </div>

        <div className="pt-4 border-t border-slate-100 flex items-center justify-end gap-2.5">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            Cancelar
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            isLoading={isSubmitting}
          >
            {setupMode === 'upload_inside_course'
              ? 'Crear y cargar archivos'
              : 'Crear curso'}
          </Button>
        </div>
      </form>
    </Modal>
  );
};
