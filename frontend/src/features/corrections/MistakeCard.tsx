import React from 'react';
import { Mistake } from '../../types';
import { Edit, Trash2, ArrowRight, Check, X, CheckCircle2, XCircle, AlertCircle } from 'lucide-react';

interface MistakeCardProps {
  mistake: Mistake;
  isEditable?: boolean;
  isSelected?: boolean;
  onSelect?: (mistake: Mistake) => void;
  onEdit?: (mistake: Mistake) => void;
  onDelete?: (id: string) => void;
  onAccept?: (id: string) => void;
  onReject?: (id: string) => void;
}

export const MistakeCard: React.FC<MistakeCardProps> = ({
  mistake,
  isEditable = false,
  isSelected = false,
  onSelect,
  onEdit,
  onDelete,
  onAccept,
  onReject,
}) => {
  const typeLabels = {
    grammar: { label: 'Gramática', bg: 'bg-indigo-50 text-indigo-700 border-indigo-200' },
    vocabulary: { label: 'Vocabulario', bg: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
    spelling: { label: 'Ortografía', bg: 'bg-amber-50 text-amber-700 border-amber-200' },
    punctuation: { label: 'Puntuación', bg: 'bg-sky-50 text-sky-700 border-sky-200' },
    syntax: { label: 'Sintaxis', bg: 'bg-purple-50 text-purple-700 border-purple-200' },
    style: { label: 'Registro / Estilo', bg: 'bg-rose-50 text-rose-700 border-rose-200' },
  }[mistake.type] || { label: mistake.type, bg: 'bg-slate-100 text-slate-700 border-slate-200' };

  const status = mistake.status || 'pending';

  return (
    <div
      id={`mistake-card-${mistake.id}`}
      onClick={() => onSelect?.(mistake)}
      className={`p-3.5 rounded-2xl border transition-all cursor-pointer ${
        isSelected
          ? 'border-[#0d3471] ring-2 ring-[#0d3471]/20 bg-blue-50/30 shadow-sm'
          : status === 'rejected'
          ? 'border-slate-200 bg-slate-50/60 opacity-75 hover:opacity-100'
          : 'border-slate-200 bg-white shadow-2xs hover:border-slate-300'
      }`}
    >
      <div className="flex items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-1.5 flex-wrap">
          {mistake.code && (
            <span className="text-[10px] font-black font-mono px-2 py-0.5 rounded-md bg-slate-800 text-slate-100 border border-slate-700 shadow-2xs">
              {mistake.code}
            </span>
          )}
          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md border ${typeLabels.bg}`}>
            {typeLabels.label}
          </span>
          <span className="text-[10px] text-slate-400 capitalize">
            {mistake.impactLevel}
          </span>

          {/* Validation Status Badge */}
          {status === 'accepted' && (
            <span className="inline-flex items-center gap-1 text-[10px] font-bold bg-emerald-100 text-emerald-800 px-2 py-0.5 rounded-md border border-emerald-200">
              <CheckCircle2 className="w-3 h-3 text-emerald-600" />
              <span>Aceptada</span>
            </span>
          )}
          {status === 'rejected' && (
            <span className="inline-flex items-center gap-1 text-[10px] font-bold bg-rose-100 text-[#c81414] px-2 py-0.5 rounded-md border border-rose-200">
              <XCircle className="w-3 h-3 text-[#c81414]" />
              <span>Descartada (Falso positivo)</span>
            </span>
          )}
          {status === 'pending' && (
            <span className="inline-flex items-center gap-1 text-[10px] font-semibold bg-amber-50 text-amber-800 px-2 py-0.5 rounded-md border border-amber-200">
              <AlertCircle className="w-3 h-3 text-amber-600" />
              <span>Propuesta IA</span>
            </span>
          )}
        </div>

        {/* Action buttons */}
        {isEditable && (
          <div className="flex items-center gap-1" onClick={e => e.stopPropagation()}>
            {/* Quick Accept / Reject One-click buttons */}
            {onAccept && status !== 'accepted' && (
              <button
                type="button"
                onClick={() => onAccept(mistake.id)}
                className="p-1 text-emerald-600 hover:text-emerald-700 hover:bg-emerald-50 rounded-md transition-colors cursor-pointer"
                title="Aceptar sugerencia de corrección"
              >
                <Check className="w-4 h-4" />
              </button>
            )}
            {onReject && status !== 'rejected' && (
              <button
                type="button"
                onClick={() => onReject(mistake.id)}
                className="p-1 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-md transition-colors cursor-pointer"
                title="Descartar sugerencia (falso positivo)"
              >
                <X className="w-4 h-4" />
              </button>
            )}
            {onEdit && (
              <button
                type="button"
                onClick={() => onEdit(mistake)}
                className="p-1 text-slate-400 hover:text-indigo-600 hover:bg-indigo-50 rounded-md transition-colors cursor-pointer"
                title="Editar nota de corrección"
              >
                <Edit className="w-3.5 h-3.5" />
              </button>
            )}
            {onDelete && (
              <button
                type="button"
                onClick={() => onDelete(mistake.id)}
                className="p-1 text-slate-400 hover:text-rose-600 hover:bg-rose-50 rounded-md transition-colors cursor-pointer"
                title="Eliminar observación"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        )}
      </div>

      {/* Comparison block */}
      <div className={`flex items-center gap-2 text-xs font-mono p-2 rounded-xl border mb-2 ${
        status === 'rejected' ? 'bg-slate-100/70 border-slate-200 line-through text-slate-400' : 'bg-slate-50 border-slate-100'
      }`}>
        <span className={`px-1.5 py-0.5 rounded ${
          status === 'rejected' ? 'text-slate-500' : 'line-through text-rose-600 bg-rose-50'
        }`}>
          {mistake.original}
        </span>
        <ArrowRight className="w-3.5 h-3.5 text-slate-400 flex-shrink-0" />
        <span className={`px-1.5 py-0.5 rounded font-bold ${
          status === 'rejected' ? 'text-slate-500' : 'text-emerald-700 bg-emerald-50'
        }`}>
          {mistake.correction}
        </span>
      </div>

      {/* Pedagogical explanation or rejection note */}
      <p className="text-xs text-slate-600 leading-relaxed">
        {mistake.explanation}
      </p>

      {mistake.rejectionReason && (
        <div className="mt-1.5 pt-1.5 border-t border-slate-200/80 text-[11px] text-[#c81414] font-medium flex items-center gap-1">
          <X className="w-3 h-3 text-[#c81414] flex-shrink-0" />
          <span>{mistake.rejectionReason}</span>
        </div>
      )}
    </div>
  );
};
