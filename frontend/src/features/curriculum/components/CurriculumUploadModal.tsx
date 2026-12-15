import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  FileText,
  Lock,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import type { CurriculumProfileSummary } from '../../homework/types/homework';
import { curriculumAdminApi } from '../api/curriculumAdminApi';
import {
  ALL_ARCHETYPES,
  DOC_ROLE_OPTIONS,
  type AllowedArchetype,
  type CurriculumDocumentRole,
  type CurriculumIngestionJobDetail,
} from '../types/curriculumIngest';

const ALLOWED_EXTS = ['.pdf', '.docx', '.txt', '.md'];
const MAX_FILE_BYTES = 15 * 1024 * 1024;
const MAX_TOTAL_BYTES = 40 * 1024 * 1024;
const MAX_FILES = 10;

interface StagedFile {
  id: string;
  file: File;
  docRole: CurriculumDocumentRole;
}

function guessDocRole(filename: string): CurriculumDocumentRole {
  const lower = filename.toLowerCase();
  if (lower.includes('bridging') || /\bbm\s*\d+\b/.test(lower)) return 'bridging';
  if (lower.includes('phonics') || lower.includes('jolly')) return 'phonics';
  if (
    lower.includes('teacher') ||
    lower.includes('guide') ||
    lower.includes('guia') ||
    lower.includes('plan') ||
    lower.endsWith('.docx')
  ) {
    return 'teacher_guide';
  }
  if (lower.includes('syllabus') || lower.includes('programacion')) return 'syllabus';
  if (lower.includes('booklet') || lower.endsWith('.pdf')) return 'booklet';
  return 'other';
}

function formatBytes(bytes: number): string {
  if (bytes >= 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${bytes} B`;
}

export interface CourseCurriculumContext {
  id: string;
  code: string;
  name: string;
  level: string;
}

function suggestProfileCodeFromCourse(courseCode: string): string {
  const cleaned = courseCode
    .trim()
    .toUpperCase()
    .replace(/[^A-Z0-9_-]+/g, '_')
    .replace(/^[^A-Z0-9]+/, '')
    .slice(0, 48);
  return cleaned.length >= 3 ? cleaned : `${cleaned || 'COURSE'}_CURR`;
}

interface CurriculumUploadModalProps {
  isOpen: boolean;
  existingProfile?: CurriculumProfileSummary | null;
  courseContext?: CourseCurriculumContext | null;
  onClose: () => void;
  onJobCreated: (job: CurriculumIngestionJobDetail) => void;
}

export const CurriculumUploadModal: React.FC<CurriculumUploadModalProps> = ({
  isOpen,
  existingProfile,
  courseContext,
  onClose,
  onJobCreated,
}) => {
  const isUpdateMode = Boolean(existingProfile);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [stagedFiles, setStagedFiles] = useState<StagedFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [ageMin, setAgeMin] = useState(8);
  const [ageMax, setAgeMax] = useState(9);
  const [cefrLevel, setCefrLevel] = useState('A1');
  const [sessionMinutes, setSessionMinutes] = useState(10);
  const [dailyExercises, setDailyExercises] = useState(7);
  const [fridayExercises, setFridayExercises] = useState(10);
  const [archetypes, setArchetypes] = useState<AllowedArchetype[]>([
    'multiple_choice',
    'dialogue_response',
    'fill_blank_bank',
    'word_unscramble',
    'bucket_sort',
    'short_text_cloze',
  ]);
  const [toneGuidelines, setToneGuidelines] = useState(
    'British English only. Warm, encouraging, age-appropriate tone.',
  );
  const [additionalInstructions, setAdditionalInstructions] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setStagedFiles([]);
    setError(null);
    setAdditionalInstructions('');
    if (existingProfile) {
      setCode(existingProfile.code);
      setName(existingProfile.name);
      setAgeMin(existingProfile.age_min);
      setAgeMax(existingProfile.age_max);
      setCefrLevel(existingProfile.cefr_level);
      setSessionMinutes(existingProfile.session_minutes_target);
      setDailyExercises(existingProfile.exercises_per_daily_pack);
      setFridayExercises(existingProfile.exercises_per_friday_quiz);
      setArchetypes(
        (existingProfile.allowed_archetypes as AllowedArchetype[]) || [
          'multiple_choice',
        ],
      );
      setToneGuidelines(existingProfile.tone_guidelines || '');
    } else if (courseContext) {
      setCode(suggestProfileCodeFromCourse(courseContext.code));
      setName(courseContext.name);
      setAgeMin(7);
      setAgeMax(10);
      setCefrLevel(courseContext.level || 'A1');
      setSessionMinutes(10);
      setDailyExercises(7);
      setFridayExercises(10);
      setArchetypes([
        'multiple_choice',
        'dialogue_response',
        'fill_blank_bank',
        'word_unscramble',
        'bucket_sort',
        'short_text_cloze',
      ]);
      setToneGuidelines(
        'British English only. Warm, encouraging, age-appropriate tone.',
      );
    } else {
      setCode('');
      setName('');
      setAgeMin(7);
      setAgeMax(8);
      setCefrLevel('Pre-A1');
      setSessionMinutes(10);
      setDailyExercises(7);
      setFridayExercises(10);
      setArchetypes([
        'multiple_choice',
        'dialogue_response',
        'fill_blank_bank',
        'word_unscramble',
        'bucket_sort',
        'short_text_cloze',
      ]);
      setToneGuidelines(
        'British English only. Warm, encouraging, age-appropriate tone.',
      );
    }
  }, [isOpen, existingProfile, courseContext]);

  if (!isOpen) return null;

  const addFiles = (incoming: FileList | File[]) => {
    setError(null);
    const list = Array.from(incoming);
    const next = [...stagedFiles];
    let totalBytes = next.reduce((acc, s) => acc + s.file.size, 0);

    for (const file of list) {
      const lower = file.name.toLowerCase();
      const validExt = ALLOWED_EXTS.some((ext) => lower.endsWith(ext));
      if (!validExt) {
        setError(
          `Formato no permitido en "${file.name}". Usa PDF, DOCX, TXT o MD.`,
        );
        continue;
      }
      if (file.size === 0) {
        setError(`El archivo "${file.name}" está vacío.`);
        continue;
      }
      if (file.size > MAX_FILE_BYTES) {
        setError(
          `"${file.name}" (${formatBytes(file.size)}) supera el límite de 15 MB por archivo.`,
        );
        continue;
      }
      if (next.length >= MAX_FILES) {
        setError(`Máximo ${MAX_FILES} archivos por solicitud.`);
        break;
      }
      if (totalBytes + file.size > MAX_TOTAL_BYTES) {
        setError('El tamaño conjunto supera el máximo de 40 MB por solicitud.');
        break;
      }
      totalBytes += file.size;
      next.push({
        id: `${file.name}-${file.size}-${Date.now()}-${Math.random()}`,
        file,
        docRole: guessDocRole(file.name),
      });
    }
    setStagedFiles(next);
  };

  const toggleArchetype = (id: AllowedArchetype) => {
    setArchetypes((prev) =>
      prev.includes(id)
        ? prev.length > 1
          ? prev.filter((a) => a !== id)
          : prev
        : [...prev, id],
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const normalizedCode = code.trim().toUpperCase();
    if (!/^[A-Z0-9][A-Z0-9_-]{2,49}$/.test(normalizedCode)) {
      setError(
        'El código debe tener al menos 3 caracteres en mayúsculas, números, guiones o guion bajo (ej. GET_2).',
      );
      return;
    }
    if (name.trim().length < 2) {
      setError('Indica un nombre descriptivo para el nivel curricular.');
      return;
    }
    if (ageMax < ageMin) {
      setError('La edad máxima debe ser mayor o igual que la edad mínima.');
      return;
    }
    if (stagedFiles.length === 0) {
      setError('Adjunta al menos 1 documento (PDF, DOCX, TXT o MD).');
      return;
    }

    setIsSubmitting(true);
    try {
      const job = await curriculumAdminApi.createIngestionJob({
        files: stagedFiles.map((s) => ({ file: s.file, docRole: s.docRole })),
        profileMetadata: {
          code: normalizedCode,
          name: name.trim(),
          age_min: Number(ageMin),
          age_max: Number(ageMax),
          cefr_level: cefrLevel.trim(),
          session_minutes_target: Number(sessionMinutes),
          exercises_per_daily_pack: Number(dailyExercises),
          exercises_per_friday_quiz: Number(fridayExercises),
          allowed_archetypes: archetypes,
          band_defaults: existingProfile?.band_defaults ?? {},
          tone_guidelines: toneGuidelines.trim(),
        },
        mode: isUpdateMode ? 'update' : 'create',
        additionalInstructions,
        courseId: courseContext?.id ?? null,
      });
      onJobCreated(job);
      onClose();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'No se pudo iniciar la carga curricular con IA.',
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const totalBytes = stagedFiles.reduce((acc, s) => acc + s.file.size, 0);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs"
        onClick={onClose}
      />
      <div className="relative z-10 w-full max-w-3xl max-h-[90vh] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 bg-[#061734] text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-white/15 flex items-center justify-center">
              <Sparkles className="w-5 h-5 text-sky-300" />
            </div>
            <div>
              <h2 className="text-base font-bold leading-tight">
                {isUpdateMode
                  ? `Actualizar currículo ${existingProfile?.code} con nuevos materiales`
                  : 'Cargar Booklet / Planificación con IA'}
              </h2>
              <p className="text-[11px] text-sky-200">
                Retención cero: los archivos se anonimizan (ZDR) y se eliminan al
                terminar la extracción.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10 cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="overflow-y-auto p-6 space-y-6">
          {courseContext && (
            <div className="rounded-xl border border-sky-200 bg-sky-50 px-4 py-3 text-xs text-sky-900">
              <strong className="font-bold">Vinculación automática al curso:</strong>{' '}
              al revisar y publicar este borrador, el perfil curricular se asignará
              automáticamente a{' '}
              <span className="font-bold">{courseContext.name}</span> (
              <span className="font-mono">{courseContext.code}</span>).
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* Drag & drop area */}
          <div>
            <div className="flex items-center justify-between mb-2">
              <label className="text-xs font-bold uppercase tracking-wider text-slate-700">
                1. Documentos fuente (.pdf, .docx, .txt, .md)
              </label>
              <span className="text-[11px] text-slate-500">
                {stagedFiles.length}/{MAX_FILES} archivos · {formatBytes(totalBytes)} / 40 MB
              </span>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                if (e.dataTransfer.files) addFiles(e.dataTransfer.files);
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`rounded-2xl border-2 border-dashed p-6 text-center transition-all cursor-pointer ${
                isDragging
                  ? 'border-[#0d3471] bg-sky-50'
                  : 'border-slate-300 hover:border-[#0d3471]/60 bg-slate-50/70'
              }`}
            >
              <UploadCloud className="w-8 h-8 text-[#0d3471] mx-auto mb-2" />
              <p className="text-xs font-semibold text-slate-800">
                Arrastra aquí los booklets, módulos bridging o guías docentes
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                o haz clic para seleccionar (máx. 15 MB por archivo · PDF digital,
                DOCX, TXT o MD)
              </p>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.md"
                className="hidden"
                onChange={(e) => {
                  if (e.target.files) addFiles(e.target.files);
                  e.target.value = '';
                }}
              />
            </div>

            {stagedFiles.length > 0 && (
              <div className="mt-3 space-y-2">
                {stagedFiles.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-center justify-between gap-3 px-3 py-2 rounded-xl border border-slate-200 bg-white"
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <FileText className="w-4 h-4 text-[#0d3471] flex-shrink-0" />
                      <div className="min-w-0">
                        <p className="text-xs font-semibold text-slate-800 truncate">
                          {item.file.name}
                        </p>
                        <p className="text-[10px] text-slate-500">
                          {formatBytes(item.file.size)}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 flex-shrink-0">
                      <select
                        value={item.docRole}
                        onChange={(e) => {
                          const val = e.target.value as CurriculumDocumentRole;
                          setStagedFiles((prev) =>
                            prev.map((f) =>
                              f.id === item.id ? { ...f, docRole: val } : f,
                            ),
                          );
                        }}
                        className="text-xs rounded-lg border border-slate-300 px-2 py-1 bg-slate-50 font-medium text-slate-700"
                      >
                        {DOC_ROLE_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={() =>
                          setStagedFiles((prev) =>
                            prev.filter((f) => f.id !== item.id),
                          )
                        }
                        className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 cursor-pointer"
                        title="Quitar archivo"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Profile Metadata */}
          <div className="space-y-4">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700">
              2. Metadatos del perfil curricular
            </h3>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Código del perfil *
                </label>
                <div className="relative">
                  <input
                    type="text"
                    required
                    disabled={isUpdateMode}
                    value={code}
                    onChange={(e) => setCode(e.target.value.toUpperCase())}
                    placeholder="Ej. GET_2"
                    className={`w-full rounded-xl border px-3 py-2 text-xs font-mono font-bold ${
                      isUpdateMode
                        ? 'bg-slate-100 border-slate-200 text-slate-600 cursor-not-allowed pr-9'
                        : 'border-slate-300 text-slate-900 focus:border-[#0d3471] focus:outline-none'
                    }`}
                  />
                  {isUpdateMode && (
                    <Lock className="w-3.5 h-3.5 text-slate-400 absolute right-3 top-2.5" />
                  )}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Nivel CEFR / Cambridge *
                </label>
                <input
                  type="text"
                  required
                  value={cefrLevel}
                  onChange={(e) => setCefrLevel(e.target.value)}
                  placeholder="Ej. Pre-A1, A1, A2"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-[#0d3471] focus:outline-none"
                />
              </div>

              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Nombre completo del nivel *
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Ej. GET 2 (Team Up Now 2 + Pre-A1 Starters)"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-[#0d3471] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Edad mínima
                </label>
                <input
                  type="number"
                  min={3}
                  max={99}
                  value={ageMin}
                  onChange={(e) => setAgeMin(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Edad máxima
                </label>
                <input
                  type="number"
                  min={3}
                  max={99}
                  value={ageMax}
                  onChange={(e) => setAgeMax(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                />
              </div>

              <div className="sm:col-span-2 grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Minutos / sesión
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={60}
                    value={sessionMinutes}
                    onChange={(e) => setSessionMinutes(Number(e.target.value))}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Ejercicios diarios
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={15}
                    value={dailyExercises}
                    onChange={(e) => setDailyExercises(Number(e.target.value))}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Ejercicios viernes
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={15}
                    value={fridayExercises}
                    onChange={(e) => setFridayExercises(Number(e.target.value))}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                  />
                </div>
              </div>
            </div>

            {/* Archetypes */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-2">
                Arquetipos cerrados permitidos (sin chat libre)
              </label>
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
                {ALL_ARCHETYPES.map((arch) => {
                  const checked = archetypes.includes(arch.id);
                  return (
                    <label
                      key={arch.id}
                      className={`flex items-center gap-2 px-3 py-2 rounded-xl border text-xs cursor-pointer transition-colors ${
                        checked
                          ? 'bg-[#0d3471]/5 border-[#0d3471]/40 text-[#0d3471] font-semibold'
                          : 'bg-white border-slate-200 text-slate-600'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleArchetype(arch.id)}
                        className="rounded accent-[#0d3471]"
                      />
                      <span className="truncate">{arch.label}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            {/* Tone & Additional instructions */}
            <div className="grid grid-cols-1 gap-3">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Guía de tono (inglés británico y edad)
                </label>
                <input
                  type="text"
                  value={toneGuidelines}
                  onChange={(e) => setToneGuidelines(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Instrucciones adicionales para la IA (opcional)
                </label>
                <textarea
                  rows={2}
                  value={additionalInstructions}
                  onChange={(e) => setAdditionalInstructions(e.target.value)}
                  placeholder="Ej. Agrupa el vocabulario por trimestre y vincula cada Bridging Module con su unidad del booklet."
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs text-slate-900 resize-none"
                />
              </div>
            </div>
          </div>

          {/* Footer actions */}
          <div className="pt-4 border-t border-slate-200 flex items-center justify-end gap-3">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isSubmitting || stagedFiles.length === 0}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] disabled:opacity-50 disabled:cursor-not-allowed shadow-sm cursor-pointer"
            >
              <Sparkles className="w-4 h-4" />
              {isSubmitting
                ? 'Enviando documentos...'
                : isUpdateMode
                  ? 'Procesar actualización con IA'
                  : 'Analizar y generar borrador con IA'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
