import React, { useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FileJson,
  Upload,
  X,
} from 'lucide-react';
import { curriculumAdminApi } from '../api/curriculumAdminApi';
import type { CurriculumJsonImportResponse } from '../types/curriculumIngest';

interface CurriculumJsonImportModalProps {
  isOpen: boolean;
  courseContext?: { id: string; code: string; name: string } | null;
  onClose: () => void;
  onImported: () => void;
}

export const CurriculumJsonImportModal: React.FC<
  CurriculumJsonImportModalProps
> = ({ isOpen, courseContext, onClose, onImported }) => {
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [rawJsonText, setRawJsonText] = useState('');
  const [parseError, setParseError] = useState<string | null>(null);
  const [preview, setPreview] = useState<CurriculumJsonImportResponse | null>(
    null,
  );
  const [isLoading, setIsLoading] = useState(false);

  if (!isOpen) return null;

  const handleFilePick = async (file: File) => {
    setParseError(null);
    setPreview(null);
    const text = await file.text();
    setRawJsonText(text);
  };

  const runImport = async (dryRun: boolean) => {
    setParseError(null);
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(rawJsonText) as Record<string, unknown>;
    } catch (err) {
      setParseError(
        `JSON mal formado: ${err instanceof Error ? err.message : 'error de sintaxis'}`,
      );
      return;
    }

    setIsLoading(true);
    try {
      const res = await curriculumAdminApi.importSeedJson(
        parsed,
        dryRun,
        courseContext?.id,
      );
      setPreview(res);
      if (!dryRun && res.valid) {
        onImported();
        onClose();
      }
    } catch (err) {
      setParseError(
        err instanceof Error ? err.message : 'Error validando/importando JSON.',
      );
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <div
        className="fixed inset-0 bg-slate-900/50 backdrop-blur-xs"
        onClick={onClose}
      />
      <div className="relative z-10 w-full max-w-2xl max-h-[90vh] bg-white rounded-2xl shadow-2xl border border-slate-200 flex flex-col overflow-hidden">
        <div className="px-6 py-4 bg-slate-900 text-white flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <FileJson className="w-5 h-5 text-sky-300" />
            <div>
              <h2 className="text-sm font-bold">
                Importar currículo desde JSON (CurriculumSeedSchema v1.0)
              </h2>
              <p className="text-[11px] text-slate-300">
                Valida primero en modo simulación (dry-run) antes de cargar en BD.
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

        <div className="p-6 space-y-4 overflow-y-auto">
          {courseContext && (
            <div className="rounded-xl border border-sky-200 bg-sky-50 px-3.5 py-2.5 text-xs text-sky-900">
              Al confirmar la importación, el perfil curricular quedará vinculado
              automáticamente al curso{' '}
              <strong>
                {courseContext.name} ({courseContext.code})
              </strong>
              .
            </div>
          )}
          <div className="flex items-center justify-between">
            <label className="text-xs font-bold text-slate-700">
              Pega el JSON o sube un archivo `.json`
            </label>
            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
            >
              <Upload className="w-3.5 h-3.5" />
              Cargar archivo .json
            </button>
            <input
              ref={fileRef}
              type="file"
              accept=".json,application/json"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void handleFilePick(file);
                e.target.value = '';
              }}
            />
          </div>

          <textarea
            rows={10}
            value={rawJsonText}
            onChange={(e) => {
              setRawJsonText(e.target.value);
              setPreview(null);
            }}
            placeholder='{"schema_version": "1.0", "profile": {...}, "units": [...]}'
            className="w-full rounded-xl border border-slate-300 p-3 font-mono text-[11px] text-slate-800 bg-slate-50 focus:bg-white focus:border-[#0d3471] focus:outline-none"
          />

          {parseError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
              <span>{parseError}</span>
            </div>
          )}

          {preview && !preview.valid && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 space-y-1">
              <p className="text-xs font-bold text-rose-900">
                Errores de esquema ({preview.validation_errors.length}):
              </p>
              <ul className="list-disc pl-5 text-[11px] text-rose-800 space-y-0.5">
                {preview.validation_errors.slice(0, 10).map((err, idx) => (
                  <li key={idx}>{err}</li>
                ))}
              </ul>
            </div>
          )}

          {preview && preview.valid && preview.diff_preview && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 space-y-2">
              <div className="flex items-center gap-2 text-emerald-900 font-bold text-xs">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                Validación OK — Vista previa de cambios en BD ({preview.diff_preview.profile_code})
              </div>
              <div className="grid grid-cols-3 gap-2 text-[11px]">
                <div className="bg-white rounded-lg p-2 border border-emerald-100">
                  <span className="text-slate-500 block">Perfil</span>
                  <strong className="text-slate-900 capitalize">
                    {preview.diff_preview.profile_action}
                  </strong>
                </div>
                <div className="bg-white rounded-lg p-2 border border-emerald-100">
                  <span className="text-slate-500 block">Unidades</span>
                  <strong className="text-slate-900">
                    +{preview.diff_preview.units_to_create} ~
                    {preview.diff_preview.units_to_update} =
                    {preview.diff_preview.units_unchanged}
                  </strong>
                </div>
                <div className="bg-white rounded-lg p-2 border border-emerald-100">
                  <span className="text-slate-500 block">Ítems</span>
                  <strong className="text-slate-900">
                    +{preview.diff_preview.items_to_create} ~
                    {preview.diff_preview.items_to_update} =
                    {preview.diff_preview.items_unchanged}
                  </strong>
                </div>
              </div>
            </div>
          )}

          <div className="pt-3 border-t border-slate-200 flex items-center justify-end gap-2.5">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="button"
              disabled={isLoading || !rawJsonText.trim()}
              onClick={() => void runImport(true)}
              className="px-4 py-2 rounded-xl text-xs font-bold border border-[#0d3471] text-[#0d3471] hover:bg-[#0d3471]/5 disabled:opacity-50 cursor-pointer"
            >
              {isLoading ? 'Validando...' : 'Validar (Dry-Run)'}
            </button>
            <button
              type="button"
              disabled={isLoading || !preview?.valid}
              onClick={() => void runImport(false)}
              className="px-4 py-2 rounded-xl text-xs font-bold bg-emerald-600 text-white hover:bg-emerald-700 disabled:opacity-50 cursor-pointer"
            >
              Confirmar e importar en BD
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
