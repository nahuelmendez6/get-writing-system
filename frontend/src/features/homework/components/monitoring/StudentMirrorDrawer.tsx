import React from 'react';
import {
  Award,
  CheckCircle2,
  Eye,
  Flame,
  Lightbulb,
  Loader2,
  Pencil,
  Star,
  Target,
  X,
  XCircle,
} from 'lucide-react';
import type {
  MasteryStatusColor,
  MirrorAttempt,
  StudentMirrorViewResponse,
} from '../../types/monitoring';
import {
  ExerciseTeacherPreview,
  type EditablePackSummary,
} from './HomeworkPackEditorModal';

interface StudentMirrorDrawerProps {
  isOpen: boolean;
  loading: boolean;
  error: string | null;
  mirror: StudentMirrorViewResponse | null;
  onClose: () => void;
  onSendReinforcement?: (curriculumItemId?: string) => void;
  onEditPack?: (pack: EditablePackSummary) => void;
}

const MASTERY_BADGE_STYLES: Record<
  MasteryStatusColor,
  { label: string; classes: string }
> = {
  red: {
    label: 'Reforzar',
    classes: 'bg-rose-100 text-rose-800 border-rose-200',
  },
  amber: {
    label: 'En progreso',
    classes: 'bg-amber-100 text-amber-800 border-amber-200',
  },
  green: {
    label: 'Dominado',
    classes: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  },
};

function formatStudentAnswer(answer: Record<string, unknown>): string {
  if (typeof answer.answer_text === 'string') {
    return answer.answer_text;
  }
  if (typeof answer.selected_option_index === 'number') {
    return `Opción #${answer.selected_option_index + 1}`;
  }
  if (Array.isArray(answer.ordered_tokens)) {
    return answer.ordered_tokens.map(String).join(' ');
  }
  if (answer.assignments && typeof answer.assignments === 'object') {
    return Object.entries(answer.assignments as Record<string, string>)
      .map(([k, v]) => `${k} → Caja ${v}`)
      .join(' · ');
  }
  if (answer.gap_answers && typeof answer.gap_answers === 'object') {
    return Object.entries(answer.gap_answers as Record<string, string>)
      .map(([k, v]) => `[${k}] ${v}`)
      .join(' · ');
  }
  return JSON.stringify(answer);
}

export const StudentMirrorDrawer: React.FC<StudentMirrorDrawerProps> = ({
  isOpen,
  loading,
  error,
  mirror,
  onClose,
  onSendReinforcement,
  onEditPack,
}) => {
  if (!isOpen) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/45 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Vista Espejo del alumno"
    >
      <div className="w-full max-w-2xl bg-white h-full shadow-2xl flex flex-col overflow-hidden">
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-200 flex items-center justify-between bg-slate-50">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-[#0d3471] text-white flex items-center justify-center">
              <Eye className="w-5 h-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Vista Espejo{mirror ? ` · ${mirror.full_name}` : ''}
              </h2>
              <p className="text-xs text-slate-500">
                Ejercicios exactos, intentos 1 y 2, pistas mostradas y estado SRS
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-xl text-slate-500 hover:bg-slate-200/70"
            aria-label="Cerrar Vista Espejo"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-6">
          {loading && (
            <div className="py-12 text-center">
              <Loader2 className="w-8 h-8 text-[#0d3471] animate-spin mx-auto mb-2" />
              <p className="text-sm font-semibold text-slate-600">
                Cargando Vista Espejo del alumno...
              </p>
            </div>
          )}

          {!loading && error && (
            <div className="p-4 rounded-xl bg-rose-50 border border-rose-200 text-sm text-rose-800 font-medium">
              {error}
            </div>
          )}

          {!loading && !error && mirror && (
            <>
              {/* Private band + gamification KPIs */}
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <p className="text-[11px] font-bold uppercase text-slate-500">
                    Banda privada
                  </p>
                  <p className="text-sm font-extrabold text-[#0d3471] uppercase mt-0.5">
                    {mirror.learning_band}
                  </p>
                </div>
                <div className="p-3 rounded-xl border border-orange-200 bg-orange-50/70">
                  <p className="text-[11px] font-bold uppercase text-slate-500">
                    Racha
                  </p>
                  <p className="text-sm font-extrabold text-orange-700 inline-flex items-center gap-1 mt-0.5">
                    <Flame className="w-4 h-4" />
                    {mirror.current_streak} días
                  </p>
                </div>
                <div className="p-3 rounded-xl border border-amber-200 bg-amber-50/70">
                  <p className="text-[11px] font-bold uppercase text-slate-500">
                    Estrellas
                  </p>
                  <p className="text-sm font-extrabold text-amber-700 inline-flex items-center gap-1 mt-0.5">
                    <Star className="w-4 h-4 fill-amber-400" />
                    {mirror.total_stars}
                  </p>
                </div>
                <div className="p-3 rounded-xl border border-indigo-200 bg-indigo-50/70">
                  <p className="text-[11px] font-bold uppercase text-slate-500">
                    Insignias
                  </p>
                  <p className="text-sm font-extrabold text-indigo-700 inline-flex items-center gap-1 mt-0.5">
                    <Award className="w-4 h-4" />
                    {mirror.badges.length}
                  </p>
                </div>
              </div>

              {/* SRS Traffic-Light Table (Rojo / Ámbar / Verde) */}
              <section className="space-y-2.5">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Dominio SRS por concepto (Rojo / Ámbar / Verde)
                </h3>
                {mirror.srs_mastery.length === 0 ? (
                  <p className="text-xs text-slate-500 italic">
                    Aún no hay registros SRS para este alumno.
                  </p>
                ) : (
                  <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
                    {mirror.srs_mastery.map((item) => {
                      const style = MASTERY_BADGE_STYLES[item.status_color];
                      return (
                        <div
                          key={item.curriculum_item_id}
                          className="p-3 bg-white flex flex-wrap items-center justify-between gap-2"
                        >
                          <div className="min-w-0">
                            <p className="text-sm font-semibold text-slate-900">
                              {item.curriculum_item_title}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {item.curriculum_item_code} · Errores:{' '}
                              {item.total_errors}/{item.total_attempts} · Intervalo:{' '}
                              {item.interval_days}d
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <span
                              className={`px-2.5 py-1 rounded-full text-xs font-bold border ${style.classes}`}
                            >
                              {style.label} ({Math.round(item.mastery_score)}%)
                            </span>
                            {onSendReinforcement && (
                              <button
                                type="button"
                                onClick={() =>
                                  onSendReinforcement(item.curriculum_item_id)
                                }
                                title="Enviar ejercicio de refuerzo de este tema"
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#0d3471]/10 text-[#0d3471] hover:bg-[#0d3471] hover:text-white text-[11px] font-bold transition-colors cursor-pointer"
                              >
                                <Target className="w-3 h-3" />
                                Reforzar
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>

              {/* Daily Packs + Exercises + Attempts 1 & 2 + Hints */}
              <section className="space-y-3">
                <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-500">
                  Packs e intentos exactos de la semana
                </h3>
                {mirror.packs.length === 0 ? (
                  <p className="text-xs text-slate-500 italic">
                    Todavía no se han generado packs esta semana para este alumno.
                  </p>
                ) : (
                  mirror.packs.map((pack) => {
                    const attemptsByEx = new Map<string, MirrorAttempt[]>();
                    for (const att of pack.attempts) {
                      const list = attemptsByEx.get(att.exercise_id) ?? [];
                      list.push(att);
                      attemptsByEx.set(att.exercise_id, list);
                    }

                    return (
                      <div
                        key={pack.id}
                        className="border border-slate-200 rounded-2xl overflow-hidden"
                      >
                        <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex items-center justify-between gap-2">
                          <div>
                            <p className="text-sm font-bold text-slate-900">
                              Día {pack.day_index} ·{' '}
                              {pack.pack_type === 'friday_quiz'
                                ? 'Mini-Quiz del viernes'
                                : pack.pack_title || 'Pack diario'}
                            </p>
                            <p className="text-[11px] text-slate-500">
                              {pack.target_date} · Estado: {pack.status} · Banda
                              snapshot: {pack.band_snapshot.toUpperCase()}
                            </p>
                          </div>
                          <div className="flex items-center gap-2 flex-shrink-0">
                            {pack.friday_quiz_result && (
                              <span className="px-2.5 py-1 rounded-full bg-[#0d3471] text-white text-xs font-bold">
                                Quiz: {pack.friday_quiz_result.total_score_pct}%
                              </span>
                            )}
                            {onEditPack && pack.status !== 'completed' && (
                              <button
                                type="button"
                                onClick={() =>
                                  onEditPack({
                                    id: pack.id,
                                    pack_title: pack.pack_title,
                                    estimated_minutes: pack.estimated_minutes,
                                    day_index: pack.day_index,
                                    target_date: pack.target_date,
                                    pack_type: pack.pack_type,
                                    band_snapshot: pack.band_snapshot,
                                    status: pack.status,
                                    student_full_name: mirror.full_name,
                                    weekly_log_id: mirror.weekly_log_id,
                                    exercises_json: pack.exercises_json,
                                  })
                                }
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#0d3471] text-white hover:bg-[#092754] text-[11px] font-bold cursor-pointer"
                              >
                                <Pencil className="w-3 h-3" />
                                Editar ejercicios
                              </button>
                            )}
                          </div>
                        </div>

                        <div className="divide-y divide-slate-100">
                          {pack.exercises_json.map((ex, idx) => {
                            const exAttempts = attemptsByEx.get(ex.exercise_id) ?? [];
                            const failedFirst = exAttempts.some(
                              (a) => a.attempt_number === 1 && !a.is_correct,
                            );

                            return (
                              <div key={ex.exercise_id} className="p-4 space-y-2.5">
                                <ExerciseTeacherPreview
                                  exercise={ex}
                                  index={idx}
                                />

                                {ex.hint && (
                                  <p
                                    className={`text-xs flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg ${
                                      failedFirst
                                        ? 'bg-amber-50 text-amber-900 border border-amber-200 font-semibold'
                                        : 'bg-slate-50 text-slate-500'
                                    }`}
                                  >
                                    <Lightbulb className="w-3.5 h-3.5 text-amber-500 flex-shrink-0" />
                                    <span>
                                      Pista {failedFirst ? '(mostrada tras 1º fallo)' : '(disponible)'}:{' '}
                                      {ex.hint}
                                    </span>
                                  </p>
                                )}

                                {exAttempts.length === 0 ? (
                                  <p className="text-xs text-slate-400 italic">
                                    Sin respuesta registrada todavía.
                                  </p>
                                ) : (
                                  <div className="space-y-1.5">
                                    {exAttempts.map((att) => (
                                      <div
                                        key={att.id}
                                        className={`flex items-center justify-between gap-2 px-3 py-2 rounded-xl text-xs border ${
                                          att.is_correct
                                            ? 'bg-emerald-50/70 border-emerald-200 text-emerald-950'
                                            : 'bg-rose-50/70 border-rose-200 text-rose-950'
                                        }`}
                                      >
                                        <div className="flex items-center gap-2 min-w-0">
                                          {att.is_correct ? (
                                            <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                                          ) : (
                                            <XCircle className="w-4 h-4 text-rose-600 flex-shrink-0" />
                                          )}
                                          <span className="font-bold">
                                            Intento {att.attempt_number}:
                                          </span>
                                          <span className="truncate">
                                            {formatStudentAnswer(att.student_answer_json)}
                                          </span>
                                          {!att.is_correct &&
                                            att.response_time_ms > 0 &&
                                            att.response_time_ms < 2000 && (
                                              <span className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-900 text-[10px] font-bold flex-shrink-0">
                                                Posible inercia (&lt;2s)
                                              </span>
                                            )}
                                        </div>
                                        <span className="text-[11px] opacity-75 flex-shrink-0">
                                          {(att.response_time_ms / 1000).toFixed(1)}s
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
                    );
                  })
                )}
              </section>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
