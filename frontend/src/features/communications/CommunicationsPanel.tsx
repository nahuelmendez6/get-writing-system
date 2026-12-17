import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCheck,
  Loader2,
  Lock,
  Mail,
  MessageSquare,
  Plus,
  Send,
  User,
  Users,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../contexts/ToastContext';
import { HomeworkApiError } from '../homework/api/homeworkApi';
import {
  communicationsApi,
  type CommunicationScope,
  type CommunicationThreadDetail,
  type CommunicationThreadSummary,
} from '../../services/communicationsApi';

export interface CommunicationStudentOption {
  studentId: string;
  studentName: string;
  courseId: string;
  courseName?: string;
}

interface CommunicationsPanelProps {
  mode: 'teacher' | 'parent';
  courseId?: string;
  students: CommunicationStudentOption[];
  preselectedStudentId?: string | null;
}

export const CommunicationsPanel: React.FC<CommunicationsPanelProps> = ({
  mode,
  courseId,
  students,
  preselectedStudentId = null,
}) => {
  const { showToast } = useToast();
  const [threads, setThreads] = useState<CommunicationThreadSummary[]>([]);
  const [selectedThreadId, setSelectedThreadId] = useState<string | null>(null);
  const [threadDetail, setThreadDetail] =
    useState<CommunicationThreadDetail | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scopeFilter, setScopeFilter] = useState<'all' | CommunicationScope>(
    'all',
  );

  // Composer state
  const [isComposing, setIsComposing] = useState(false);
  const [composeScope, setComposeScope] = useState<CommunicationScope>(
    mode === 'teacher' ? 'course_group' : 'individual',
  );
  const [composeStudentId, setComposeStudentId] = useState<string>(
    preselectedStudentId ?? students[0]?.studentId ?? '',
  );
  const [composeSubject, setComposeSubject] = useState('');
  const [composeBody, setComposeBody] = useState('');
  const [composeSendEmailCopy, setComposeSendEmailCopy] = useState(false);
  const [sendingNew, setSendingNew] = useState(false);

  // Reply state
  const [replyBody, setReplyBody] = useState('');
  const [replySendEmailCopy, setReplySendEmailCopy] = useState(false);
  const [privateReplyParentId, setPrivateReplyParentId] = useState<
    string | null
  >(null);
  const [sendingReply, setSendingReply] = useState(false);

  useEffect(() => {
    if (preselectedStudentId) {
      setIsComposing(true);
      setComposeScope('individual');
      setComposeStudentId(preselectedStudentId);
    }
  }, [preselectedStudentId]);

  const loadThreads = useCallback(async () => {
    setLoadingList(true);
    setError(null);
    try {
      const list = await communicationsApi.listThreads({
        course_id: mode === 'teacher' ? courseId : undefined,
        scope: scopeFilter === 'all' ? undefined : scopeFilter,
      });
      setThreads(list);
      setSelectedThreadId((prev) =>
        prev && list.some((t) => t.id === prev) ? prev : (list[0]?.id ?? null),
      );
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudieron cargar las comunicaciones.',
      );
    } finally {
      setLoadingList(false);
    }
  }, [courseId, mode, scopeFilter]);

  useEffect(() => {
    void loadThreads();
  }, [loadThreads]);

  useEffect(() => {
    if (!selectedThreadId) {
      setThreadDetail(null);
      return;
    }
    let cancelled = false;
    setLoadingDetail(true);
    setPrivateReplyParentId(null);
    void (async () => {
      try {
        const detail = await communicationsApi.getThread(selectedThreadId);
        if (!cancelled) {
          setThreadDetail(detail);
          setThreads((prev) =>
            prev.map((t) =>
              t.id === detail.id ? { ...t, unread: false } : t,
            ),
          );
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof HomeworkApiError
              ? err.message
              : 'No se pudo abrir la conversación.',
          );
        }
      } finally {
        if (!cancelled) setLoadingDetail(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [selectedThreadId]);

  const handleCreateThread = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!composeSubject.trim() || !composeBody.trim()) return;

    const selectedStudent = students.find(
      (s) => s.studentId === composeStudentId,
    );
    const resolvedCourseId =
      composeScope === 'course_group'
        ? courseId
        : (selectedStudent?.courseId ?? courseId);

    if (!resolvedCourseId) {
      setError('Selecciona un curso o alumno válido.');
      return;
    }
    if (composeScope === 'individual' && !composeStudentId) {
      setError('Selecciona un estudiante para la conversación individual.');
      return;
    }

    setSendingNew(true);
    setError(null);
    try {
      const created = await communicationsApi.createThread({
        course_id: resolvedCourseId,
        scope: composeScope,
        student_id: composeScope === 'individual' ? composeStudentId : null,
        subject: composeSubject.trim(),
        body: composeBody.trim(),
        send_email_copy: composeSendEmailCopy,
      });
      setIsComposing(false);
      setComposeSubject('');
      setComposeBody('');
      setComposeSendEmailCopy(false);
      setThreadDetail(created);
      setSelectedThreadId(created.id);
      if (created.email_delivery?.requested) {
        showToast(
          created.email_delivery.sent_count > 0 ? 'success' : 'info',
          created.email_delivery.sent_count > 0
            ? 'Copia enviada por correo'
            : 'Mensaje guardado',
          created.email_delivery.detail,
        );
      }
      await loadThreads();
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo enviar el mensaje.',
      );
    } finally {
      setSendingNew(false);
    }
  };

  const handleSendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!threadDetail || !replyBody.trim()) return;
    setSendingReply(true);
    setError(null);
    try {
      const updated = await communicationsApi.replyThread(threadDetail.id, {
        body: replyBody.trim(),
        visible_to_parent_id:
          mode === 'teacher' && threadDetail.scope === 'course_group'
            ? privateReplyParentId
            : null,
        send_email_copy: replySendEmailCopy,
      });
      setThreadDetail(updated);
      setReplyBody('');
      setReplySendEmailCopy(false);
      if (updated.email_delivery?.requested) {
        showToast(
          updated.email_delivery.sent_count > 0 ? 'success' : 'info',
          updated.email_delivery.sent_count > 0
            ? 'Copia enviada por correo'
            : 'Respuesta guardada',
          updated.email_delivery.detail,
        );
      }
      setThreads((prev) =>
        prev.map((t) =>
          t.id === updated.id
            ? {
                ...t,
                last_message_at: updated.last_message_at,
                last_message_preview: updated.last_message_preview,
                message_count: updated.message_count,
                unread: false,
              }
            : t,
        ),
      );
    } catch (err) {
      setError(
        err instanceof HomeworkApiError
          ? err.message
          : 'No se pudo enviar la respuesta.',
      );
    } finally {
      setSendingReply(false);
    }
  };

  return (
    <div className="space-y-4">
      {/* Top toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
          {(
            [
              { key: 'all', label: 'Todos' },
              { key: 'course_group', label: 'Grupo' },
              { key: 'individual', label: 'Individuales' },
            ] as const
          ).map((f) => (
            <button
              key={f.key}
              type="button"
              onClick={() => setScopeFilter(f.key)}
              className={`px-3 py-1 rounded-lg text-xs font-bold transition-colors cursor-pointer ${
                scopeFilter === f.key
                  ? 'bg-white text-[#0d3471] shadow-2xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>

        <Button
          type="button"
          variant="primary"
          size="sm"
          icon={<Plus className="w-4 h-4" />}
          onClick={() => {
            setIsComposing((prev) => !prev);
            if (!composeStudentId && students[0]) {
              setComposeStudentId(students[0].studentId);
            }
          }}
        >
          {mode === 'teacher' ? 'Nuevo comunicado' : 'Escribir al profesor'}
        </Button>
      </div>

      {error && (
        <div
          role="alert"
          className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-xs font-semibold text-rose-800"
        >
          {error}
        </div>
      )}

      {/* New thread composer */}
      {isComposing && (
        <form
          onSubmit={(e) => void handleCreateThread(e)}
          className="bg-white rounded-2xl border-2 border-[#0d3471]/25 p-5 shadow-card space-y-3"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-slate-900">
              {mode === 'teacher'
                ? 'Enviar comunicación a familias'
                : 'Nuevo mensaje para el profesor'}
            </h3>
            {mode === 'teacher' && (
              <div className="inline-flex items-center gap-1 bg-slate-100 p-1 rounded-xl">
                <button
                  type="button"
                  onClick={() => setComposeScope('course_group')}
                  className={`inline-flex items-center gap-1 px-3 py-1 rounded-lg text-xs font-bold cursor-pointer ${
                    composeScope === 'course_group'
                      ? 'bg-[#0d3471] text-white'
                      : 'text-slate-600'
                  }`}
                >
                  <Users className="w-3.5 h-3.5" />
                  Todo el grupo
                </button>
                <button
                  type="button"
                  onClick={() => setComposeScope('individual')}
                  className={`inline-flex items-center gap-1 px-3 py-1 rounded-lg text-xs font-bold cursor-pointer ${
                    composeScope === 'individual'
                      ? 'bg-[#0d3471] text-white'
                      : 'text-slate-600'
                  }`}
                >
                  <User className="w-3.5 h-3.5" />
                  Familia individual
                </button>
              </div>
            )}
          </div>

          {composeScope === 'individual' && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">
                {mode === 'teacher' ? 'Alumno / Familia destinataria' : 'Sobre hijo/a'}
              </label>
              <select
                value={composeStudentId}
                onChange={(e) => setComposeStudentId(e.target.value)}
                required
                className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
              >
                <option value="">Selecciona un alumno...</option>
                {students.map((s) => (
                  <option key={`${s.courseId}-${s.studentId}`} value={s.studentId}>
                    {s.studentName}
                    {s.courseName ? ` · ${s.courseName}` : ''}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Asunto
            </label>
            <input
              type="text"
              required
              value={composeSubject}
              onChange={(e) => setComposeSubject(e.target.value)}
              placeholder="Ej. Recordatorio semana de Easter / Progreso semanal"
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Mensaje
            </label>
            <textarea
              rows={3}
              required
              value={composeBody}
              onChange={(e) => setComposeBody(e.target.value)}
              placeholder="Escribe tu mensaje..."
              className="w-full px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={composeSendEmailCopy}
                onChange={(e) => setComposeSendEmailCopy(e.target.checked)}
                className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
              />
              <Mail className="w-3.5 h-3.5 text-[#0d3471]" />
              Enviar copia por correo electrónico
            </label>
            <div className="flex items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setIsComposing(false)}
              >
                Cancelar
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                isLoading={sendingNew}
                icon={<Send className="w-3.5 h-3.5" />}
              >
                Enviar
              </Button>
            </div>
          </div>
        </form>
      )}

      {/* Split-view inbox + conversation */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Thread list */}
        <div className="lg:col-span-5 bg-white rounded-2xl border border-slate-200/90 shadow-card overflow-hidden">
          {loadingList ? (
            <div className="p-8 text-center text-xs text-slate-500 flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-[#0d3471]" />
              Cargando conversaciones...
            </div>
          ) : threads.length === 0 ? (
            <div className="p-8 text-center space-y-2">
              <MessageSquare className="w-8 h-8 text-slate-300 mx-auto" />
              <p className="text-xs font-semibold text-slate-600">
                Aún no hay mensajes en esta vista.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-slate-100 max-h-[480px] overflow-y-auto">
              {threads.map((t) => {
                const isSelected = t.id === selectedThreadId;
                return (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setSelectedThreadId(t.id)}
                    className={`w-full text-left p-4 transition-colors cursor-pointer space-y-1.5 ${
                      isSelected
                        ? 'bg-sky-50/90 border-l-4 border-l-[#0d3471]'
                        : 'hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          t.scope === 'course_group'
                            ? 'bg-sky-100 text-sky-800'
                            : 'bg-emerald-100 text-emerald-800'
                        }`}
                      >
                        {t.scope === 'course_group' ? (
                          <>
                            <Users className="w-3 h-3" />
                            Grupo · {t.course_code}
                          </>
                        ) : (
                          <>
                            <User className="w-3 h-3" />
                            {t.student_name ?? 'Individual'}
                          </>
                        )}
                      </span>
                      {t.unread && (
                        <span className="w-2.5 h-2.5 rounded-full bg-[#c81414]" />
                      )}
                    </div>

                    <p className="text-xs font-bold text-slate-900 truncate">
                      {t.subject}
                    </p>
                    <p className="text-[11px] text-slate-500 line-clamp-2">
                      {t.last_message_preview}
                    </p>
                    <div className="flex items-center justify-between text-[10px] text-slate-400 pt-0.5">
                      <span>{t.message_count} mensaje{t.message_count === 1 ? '' : 's'}</span>
                      {mode === 'teacher' && t.total_target_parents > 0 && (
                        <span className="inline-flex items-center gap-1 text-emerald-700 font-semibold">
                          <CheckCheck className="w-3 h-3" />
                          Leído {t.read_by_count}/{t.total_target_parents}
                        </span>
                      )}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {/* Selected thread messages + reply box */}
        <div className="lg:col-span-7 bg-white rounded-2xl border border-slate-200/90 shadow-card flex flex-col min-h-[380px]">
          {loadingDetail ? (
            <div className="flex-1 flex items-center justify-center p-10 text-xs text-slate-500 gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-[#0d3471]" />
              Cargando mensajes...
            </div>
          ) : !threadDetail ? (
            <div className="flex-1 flex flex-col items-center justify-center p-10 text-center text-xs text-slate-400 gap-2">
              <MessageSquare className="w-9 h-9 text-slate-200" />
              <p>Selecciona una conversación para leer o responder.</p>
            </div>
          ) : (
            <>
              <div className="px-5 py-3.5 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-bold text-slate-900">
                    {threadDetail.subject}
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    {threadDetail.course_name}
                    {threadDetail.student_name
                      ? ` · Familia de ${threadDetail.student_name}`
                      : ' · Aviso general del grupo'}
                  </p>
                </div>
                {mode === 'teacher' && threadDetail.total_target_parents > 0 && (
                  <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-[11px] font-bold">
                    <CheckCheck className="w-3.5 h-3.5" />
                    Leído por {threadDetail.read_by_count}/
                    {threadDetail.total_target_parents} familias
                  </span>
                )}
              </div>

              <div className="flex-1 p-4 space-y-3 max-h-[340px] overflow-y-auto bg-slate-50/40">
                {threadDetail.messages.map((msg) => {
                  const isTeacherMsg =
                    msg.sender_role === 'teacher' ||
                    msg.sender_role === 'admin' ||
                    msg.sender_role === 'superadmin';
                  return (
                    <div
                      key={msg.id}
                      className={`p-3.5 rounded-2xl border text-xs space-y-1.5 ${
                        isTeacherMsg
                          ? 'bg-white border-sky-200/80'
                          : 'bg-emerald-50/70 border-emerald-200'
                      }`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-slate-900">
                            {msg.sender_name}
                          </span>
                          {msg.is_private_reply && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 text-[10px] font-bold">
                              <Lock className="w-2.5 h-2.5" />
                              Privado{' '}
                              {msg.visible_to_parent_name
                                ? `(${msg.visible_to_parent_name})`
                                : ''}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          {mode === 'teacher' &&
                            threadDetail.scope === 'course_group' &&
                            msg.sender_role === 'parent' &&
                            msg.sender_id && (
                              <button
                                type="button"
                                onClick={() =>
                                  setPrivateReplyParentId(msg.sender_id)
                                }
                                className="text-[10px] font-bold text-[#0d3471] underline cursor-pointer"
                              >
                                Responder en privado
                              </button>
                            )}
                          <span className="text-[10px] text-slate-400">
                            {new Date(msg.created_at).toLocaleString('es-ES', {
                              day: '2-digit',
                              month: 'short',
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </span>
                        </div>
                      </div>
                      <p className="text-slate-700 whitespace-pre-wrap leading-relaxed">
                        {msg.body}
                      </p>
                    </div>
                  );
                })}
              </div>

              <form
                onSubmit={(e) => void handleSendReply(e)}
                className="p-3.5 border-t border-slate-100 space-y-2"
              >
                {mode === 'parent' && threadDetail.scope === 'course_group' && (
                  <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5 flex items-center gap-1.5">
                    <Lock className="w-3.5 h-3.5 flex-shrink-0" />
                    Tu respuesta a este aviso grupal solo la verá el profesor (privada).
                  </p>
                )}
                {mode === 'teacher' && privateReplyParentId && (
                  <div className="text-[11px] text-amber-900 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5 flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1 font-semibold">
                      <Lock className="w-3.5 h-3.5" />
                      Respondiendo en privado a la familia seleccionada
                    </span>
                    <button
                      type="button"
                      onClick={() => setPrivateReplyParentId(null)}
                      className="underline font-bold cursor-pointer"
                    >
                      Cambiar a todo el grupo
                    </button>
                  </div>
                )}
                <div className="flex items-center justify-between gap-2">
                  <label className="inline-flex items-center gap-2 text-[11px] font-semibold text-slate-600 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={replySendEmailCopy}
                      onChange={(e) => setReplySendEmailCopy(e.target.checked)}
                      className="rounded border-slate-300 text-[#0d3471] focus:ring-[#0d3471]"
                    />
                    <Mail className="w-3.5 h-3.5 text-[#0d3471]" />
                    Enviar copia por correo
                  </label>
                </div>
                <div className="flex items-end gap-2">
                  <textarea
                    rows={2}
                    value={replyBody}
                    onChange={(e) => setReplyBody(e.target.value)}
                    placeholder="Escribe tu respuesta..."
                    className="flex-1 px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                  />
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    isLoading={sendingReply}
                    disabled={!replyBody.trim()}
                    icon={<Send className="w-3.5 h-3.5" />}
                  >
                    Enviar
                  </Button>
                </div>
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
