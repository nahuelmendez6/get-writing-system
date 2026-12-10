import React, { useEffect, useMemo, useState } from 'react';
import { Loader2, Search, Send, Target } from 'lucide-react';
import { Button } from '../../../../components/ui/Button';
import { Modal } from '../../../../components/ui/Modal';
import {
  getStoredAccessToken,
  HomeworkApiError,
  HttpHomeworkApiClient,
  resolveApiBaseUrl,
} from '../../api/homeworkApi';
import type {
  HomeworkMonitoringApiClient,
  ReinforcementPackSummary,
} from '../../api/monitoringApi';
import type { CurriculumProfileTree } from '../../types/homework';

interface SendReinforcementModalProps {
  isOpen: boolean;
  onClose: () => void;
  courseId: string;
  curriculumProfileId: string | null;
  studentId: string;
  studentName: string;
  preselectedItemId?: string | null;
  monitoringClient: HomeworkMonitoringApiClient;
  onSent?: (pack: ReinforcementPackSummary) => void;
}

export const SendReinforcementModal: React.FC<SendReinforcementModalProps> = ({
  isOpen,
  onClose,
  courseId,
  curriculumProfileId,
  studentId,
  studentName,
  preselectedItemId = null,
  monitoringClient,
  onSent,
}) => {
  const homeworkClient = useMemo(
    () =>
      new HttpHomeworkApiClient({
        baseUrl: resolveApiBaseUrl(),
        getToken: getStoredAccessToken,
      }),
    [],
  );

  const [tree, setTree] = useState<CurriculumProfileTree | null>(null);
  const [loadingTree, setLoadingTree] = useState(false);
  const [search, setSearch] = useState('');
  const [selectedItemIds, setSelectedItemIds] = useState<string[]>([]);
  const [exerciseCount, setExerciseCount] = useState(3);
  const [teacherNote, setTeacherNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setError(null);
    setSearch('');
    setExerciseCount(3);
    setTeacherNote('');
    setSelectedItemIds(preselectedItemId ? [preselectedItemId] : []);

    let cancelled = false;
    setLoadingTree(true);
    void (async () => {
      try {
        let profileId = curriculumProfileId;
        if (!profileId) {
          const profiles = await homeworkClient.listProfiles();
          profileId = profiles[0]?.id ?? null;
        }
        if (!profileId) {
          if (!cancelled) setTree(null);
          return;
        }
        const loaded = await homeworkClient.getProfileTree(profileId, courseId);
        if (!cancelled) setTree(loaded);
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof HomeworkApiError
              ? err.message
              : 'No se pudo cargar el temario del curso.',
          );
        }
      } finally {
        if (!cancelled) setLoadingTree(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [isOpen, courseId, curriculumProfileId, preselectedItemId, homeworkClient]);

  const flatItems = useMemo(() => {
    if (!tree) return [];
    const q = search.trim().toLowerCase();
    return tree.units.flatMap((u) =>
      u.items
        .filter(
          (it) =>
            !q ||
            it.title.toLowerCase().includes(q) ||
            it.code.toLowerCase().includes(q) ||
            u.title.toLowerCase().includes(q),
        )
        .map((it) => ({ ...it, unitTitle: u.title })),
    );
  }, [tree, search]);

  const toggleItem = (id: string) => {
    setSelectedItemIds((prev) => {
      if (prev.includes(id)) return prev.filter((x) => x !== id);
      if (prev.length >= 5) return prev;
      return [...prev, id];
    });
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!monitoringClient.createStudentReinforcement) return;
    if (selectedItemIds.length === 0) {
      setError('Selecciona al menos 1 contenido para reforzar.');
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const created = await monitoringClient.createStudentReinforcement(
        courseId,
        studentId,
        {
          curriculum_item_ids: selectedItemIds,
          exercise_count: exerciseCount,
          teacher_note: teacherNote.trim() || null,
        },
      );
      onSent?.(created);
      onClose();
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo generar el pack de refuerzo.',
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`Enviar refuerzo individual · ${studentName}`}
      subtitle="Genera ejercicios específicos adaptados a la banda privada del estudiante."
      maxWidth="lg"
    >
      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
        {error && (
          <div
            role="alert"
            className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800"
          >
            {error}
          </div>
        )}

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-xs font-semibold text-slate-700">
              Contenidos a reforzar (1 a 5)
            </label>
            <span className="text-[11px] font-bold text-[#0d3471]">
              {selectedItemIds.length} seleccionado
              {selectedItemIds.length === 1 ? '' : 's'}
            </span>
          </div>

          <div className="relative">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar tema o código..."
              className="w-full pl-8 pr-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            />
          </div>

          <div className="max-h-48 overflow-y-auto rounded-xl border border-slate-200 bg-slate-50/70 divide-y divide-slate-100">
            {loadingTree ? (
              <div className="p-6 text-center text-xs text-slate-500 flex items-center justify-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin text-[#0d3471]" />
                Cargando contenidos del nivel...
              </div>
            ) : flatItems.length === 0 ? (
              <p className="p-4 text-xs text-slate-400 text-center">
                Sin contenidos coincidentes.
              </p>
            ) : (
              flatItems.map((it) => {
                const checked = selectedItemIds.includes(it.id);
                return (
                  <label
                    key={it.id}
                    className={`flex items-start gap-2.5 p-2.5 text-xs cursor-pointer hover:bg-white ${
                      checked ? 'bg-sky-50/70' : ''
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleItem(it.id)}
                      className="mt-0.5 rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
                    />
                    <div className="min-w-0">
                      <p className="font-semibold text-slate-900">{it.title}</p>
                      <p className="text-[10px] text-slate-500">
                        {it.unitTitle} · <span className="font-mono">{it.code}</span>
                      </p>
                    </div>
                  </label>
                );
              })
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Número de ejercicios
            </label>
            <select
              value={exerciseCount}
              onChange={(e) => setExerciseCount(Number(e.target.value))}
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            >
              {[1, 2, 3, 4, 5, 6].map((n) => (
                <option key={n} value={n}>
                  {n} ejercicio{n > 1 ? 's' : ''}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Mensaje de ánimo del profe (opcional)
            </label>
            <input
              type="text"
              value={teacherNote}
              onChange={(e) => setTeacherNote(e.target.value)}
              placeholder="Ej. Vamos a repasar los días de la semana con calma"
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            />
          </div>
        </div>

        <div className="pt-3 border-t border-slate-100 flex items-center justify-end gap-2.5">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>
            Cancelar
          </Button>
          <Button
            type="submit"
            variant="primary"
            size="sm"
            isLoading={submitting}
            icon={<Send className="w-3.5 h-3.5" />}
          >
            <Target className="w-3.5 h-3.5 hidden" />
            Enviar refuerzo a {studentName}
          </Button>
        </div>
      </form>
    </Modal>
  );
};
