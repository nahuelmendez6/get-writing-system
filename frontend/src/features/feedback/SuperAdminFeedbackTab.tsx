import React, { useCallback, useEffect, useState } from 'react';
import {
  Bug,
  CheckCircle2,
  Clock,
  Lightbulb,
  RefreshCw,
  Save,
  Search,
  Trash2,
} from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { LoadingSpinner } from '../../components/ui/LoadingSpinner';
import { useToast } from '../../contexts/ToastContext';
import {
  feedbackApi,
  type FeedbackPriority,
  type FeedbackReportItem,
  type FeedbackReportType,
  type FeedbackStatus,
} from '../../services/feedbackApi';

const STATUS_META: Record<FeedbackStatus, { label: string; badge: string }> = {
  open: {
    label: 'Abierto',
    badge: 'bg-rose-50 text-rose-800 border-rose-200',
  },
  in_review: {
    label: 'En revisión',
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  resolved: {
    label: 'Resuelto',
    badge: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  },
  dismissed: {
    label: 'Descartado',
    badge: 'bg-slate-100 text-slate-600 border-slate-200',
  },
};

const PRIORITY_META: Record<FeedbackPriority, { label: string; badge: string }> = {
  low: { label: 'Baja', badge: 'bg-slate-100 text-slate-600' },
  medium: { label: 'Media', badge: 'bg-sky-100 text-sky-800' },
  high: { label: 'Alta', badge: 'bg-rose-100 text-rose-800' },
};

const ROLE_LABELS: Record<string, string> = {
  superadmin: 'SuperAdmin',
  admin: 'Dirección',
  teacher: 'Docente',
};

interface SuperAdminFeedbackTabProps {
  onOpenCountChange?: (openCount: number) => void;
}

export const SuperAdminFeedbackTab: React.FC<SuperAdminFeedbackTabProps> = ({
  onOpenCountChange,
}) => {
  const { showToast } = useToast();

  const [items, setItems] = useState<FeedbackReportItem[]>([]);
  const [total, setTotal] = useState(0);
  const [openCount, setOpenCount] = useState(0);
  const [bugCount, setBugCount] = useState(0);
  const [suggestionCount, setSuggestionCount] = useState(0);
  const [isLoading, setIsLoading] = useState(true);

  const [typeFilter, setTypeFilter] = useState<'' | FeedbackReportType>('');
  const [statusFilter, setStatusFilter] = useState<'' | FeedbackStatus>('');
  const [search, setSearch] = useState('');

  const [notesDraft, setNotesDraft] = useState<Record<string, string>>({});
  const [savingId, setSavingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const loadReports = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await feedbackApi.listReports({
        report_type: typeFilter || undefined,
        status: statusFilter || undefined,
        search: search.trim() || undefined,
        limit: 100,
      });
      setItems(res.items);
      setTotal(res.total);
      setOpenCount(res.open_count);
      setBugCount(res.bug_count);
      setSuggestionCount(res.suggestion_count);
      onOpenCountChange?.(res.open_count);
      setNotesDraft((prev) => {
        const next = { ...prev };
        for (const item of res.items) {
          if (next[item.id] === undefined) {
            next[item.id] = item.admin_notes ?? '';
          }
        }
        return next;
      });
    } catch (err) {
      showToast(
        'error',
        'Error al cargar reportes',
        err instanceof Error ? err.message : 'No se pudieron cargar los reportes.',
      );
    } finally {
      setIsLoading(false);
    }
  }, [typeFilter, statusFilter, search, onOpenCountChange, showToast]);

  useEffect(() => {
    void loadReports();
  }, [loadReports]);

  const handleStatusChange = async (
    item: FeedbackReportItem,
    newStatus: FeedbackStatus,
  ) => {
    setSavingId(item.id);
    try {
      const updated = await feedbackApi.updateReport(item.id, {
        status: newStatus,
      });
      setItems((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      showToast(
        'success',
        'Estado actualizado',
        `El reporte pasó a "${STATUS_META[newStatus].label}".`,
      );
      void loadReports();
    } catch (err) {
      showToast(
        'error',
        'Error al actualizar',
        err instanceof Error ? err.message : 'Inténtalo de nuevo.',
      );
    } finally {
      setSavingId(null);
    }
  };

  const handleSaveNotes = async (item: FeedbackReportItem) => {
    setSavingId(item.id);
    try {
      const updated = await feedbackApi.updateReport(item.id, {
        admin_notes: notesDraft[item.id] ?? '',
      });
      setItems((prev) => prev.map((r) => (r.id === updated.id ? updated : r)));
      showToast(
        'success',
        'Notas guardadas',
        'Tus notas internas se guardaron correctamente.',
      );
    } catch (err) {
      showToast(
        'error',
        'Error al guardar notas',
        err instanceof Error ? err.message : 'Inténtalo de nuevo.',
      );
    } finally {
      setSavingId(null);
    }
  };

  const handleDelete = async (item: FeedbackReportItem) => {
    setDeletingId(item.id);
    try {
      await feedbackApi.deleteReport(item.id);
      showToast('info', 'Reporte eliminado', `"${item.title}" fue eliminado.`);
      void loadReports();
    } catch (err) {
      showToast(
        'error',
        'Error al eliminar',
        err instanceof Error ? err.message : 'Inténtalo de nuevo.',
      );
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="space-y-5">
      {/* KPI summary */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-2xl p-4 border border-slate-200/80 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Pendientes (Abiertos / Revisión)</span>
            <Clock className="w-4 h-4 text-amber-600" />
          </div>
          <p className="text-2xl font-extrabold text-slate-900 mt-1.5">
            {openCount}
          </p>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-slate-200/80 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Bugs reportados</span>
            <Bug className="w-4 h-4 text-[#c81414]" />
          </div>
          <p className="text-2xl font-extrabold text-slate-900 mt-1.5">
            {bugCount}
          </p>
        </div>

        <div className="bg-white rounded-2xl p-4 border border-slate-200/80 shadow-xs">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Sugerencias recibidas</span>
            <Lightbulb className="w-4 h-4 text-[#0d3471]" />
          </div>
          <p className="text-2xl font-extrabold text-slate-900 mt-1.5">
            {suggestionCount}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-2xl border border-slate-200/80 p-4 shadow-xs flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Buscar por título, descripción, autor o ruta..."
            className="w-full pl-9 pr-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={typeFilter}
            onChange={(e) =>
              setTypeFilter(e.target.value as '' | FeedbackReportType)
            }
            className="px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 font-medium"
          >
            <option value="">Todos los tipos</option>
            <option value="bug">Solo Bugs</option>
            <option value="suggestion">Solo Sugerencias</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(e.target.value as '' | FeedbackStatus)
            }
            className="px-3 py-2 text-xs rounded-xl border border-slate-200 bg-slate-50 font-medium"
          >
            <option value="">Todos los estados</option>
            <option value="open">Abierto</option>
            <option value="in_review">En revisión</option>
            <option value="resolved">Resuelto</option>
            <option value="dismissed">Descartado</option>
          </select>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void loadReports()}
            icon={<RefreshCw className="w-3.5 h-3.5" />}
          >
            Actualizar
          </Button>
        </div>
      </div>

      {/* Reports list */}
      {isLoading ? (
        <div className="bg-white rounded-2xl border border-slate-200/80 p-12 flex flex-col items-center gap-3 text-slate-500">
          <LoadingSpinner size="md" />
          <span className="text-xs font-medium">
            Cargando bandeja privada de bugs y sugerencias...
          </span>
        </div>
      ) : items.length === 0 ? (
        <div className="bg-white rounded-2xl border border-slate-200/80 p-12 text-center space-y-2">
          <CheckCircle2 className="w-9 h-9 text-emerald-400 mx-auto" />
          <p className="text-sm font-bold text-slate-800">
            No hay reportes en esta vista
          </p>
          <p className="text-xs text-slate-500">
            Cuando docentes o administradores envíen un bug o sugerencia,
            aparecerá aquí de forma exclusiva para SuperAdmin.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          <p className="text-[11px] font-semibold text-slate-500 px-1">
            Mostrando {items.length} de {total} reportes (solo visible para
            SuperAdmin)
          </p>
          {items.map((item) => {
            const isBug = item.report_type === 'bug';
            const statusInfo = STATUS_META[item.status];
            const priorityInfo = PRIORITY_META[item.priority];
            return (
              <div
                key={item.id}
                className="bg-white rounded-2xl border border-slate-200/90 p-5 shadow-xs space-y-3"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="space-y-1 min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                          isBug
                            ? 'bg-rose-100 text-rose-900'
                            : 'bg-sky-100 text-[#0d3471]'
                        }`}
                      >
                        {isBug ? (
                          <Bug className="w-3 h-3" />
                        ) : (
                          <Lightbulb className="w-3 h-3" />
                        )}
                        {isBug ? 'Bug' : 'Sugerencia'}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${priorityInfo.badge}`}
                      >
                        Prioridad {priorityInfo.label}
                      </span>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${statusInfo.badge}`}
                      >
                        {statusInfo.label}
                      </span>
                      {item.page_url && (
                        <span className="px-2 py-0.5 rounded-md bg-slate-100 text-slate-600 font-mono text-[10px]">
                          {item.page_url}
                        </span>
                      )}
                    </div>

                    <h3 className="text-sm font-bold text-slate-900">
                      {item.title}
                    </h3>
                    <p className="text-[11px] text-slate-500">
                      Enviado por{' '}
                      <strong className="text-slate-700">
                        {item.reporter_name}
                      </strong>{' '}
                      ({ROLE_LABELS[item.reporter_role] ?? item.reporter_role}
                      {item.reporter_email ? ` · ${item.reporter_email}` : ''})
                      {' · '}
                      {new Date(item.created_at).toLocaleString('es-ES', {
                        dateStyle: 'short',
                        timeStyle: 'short',
                      })}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <select
                      value={item.status}
                      disabled={savingId === item.id}
                      onChange={(e) =>
                        void handleStatusChange(
                          item,
                          e.target.value as FeedbackStatus,
                        )
                      }
                      className="px-2.5 py-1.5 text-xs rounded-xl border border-slate-200 bg-slate-50 font-semibold text-slate-700 cursor-pointer"
                    >
                      <option value="open">Abierto</option>
                      <option value="in_review">En revisión</option>
                      <option value="resolved">Resuelto</option>
                      <option value="dismissed">Descartado</option>
                    </select>

                    <button
                      type="button"
                      disabled={deletingId === item.id}
                      onClick={() => void handleDelete(item)}
                      className="p-2 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors cursor-pointer"
                      title="Eliminar reporte"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                <p className="text-xs text-slate-700 whitespace-pre-wrap leading-relaxed bg-slate-50/80 rounded-xl p-3 border border-slate-100">
                  {item.description}
                </p>

                {/* SuperAdmin private notes */}
                <div className="flex flex-col sm:flex-row items-stretch sm:items-end gap-2 pt-1">
                  <div className="flex-1">
                    <label className="block text-[11px] font-semibold text-slate-500 mb-1">
                      Notas internas (solo SuperAdmin)
                    </label>
                    <input
                      type="text"
                      value={notesDraft[item.id] ?? ''}
                      onChange={(e) =>
                        setNotesDraft((prev) => ({
                          ...prev,
                          [item.id]: e.target.value,
                        }))
                      }
                      placeholder="Añade seguimiento técnico, PR o decisión..."
                      className="w-full px-3 py-1.5 text-xs rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
                    />
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    isLoading={savingId === item.id}
                    onClick={() => void handleSaveNotes(item)}
                    icon={<Save className="w-3.5 h-3.5" />}
                  >
                    Guardar nota
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
