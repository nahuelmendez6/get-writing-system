import React from 'react';
import { AlertCircle, Calendar, CheckCircle2, FileText, Send } from 'lucide-react';
import { Button } from '../../../components/ui/Button';
import { Modal } from '../../../components/ui/Modal';
import type { CurriculumItemTree } from '../types/homework';
import { formatWeekRangeLabel } from '../utils/weekUtils';

export interface PublishWeeklyLogModalProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => Promise<void>;
  courseName: string;
  weekStartDate: string;
  selectedItems: CurriculumItemTree[];
  teacherNotes: string;
  isSubmitting: boolean;
  errorMessage: string | null;
  /** Optional target scope label (e.g. "Lunes (Día 1)" or null for full week). */
  targetScopeLabel?: string | null;
  /** Optional custom CTA button label (defaults to "Publicar deberes de la semana"). */
  confirmLabel?: string;
}

export const PublishWeeklyLogModal: React.FC<PublishWeeklyLogModalProps> = ({
  isOpen,
  onClose,
  onConfirm,
  courseName,
  weekStartDate,
  selectedItems,
  teacherNotes,
  isSubmitting,
  errorMessage,
  targetScopeLabel = null,
  confirmLabel,
}) => {
  const trimmedNotes = teacherNotes.trim();
  const modalTitle = targetScopeLabel
    ? `Confirmar publicación: ${targetScopeLabel}`
    : 'Confirmar publicación semanal';
  const modalSubtitle = targetScopeLabel
    ? `Revisa los contenidos que se publicarán para ${targetScopeLabel}. Podrás seguir añadiendo y publicando el resto de los días cuando quieras.`
    : 'Revisa el resumen de los contenidos trabajados antes de publicar los deberes de esta semana.';
  const buttonText =
    confirmLabel ??
    (targetScopeLabel
      ? `Publicar ${targetScopeLabel}`
      : 'Publicar deberes de la semana');

  return (
    <Modal
      isOpen={isOpen}
      onClose={isSubmitting ? () => undefined : onClose}
      title={modalTitle}
      subtitle={modalSubtitle}
      maxWidth="lg"
    >
      <div className="space-y-4">
        {/* Summary banner */}
        <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <span className="font-semibold text-slate-900">{courseName}</span>
            <span className="inline-flex items-center gap-1.5 text-slate-600 font-medium">
              <Calendar className="w-3.5 h-3.5 text-[#0d3471]" />
              {formatWeekRangeLabel(weekStartDate)}
            </span>
          </div>
          <p className="text-xs text-slate-600">
            Se publicará{' '}
            <strong>
              {targetScopeLabel ? targetScopeLabel : 'la semana completa'}
            </strong>{' '}
            con{' '}
            <strong className="text-[#0d3471]">
              {selectedItems.length}{' '}
              {selectedItems.length === 1 ? 'ítem curricular' : 'ítems curriculares'}
            </strong>
            . Al confirmar, quedará registrado como <strong>Publicado</strong> y
            listo para la generación asíncrona de packs.
          </p>
        </div>

        {/* Selected items list */}
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-2">
            Contenidos incluidos ({selectedItems.length})
          </h4>
          <ul className="max-h-52 overflow-y-auto divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
            {selectedItems.map((item) => (
              <li
                key={item.id}
                className="flex items-start gap-2.5 px-3 py-2 text-xs"
              >
                <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0 mt-0.5" />
                <div className="min-w-0">
                  <div className="font-medium text-slate-800">{item.title}</div>
                  <div className="text-[11px] font-mono text-slate-400">
                    {item.code}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </div>

        {/* Optional notes preview */}
        {trimmedNotes.length > 0 && (
          <div className="rounded-xl border border-blue-100 bg-blue-50/50 p-3">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[#0d3471] mb-1">
              <FileText className="w-3.5 h-3.5" />
              Foco o error frecuente de esta semana
            </div>
            <p className="text-xs text-slate-700 whitespace-pre-wrap">
              {trimmedNotes}
            </p>
          </div>
        )}

        {/* Backend error alert */}
        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-800"
          >
            <AlertCircle className="w-4 h-4 text-[#c81414] flex-shrink-0 mt-0.5" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Actions */}
        <div className="flex items-center justify-end gap-2.5 pt-2 border-t border-slate-100">
          <Button
            type="button"
            variant="outline"
            size="md"
            onClick={onClose}
            disabled={isSubmitting}
          >
            Cancelar
          </Button>
          <Button
            type="button"
            variant="primary"
            size="md"
            icon={<Send className="w-4 h-4" />}
            isLoading={isSubmitting}
            disabled={selectedItems.length === 0}
            onClick={() => {
              void onConfirm();
            }}
          >
            {buttonText}
          </Button>
        </div>
      </div>
    </Modal>
  );
};
