import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowDown,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Code2,
  Download,
  Layers,
  Lock,
  Plus,
  Save,
  Settings2,
  Trash2,
  X,
} from 'lucide-react';
import { curriculumAdminApi } from '../api/curriculumAdminApi';
import {
  getSeasonMeta,
  normalizeSeasonTag,
  SEASONAL_CATALOG,
} from '../../homework/utils/seasonalUtils';
import type {
  AllowedArchetype,
  CurriculumHintLanguage,
  CurriculumItemSeed,
  CurriculumItemType,
  CurriculumProfileEditorResponse,
  CurriculumProfileManualUpdateResponse,
  CurriculumSeasonTag,
  CurriculumSeed,
  CurriculumUnitSeed,
  CurriculumUnitType,
} from '../types/curriculumIngest';

const UNIT_TYPE_OPTIONS: { value: CurriculumUnitType; label: string }[] = [
  { value: 'book', label: 'Booklet / Libro' },
  { value: 'bridging', label: 'Bridging' },
  { value: 'phonics', label: 'Phonics' },
  { value: 'festivity', label: 'Festividad' },
  { value: 'summer_review', label: 'Summer Review' },
];

const SEASON_TAG_OPTIONS: { value: string; label: string }[] = [
  { value: '', label: 'Ninguna (contenido regular)' },
  ...SEASONAL_CATALOG.map((entry) => ({
    value: entry.tag,
    label: `${entry.emoji} ${entry.label} (${entry.defaultTerm === 4 ? 'Summer' : `T${entry.defaultTerm}`})`,
  })),
];

const ITEM_TYPE_OPTIONS: { value: CurriculumItemType; label: string }[] = [
  { value: 'vocabulary', label: 'Vocabulario' },
  { value: 'grammar', label: 'Gramática' },
  { value: 'bridging', label: 'Bridging' },
  { value: 'phonics', label: 'Phonics' },
  { value: 'reading_writing', label: 'Reading & Writing' },
  { value: 'listening', label: 'Listening' },
];

const HINT_LANGUAGE_OPTIONS: { value: CurriculumHintLanguage; label: string }[] = [
  { value: 'es', label: 'Español (recomendado Primaria)' },
  { value: 'bilingual', label: 'Bilingüe (ES + EN)' },
  { value: 'en', label: 'Inglés (Teens / niveles altos)' },
];

const ALL_ARCHETYPES: { value: AllowedArchetype; label: string }[] = [
  { value: 'multiple_choice', label: 'Opción múltiple' },
  { value: 'dialogue_response', label: 'Respuesta en diálogo' },
  { value: 'fill_blank_bank', label: 'Rellenar con banco' },
  { value: 'word_unscramble', label: 'Ordenar palabras' },
  { value: 'bucket_sort', label: 'Clasificar en columnas' },
  { value: 'short_text_cloze', label: 'Texto breve con huecos' },
  { value: 'phonics_sound_match', label: 'Phonics (sonido)' },
];

type BandKey = 'support' | 'core' | 'plus';

function toStringList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((v) => (typeof v === 'string' ? v : JSON.stringify(v)));
}

function getBandRuleText(rules: Record<string, unknown>, band: BandKey): string {
  const val = rules[band];
  if (typeof val === 'string') return val;
  if (val === undefined || val === null) return '';
  return JSON.stringify(val, null, 2);
}

interface ChipListEditorProps {
  label: string;
  items: string[];
  placeholder: string;
  onChange: (next: string[]) => void;
}

const ChipListEditor: React.FC<ChipListEditorProps> = ({
  label,
  items,
  placeholder,
  onChange,
}) => {
  const [draft, setDraft] = useState('');

  const handleAdd = () => {
    const trimmed = draft.trim();
    if (!trimmed) return;
    if (!items.includes(trimmed)) {
      onChange([...items, trimmed]);
    }
    setDraft('');
  };

  return (
    <div className="space-y-1.5">
      <label className="block text-[11px] font-bold text-slate-600">{label}</label>
      <div className="flex flex-wrap gap-1.5">
        {items.map((entry, idx) => (
          <span
            key={`${entry}-${idx}`}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-slate-100 text-slate-800 text-[11px] border border-slate-200"
          >
            <span className="max-w-[260px] truncate">{entry}</span>
            <button
              type="button"
              onClick={() => onChange(items.filter((_, i) => i !== idx))}
              className="text-slate-400 hover:text-rose-600 cursor-pointer"
              aria-label={`Eliminar ${entry}`}
            >
              <X className="w-3 h-3" />
            </button>
          </span>
        ))}
      </div>
      <div className="flex gap-1.5">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault();
              handleAdd();
            }
          }}
          placeholder={placeholder}
          className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#0d3471] focus:outline-none"
        />
        <button
          type="button"
          onClick={handleAdd}
          className="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700 cursor-pointer"
        >
          Añadir
        </button>
      </div>
    </div>
  );
};

export interface PublishedCurriculumEditorProps {
  editorData: CurriculumProfileEditorResponse;
  onSaved?: (result: CurriculumProfileManualUpdateResponse) => void;
}

export const PublishedCurriculumEditor: React.FC<
  PublishedCurriculumEditorProps
> = ({ editorData, onSaved }) => {
  const [draft, setDraft] = useState<CurriculumSeed>(editorData.seed_json);
  const [existingUnitCodes, setExistingUnitCodes] = useState<string[]>(
    editorData.existing_unit_codes,
  );
  const [existingItemCodes, setExistingItemCodes] = useState<string[]>(
    editorData.existing_item_codes,
  );
  const [protectedUnitCodes, setProtectedUnitCodes] = useState<string[]>(
    editorData.protected_unit_codes,
  );
  const [protectedItemCodes, setProtectedItemCodes] = useState<string[]>(
    editorData.protected_item_codes,
  );

  const [dirty, setDirty] = useState(false);
  const [activeTab, setActiveTab] = useState<'visual' | 'json'>('visual');
  const [showProfileMeta, setShowProfileMeta] = useState(false);
  const [rawJsonText, setRawJsonText] = useState(() =>
    JSON.stringify(editorData.seed_json, null, 2),
  );
  const [jsonSyntaxError, setJsonSyntaxError] = useState<string | null>(null);
  const [expandedUnits, setExpandedUnits] = useState<Record<string, boolean>>(() => {
    const firstCode = editorData.seed_json.units[0]?.code;
    return firstCode ? { [firstCode]: true } : {};
  });
  const [selectedBandByItem, setSelectedBandByItem] = useState<
    Record<string, BandKey>
  >({});

  const [isSaving, setIsSaving] = useState(false);
  const [saveSummary, setSaveSummary] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => {
    setDraft(editorData.seed_json);
    setExistingUnitCodes(editorData.existing_unit_codes);
    setExistingItemCodes(editorData.existing_item_codes);
    setProtectedUnitCodes(editorData.protected_unit_codes);
    setProtectedItemCodes(editorData.protected_item_codes);
    setRawJsonText(JSON.stringify(editorData.seed_json, null, 2));
    setJsonSyntaxError(null);
    setDirty(false);
  }, [editorData]);

  const existingUnitSet = useMemo(
    () => new Set(existingUnitCodes),
    [existingUnitCodes],
  );
  const existingItemSet = useMemo(
    () => new Set(existingItemCodes),
    [existingItemCodes],
  );
  const protectedUnitSet = useMemo(
    () => new Set(protectedUnitCodes),
    [protectedUnitCodes],
  );
  const protectedItemSet = useMemo(
    () => new Set(protectedItemCodes),
    [protectedItemCodes],
  );

  const allItemCodes = draft.units.flatMap((u) => u.items.map((i) => i.code));
  const allUnitCodes = draft.units.map((u) => u.code);

  const mutateDraft = (updater: (current: CurriculumSeed) => CurriculumSeed) => {
    setDraft((prev) => {
      const updated = updater(prev);
      setRawJsonText(JSON.stringify(updated, null, 2));
      setJsonSyntaxError(null);
      setDirty(true);
      setSaveSummary(null);
      setActionError(null);
      return updated;
    });
  };

  const handleSave = async () => {
    if (jsonSyntaxError) {
      setActionError('Corrige la sintaxis del JSON antes de guardar.');
      return;
    }
    setIsSaving(true);
    setActionError(null);
    setSaveSummary(null);
    try {
      const res = await curriculumAdminApi.updatePublishedProfile(
        editorData.profile_id,
        draft,
        true,
      );
      setDraft(res.seed_json);
      setRawJsonText(JSON.stringify(res.seed_json, null, 2));
      setExistingUnitCodes(res.seed_json.units.map((u) => u.code));
      setExistingItemCodes(
        res.seed_json.units.flatMap((u) => u.items.map((i) => i.code)),
      );
      setProtectedUnitCodes(res.protected_unit_codes);
      setProtectedItemCodes(res.protected_item_codes);
      setDirty(false);

      const r = res.load_report;
      const parts: string[] = [];
      if (r.profile_action === 'updated') parts.push('perfil actualizado');
      if (r.units_created > 0) parts.push(`+${r.units_created} u. creadas`);
      if (r.units_updated > 0) parts.push(`${r.units_updated} u. actualizadas`);
      if (res.deleted_unit_codes.length > 0)
        parts.push(`${res.deleted_unit_codes.length} u. eliminadas`);
      if (r.items_created > 0) parts.push(`+${r.items_created} ítems creados`);
      if (r.items_updated > 0) parts.push(`${r.items_updated} ítems actualizados`);
      if (res.deleted_item_codes.length > 0)
        parts.push(`${res.deleted_item_codes.length} ítems eliminados`);

      setSaveSummary(
        parts.length > 0
          ? `Cambios guardados en el currículo (${parts.join(', ')}).`
          : 'Currículo guardado sin cambios pendientes.',
      );
      onSaved?.(res);
    } catch (err) {
      setActionError(
        err instanceof Error
          ? err.message
          : 'No se pudieron guardar los cambios del currículo.',
      );
    } finally {
      setIsSaving(false);
    }
  };

  const handleDownloadJson = () => {
    const content = JSON.stringify(draft, null, 2);
    const blob = new Blob([content + '\n'], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${draft.profile.code.toLowerCase()}_curriculum.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Profile metadata helpers
  const updateProfileField = <K extends keyof CurriculumSeed['profile']>(
    key: K,
    value: CurriculumSeed['profile'][K],
  ) => {
    mutateDraft((cur) => ({
      ...cur,
      profile: { ...cur.profile, [key]: value },
    }));
  };

  const toggleArchetype = (arch: AllowedArchetype) => {
    mutateDraft((cur) => {
      const exists = cur.profile.allowed_archetypes.includes(arch);
      const next = exists
        ? cur.profile.allowed_archetypes.filter((a) => a !== arch)
        : [...cur.profile.allowed_archetypes, arch];
      if (next.length === 0) return cur;
      return {
        ...cur,
        profile: { ...cur.profile, allowed_archetypes: next },
      };
    });
  };

  // Unit mutations
  const updateUnit = (
    unitIdx: number,
    updater: (unit: CurriculumUnitSeed) => CurriculumUnitSeed,
  ) => {
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, idx) => (idx === unitIdx ? updater(u) : u)),
    }));
  };

  const moveUnit = (unitIdx: number, dir: -1 | 1) => {
    const target = unitIdx + dir;
    if (target < 0 || target >= draft.units.length) return;
    mutateDraft((cur) => {
      const next = [...cur.units];
      const [moved] = next.splice(unitIdx, 1);
      next.splice(target, 0, moved);
      return {
        ...cur,
        units: next.map((u, idx) => ({ ...u, sort_order: idx + 1 })),
      };
    });
  };

  const addUnit = () => {
    const prefix = draft.profile.code.replace(/[^A-Z0-9]/g, '') || 'CURR';
    let num = draft.units.length + 1;
    let code = `${prefix}-U${num}`;
    while (allUnitCodes.includes(code)) {
      num += 1;
      code = `${prefix}-U${num}`;
    }
    let itemCode = `${code}-VOC-1`;
    let itemNum = 1;
    while (allItemCodes.includes(itemCode)) {
      itemNum += 1;
      itemCode = `${code}-VOC-${itemNum}`;
    }
    const newUnit: CurriculumUnitSeed = {
      code,
      title: `Unit ${num}: Nuevo tema`,
      unit_type: 'book',
      term: 1,
      season_tag: null,
      sort_order: draft.units.length + 1,
      paired_unit_code: null,
      items: [
        {
          code: itemCode,
          title: 'Nuevo contenido curricular',
          item_type: 'vocabulary',
          target_content: { vocabulary: [], structures: [] },
          common_traps: [],
          scaffolding_rules: { support: '', core: '', plus: '' },
          few_shot_examples: [],
          recycles_item_codes: [],
          sort_order: 1,
        },
      ],
    };
    mutateDraft((cur) => ({ ...cur, units: [...cur.units, newUnit] }));
    setExpandedUnits((prev) => ({ ...prev, [code]: true }));
  };

  const deleteUnit = (unitIdx: number) => {
    const unit = draft.units[unitIdx];
    if (!unit || protectedUnitSet.has(unit.code)) return;
    if (draft.units.length <= 1) {
      setActionError('Un currículo publicado debe conservar al menos una unidad.');
      return;
    }
    const removedItemCodes = new Set(unit.items.map((i) => i.code));
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units
        .filter((_, idx) => idx !== unitIdx)
        .map((u, idx) => ({
          ...u,
          paired_unit_code:
            u.paired_unit_code === unit.code ? null : u.paired_unit_code,
          sort_order: idx + 1,
          items: u.items.map((item) => ({
            ...item,
            recycles_item_codes: item.recycles_item_codes.filter(
              (c) => !removedItemCodes.has(c),
            ),
          })),
        })),
    }));
  };

  // Item mutations
  const updateItem = (
    unitIdx: number,
    itemIdx: number,
    updater: (item: CurriculumItemSeed) => CurriculumItemSeed,
  ) => {
    updateUnit(unitIdx, (u) => ({
      ...u,
      items: u.items.map((it, idx) => (idx === itemIdx ? updater(it) : it)),
    }));
  };

  const moveItem = (unitIdx: number, itemIdx: number, dir: -1 | 1) => {
    const unit = draft.units[unitIdx];
    const target = itemIdx + dir;
    if (!unit || target < 0 || target >= unit.items.length) return;
    updateUnit(unitIdx, (u) => {
      const next = [...u.items];
      const [moved] = next.splice(itemIdx, 1);
      next.splice(target, 0, moved);
      return {
        ...u,
        items: next.map((it, idx) => ({ ...it, sort_order: idx + 1 })),
      };
    });
  };

  const addItem = (unitIdx: number) => {
    const unit = draft.units[unitIdx];
    if (!unit) return;
    let num = unit.items.length + 1;
    let code = `${unit.code}-ITEM-${num}`;
    while (allItemCodes.includes(code)) {
      num += 1;
      code = `${unit.code}-ITEM-${num}`;
    }
    const newItem: CurriculumItemSeed = {
      code,
      title: 'Nuevo ítem curricular',
      item_type: 'vocabulary',
      target_content: { vocabulary: [], structures: [] },
      common_traps: [],
      scaffolding_rules: { support: '', core: '', plus: '' },
      few_shot_examples: [],
      recycles_item_codes: [],
      sort_order: unit.items.length + 1,
    };
    updateUnit(unitIdx, (u) => ({ ...u, items: [...u.items, newItem] }));
  };

  const deleteItem = (unitIdx: number, itemIdx: number) => {
    const unit = draft.units[unitIdx];
    const item = unit?.items[itemIdx];
    if (!unit || !item || protectedItemSet.has(item.code)) return;
    if (unit.items.length <= 1) {
      setActionError(
        `La unidad "${unit.code}" debe conservar al menos 1 ítem. Si quieres quitarla completa, elimina la unidad.`,
      );
      return;
    }
    mutateDraft((cur) => ({
      ...cur,
      units: cur.units.map((u, uIdx) => ({
        ...u,
        items: u.items
          .filter((_, idx) => !(uIdx === unitIdx && idx === itemIdx))
          .map((it, idx) => ({
            ...it,
            sort_order: idx + 1,
            recycles_item_codes: it.recycles_item_codes.filter(
              (c) => c !== item.code,
            ),
          })),
      })),
    }));
  };

  const handleRawJsonChange = (value: string) => {
    setRawJsonText(value);
    setDirty(true);
    setSaveSummary(null);
    try {
      const parsed = JSON.parse(value) as CurriculumSeed;
      if (parsed && parsed.profile && Array.isArray(parsed.units)) {
        setDraft(parsed);
        setJsonSyntaxError(null);
      } else {
        setJsonSyntaxError(
          'El JSON debe incluir las claves "profile" y "units".',
        );
      }
    } catch (err) {
      setJsonSyntaxError(
        err instanceof Error ? err.message : 'Error de sintaxis JSON',
      );
    }
  };

  const totalItems = draft.units.reduce((sum, u) => sum + u.items.length, 0);

  return (
    <div className="space-y-4">
      {/* Header Banner */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center px-2.5 py-0.5 rounded-md font-mono text-xs font-bold bg-[#0d3471]/10 text-[#0d3471]">
                {draft.profile.code}
              </span>
              <span className="px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-sky-50 text-sky-800 border border-sky-200">
                {draft.profile.cefr_level}
              </span>
              <span className="text-[11px] text-slate-500">
                {draft.units.length} unidades · {totalItems} ítems
              </span>
              {dirty && (
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800">
                  Cambios sin guardar
                </span>
              )}
            </div>
            <h2 className="text-base font-extrabold text-slate-900 mt-1.5">
              Edición manual: {draft.profile.name}
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Modifica libremente metadatos, unidades, vocabulario, estructuras,
              errores frecuentes y scaffolding. Los ítems ya usados en partes
              semanales pueden editarse pero están protegidos frente a borrado.
            </p>
          </div>

          <button
            type="button"
            onClick={() => setShowProfileMeta((prev) => !prev)}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-bold border border-slate-300 bg-slate-50 hover:bg-slate-100 text-slate-700 cursor-pointer"
          >
            <Settings2 className="w-3.5 h-3.5 text-[#0d3471]" />
            {showProfileMeta
              ? 'Ocultar configuración del perfil'
              : 'Configuración del perfil'}
          </button>
        </div>

        {/* Collapsible Profile Metadata Form */}
        {showProfileMeta && (
          <div className="pt-4 border-t border-slate-100 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div className="md:col-span-2">
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Nombre del currículo
                </label>
                <input
                  type="text"
                  value={draft.profile.name}
                  onChange={(e) => updateProfileField('name', e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-[#0d3471] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Nivel CEFR / Cambridge
                </label>
                <input
                  type="text"
                  value={draft.profile.cefr_level}
                  onChange={(e) =>
                    updateProfileField('cefr_level', e.target.value)
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-[#0d3471] focus:outline-none"
                />
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-6 gap-3">
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Edad mín.
                </label>
                <input
                  type="number"
                  min={3}
                  max={99}
                  value={draft.profile.age_min}
                  onChange={(e) =>
                    updateProfileField(
                      'age_min',
                      Math.max(3, Number(e.target.value) || 3),
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Edad máx.
                </label>
                <input
                  type="number"
                  min={3}
                  max={99}
                  value={draft.profile.age_max}
                  onChange={(e) =>
                    updateProfileField(
                      'age_max',
                      Math.max(draft.profile.age_min, Number(e.target.value) || 3),
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Minutos/día
                </label>
                <input
                  type="number"
                  min={3}
                  max={60}
                  value={draft.profile.session_minutes_target}
                  onChange={(e) =>
                    updateProfileField(
                      'session_minutes_target',
                      Math.max(1, Number(e.target.value) || 10),
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Ej. diarios
                </label>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={draft.profile.exercises_per_daily_pack}
                  onChange={(e) =>
                    updateProfileField(
                      'exercises_per_daily_pack',
                      Math.max(1, Number(e.target.value) || 7),
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Ej. Viernes
                </label>
                <input
                  type="number"
                  min={1}
                  max={15}
                  value={draft.profile.exercises_per_friday_quiz}
                  onChange={(e) =>
                    updateProfileField(
                      'exercises_per_friday_quiz',
                      Math.max(1, Number(e.target.value) || 10),
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-bold text-slate-600 mb-1">
                  Idioma pistas
                </label>
                <select
                  value={draft.profile.hint_language ?? 'es'}
                  onChange={(e) =>
                    updateProfileField(
                      'hint_language',
                      e.target.value as CurriculumHintLanguage,
                    )
                  }
                  className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs bg-white"
                >
                  {HINT_LANGUAGE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-[11px] font-bold text-slate-600">
                Arquetipos de ejercicio permitidos
              </label>
              <div className="flex flex-wrap gap-1.5">
                {ALL_ARCHETYPES.map((arch) => {
                  const checked = draft.profile.allowed_archetypes.includes(
                    arch.value,
                  );
                  return (
                    <button
                      key={arch.value}
                      type="button"
                      onClick={() => toggleArchetype(arch.value)}
                      className={`px-2.5 py-1 rounded-full text-[11px] font-semibold border cursor-pointer transition-colors ${
                        checked
                          ? 'bg-[#0d3471] text-white border-[#0d3471]'
                          : 'bg-white text-slate-600 border-slate-300 hover:bg-slate-50'
                      }`}
                    >
                      {arch.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-600 mb-1">
                Directrices de tono e inglés británico
              </label>
              <textarea
                rows={2}
                value={draft.profile.tone_guidelines}
                onChange={(e) =>
                  updateProfileField('tone_guidelines', e.target.value)
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-800 focus:border-[#0d3471] focus:outline-none"
              />
            </div>
          </div>
        )}
      </div>

      {/* Feedback Alerts */}
      {saveSummary && (
        <div
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 font-semibold flex items-center gap-2"
        >
          <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
          <span>{saveSummary}</span>
        </div>
      )}

      {actionError && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800 font-semibold flex items-start gap-2"
        >
          <AlertTriangle className="w-4 h-4 text-rose-600 flex-shrink-0 mt-0.5" />
          <span className="flex-1">{actionError}</span>
        </div>
      )}

      {/* Editor Tabs */}
      <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs">
        <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
          <div className="inline-flex rounded-xl bg-slate-200/70 p-1">
            <button
              type="button"
              onClick={() => setActiveTab('visual')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                activeTab === 'visual'
                  ? 'bg-white text-[#0d3471] shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              Editor visual ({draft.units.length} unidades)
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('json')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-bold cursor-pointer ${
                activeTab === 'json'
                  ? 'bg-white text-[#0d3471] shadow-xs'
                  : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Code2 className="w-3.5 h-3.5" />
              JSON avanzado
            </button>
          </div>

          {activeTab === 'visual' && (
            <button
              type="button"
              onClick={addUnit}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-[#0d3471] text-white hover:bg-[#092754] cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              Añadir unidad
            </button>
          )}
        </div>

        {/* Tab 1: Visual Editor */}
        {activeTab === 'visual' ? (
          <div className="p-4 space-y-3">
            {draft.units.map((unit, uIdx) => {
              const isExpanded = Boolean(expandedUnits[unit.code]);
              const isExistingUnit = existingUnitSet.has(unit.code);
              const isProtectedUnit = protectedUnitSet.has(unit.code);

              return (
                <div
                  key={`${unit.code}-${uIdx}`}
                  className="rounded-xl border border-slate-200 bg-white overflow-hidden"
                >
                  {/* Unit Header */}
                  <div className="px-4 py-3 bg-slate-50/80 border-b border-slate-100 flex flex-wrap items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedUnits((prev) => ({
                          ...prev,
                          [unit.code]: !prev[unit.code],
                        }))
                      }
                      className="flex items-center gap-2 text-left min-w-0 flex-1 cursor-pointer"
                    >
                      {isExpanded ? (
                        <ChevronDown className="w-4 h-4 text-slate-400 flex-shrink-0" />
                      ) : (
                        <ChevronRight className="w-4 h-4 text-slate-400 flex-shrink-0" />
                      )}
                      <span className="font-mono text-[11px] font-bold px-2 py-0.5 rounded bg-[#0d3471]/10 text-[#0d3471]">
                        {unit.code}
                      </span>
                      <span className="text-xs font-bold text-slate-900 truncate">
                        {unit.title}
                      </span>
                      <span className="text-[11px] text-slate-500 flex-shrink-0">
                        · T{unit.term} · {unit.unit_type} · {unit.items.length}{' '}
                        ítems
                      </span>
                      {isProtectedUnit && (
                        <span
                          title="Contiene ítems ya utilizados en partes semanales (editable, no borrable)"
                          className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-200 flex-shrink-0"
                        >
                          <Lock className="w-2.5 h-2.5" />
                          En uso
                        </span>
                      )}
                    </button>

                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        disabled={uIdx === 0}
                        onClick={() => moveUnit(uIdx, -1)}
                        aria-label="Subir unidad"
                        className="p-1 rounded hover:bg-slate-200 text-slate-500 disabled:opacity-30 cursor-pointer"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={uIdx === draft.units.length - 1}
                        onClick={() => moveUnit(uIdx, 1)}
                        aria-label="Bajar unidad"
                        className="p-1 rounded hover:bg-slate-200 text-slate-500 disabled:opacity-30 cursor-pointer"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={isProtectedUnit}
                        title={
                          isProtectedUnit
                            ? 'No se puede eliminar porque contiene ítems usados en partes semanales'
                            : 'Eliminar unidad'
                        }
                        onClick={() => deleteUnit(uIdx)}
                        aria-label="Eliminar unidad"
                        className="p-1 rounded hover:bg-rose-100 text-slate-500 hover:text-rose-700 disabled:opacity-30 cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>

                  {/* Expanded Unit Body */}
                  {isExpanded && (
                    <div className="p-4 space-y-4">
                      <div className="grid grid-cols-1 md:grid-cols-12 gap-3">
                        <div className="md:col-span-3">
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Código unidad {isExistingUnit && '(en BD)'}
                          </label>
                          <input
                            type="text"
                            value={unit.code}
                            disabled={isExistingUnit}
                            onChange={(e) =>
                              updateUnit(uIdx, (u) => ({
                                ...u,
                                code: e.target.value
                                  .toUpperCase()
                                  .replace(/[^A-Z0-9_-]/g, ''),
                              }))
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-mono disabled:bg-slate-100 disabled:text-slate-500"
                          />
                        </div>
                        <div className="md:col-span-5">
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Título de la unidad
                          </label>
                          <input
                            type="text"
                            value={unit.title}
                            onChange={(e) =>
                              updateUnit(uIdx, (u) => ({
                                ...u,
                                title: e.target.value,
                              }))
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                          />
                        </div>
                        <div className="md:col-span-2">
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Tipo
                          </label>
                          <select
                            value={unit.unit_type}
                            onChange={(e) => {
                              const nextType = e.target.value as CurriculumUnitType;
                              updateUnit(uIdx, (u) => {
                                if (nextType === 'summer_review') {
                                  return {
                                    ...u,
                                    unit_type: nextType,
                                    term: 4,
                                    season_tag: 'summer',
                                  };
                                }
                                if (nextType === 'festivity') {
                                  const nextTag =
                                    u.season_tag && u.season_tag !== 'summer'
                                      ? u.season_tag
                                      : 'christmas';
                                  const meta = getSeasonMeta(nextTag);
                                  return {
                                    ...u,
                                    unit_type: nextType,
                                    term:
                                      u.term === 4 ? meta.defaultTerm : u.term,
                                    season_tag: nextTag,
                                  };
                                }
                                return {
                                  ...u,
                                  unit_type: nextType,
                                  term: u.term === 4 ? 3 : u.term,
                                  season_tag: null,
                                };
                              });
                            }}
                            className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs bg-white"
                          >
                            {UNIT_TYPE_OPTIONS.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="md:col-span-2">
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Trimestre
                          </label>
                          <select
                            value={unit.term}
                            onChange={(e) =>
                              updateUnit(uIdx, (u) => ({
                                ...u,
                                term: Number(e.target.value),
                              }))
                            }
                            className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs bg-white"
                          >
                            <option value={1}>T1</option>
                            <option value={2}>T2</option>
                            <option value={3}>T3</option>
                            <option value={4}>T4 (Summer)</option>
                          </select>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Festividad / Vacación (tab anidada)
                          </label>
                          <div className="flex gap-1.5">
                            <select
                              value={
                                unit.season_tag &&
                                !SEASON_TAG_OPTIONS.some(
                                  (opt) => opt.value === unit.season_tag,
                                )
                                  ? '__custom__'
                                  : (unit.season_tag ?? '')
                              }
                              onChange={(e) => {
                                const val = e.target.value;
                                if (val === '__custom__') {
                                  const custom =
                                    normalizeSeasonTag(unit.title) ?? 'festivity';
                                  updateUnit(uIdx, (u) => ({
                                    ...u,
                                    unit_type: 'festivity',
                                    term: u.term === 4 ? 1 : u.term,
                                    season_tag: custom,
                                  }));
                                  return;
                                }
                                if (!val) {
                                  updateUnit(uIdx, (u) => ({
                                    ...u,
                                    season_tag: null,
                                    unit_type:
                                      u.unit_type === 'festivity' ||
                                      u.unit_type === 'summer_review'
                                        ? 'book'
                                        : u.unit_type,
                                    term: u.term === 4 ? 3 : u.term,
                                  }));
                                  return;
                                }
                                const meta = getSeasonMeta(val);
                                updateUnit(uIdx, (u) => ({
                                  ...u,
                                  season_tag: meta.tag,
                                  unit_type:
                                    meta.tag === 'summer'
                                      ? 'summer_review'
                                      : 'festivity',
                                  term: meta.defaultTerm,
                                }));
                              }}
                              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                            >
                              {SEASON_TAG_OPTIONS.map((opt) => (
                                <option key={opt.value} value={opt.value}>
                                  {opt.label}
                                </option>
                              ))}
                              <option value="__custom__">
                                🎉 Otra festividad (personalizada)...
                              </option>
                            </select>
                            {unit.season_tag &&
                              !SEASON_TAG_OPTIONS.some(
                                (opt) => opt.value === unit.season_tag,
                              ) && (
                                <input
                                  type="text"
                                  value={unit.season_tag}
                                  placeholder="ej. diwali"
                                  onChange={(e) =>
                                    updateUnit(uIdx, (u) => ({
                                      ...u,
                                      unit_type: 'festivity',
                                      season_tag:
                                        normalizeSeasonTag(e.target.value) ??
                                        e.target.value.toLowerCase(),
                                    }))
                                  }
                                  className="w-36 rounded-lg border border-slate-300 px-2 py-1.5 text-xs font-mono"
                                />
                              )}
                          </div>
                        </div>
                        <div>
                          <label className="block text-[11px] font-bold text-slate-600 mb-1">
                            Unidad emparejada (opcional)
                          </label>
                          <select
                            value={unit.paired_unit_code ?? ''}
                            onChange={(e) =>
                              updateUnit(uIdx, (u) => ({
                                ...u,
                                paired_unit_code: e.target.value || null,
                              }))
                            }
                            className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white"
                          >
                            <option value="">Ninguna</option>
                            {allUnitCodes
                              .filter((code) => code !== unit.code)
                              .map((code) => (
                                <option key={code} value={code}>
                                  {code}
                                </option>
                              ))}
                          </select>
                        </div>
                      </div>

                      {/* Items List */}
                      <div className="space-y-3 pt-2 border-t border-slate-100">
                        <div className="flex items-center justify-between">
                          <h4 className="text-xs font-bold text-slate-700">
                            Ítems curriculares ({unit.items.length})
                          </h4>
                          <button
                            type="button"
                            onClick={() => addItem(uIdx)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold bg-sky-50 text-[#0d3471] border border-sky-200 hover:bg-sky-100 cursor-pointer"
                          >
                            <Plus className="w-3 h-3" />
                            Añadir ítem
                          </button>
                        </div>

                        {unit.items.map((item, iIdx) => {
                          const isExistingItem = existingItemSet.has(item.code);
                          const isProtectedItem = protectedItemSet.has(item.code);
                          const activeBand: BandKey =
                            selectedBandByItem[item.code] ?? 'core';
                          const vocabList = toStringList(
                            item.target_content?.vocabulary,
                          );
                          const structuresList = toStringList(
                            item.target_content?.structures,
                          );
                          const trapsList = toStringList(item.common_traps);

                          return (
                            <div
                              key={`${item.code}-${iIdx}`}
                              className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 space-y-3"
                            >
                              <div className="flex flex-wrap items-center justify-between gap-2">
                                <div className="flex items-center gap-2">
                                  <span className="font-mono text-[11px] font-bold text-slate-700">
                                    {item.code}
                                  </span>
                                  {isProtectedItem && (
                                    <span
                                      title="Usado en partes semanales o historial (puedes editarlo, no eliminarlo)"
                                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-200"
                                    >
                                      <Lock className="w-2.5 h-2.5" />
                                      En uso
                                    </span>
                                  )}
                                </div>
                                <div className="flex items-center gap-1">
                                  <button
                                    type="button"
                                    disabled={iIdx === 0}
                                    onClick={() => moveItem(uIdx, iIdx, -1)}
                                    aria-label="Subir ítem"
                                    className="p-1 rounded hover:bg-slate-200 text-slate-500 disabled:opacity-30 cursor-pointer"
                                  >
                                    <ArrowUp className="w-3.5 h-3.5" />
                                  </button>
                                  <button
                                    type="button"
                                    disabled={iIdx === unit.items.length - 1}
                                    onClick={() => moveItem(uIdx, iIdx, 1)}
                                    aria-label="Bajar ítem"
                                    className="p-1 rounded hover:bg-slate-200 text-slate-500 disabled:opacity-30 cursor-pointer"
                                  >
                                    <ArrowDown className="w-3.5 h-3.5" />
                                  </button>
                                  <button
                                    type="button"
                                    disabled={isProtectedItem}
                                    title={
                                      isProtectedItem
                                        ? 'Ítem en uso en partes semanales (no eliminable)'
                                        : 'Eliminar ítem'
                                    }
                                    onClick={() => deleteItem(uIdx, iIdx)}
                                    aria-label="Eliminar ítem"
                                    className="p-1 rounded hover:bg-rose-100 text-slate-500 hover:text-rose-700 disabled:opacity-30 cursor-pointer"
                                  >
                                    <Trash2 className="w-3.5 h-3.5" />
                                  </button>
                                </div>
                              </div>

                              <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5">
                                <div className="md:col-span-3">
                                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                    Código ítem
                                  </label>
                                  <input
                                    type="text"
                                    value={item.code}
                                    disabled={isExistingItem}
                                    onChange={(e) =>
                                      updateItem(uIdx, iIdx, (it) => ({
                                        ...it,
                                        code: e.target.value
                                          .toUpperCase()
                                          .replace(/[^A-Z0-9_-]/g, ''),
                                      }))
                                    }
                                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono disabled:bg-slate-100 disabled:text-slate-500"
                                  />
                                </div>
                                <div className="md:col-span-6">
                                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                    Título visible en checklist
                                  </label>
                                  <input
                                    type="text"
                                    value={item.title}
                                    onChange={(e) =>
                                      updateItem(uIdx, iIdx, (it) => ({
                                        ...it,
                                        title: e.target.value,
                                      }))
                                    }
                                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                                  />
                                </div>
                                <div className="md:col-span-3">
                                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                                    Tipo pedagógico
                                  </label>
                                  <select
                                    value={item.item_type}
                                    onChange={(e) =>
                                      updateItem(uIdx, iIdx, (it) => ({
                                        ...it,
                                        item_type: e.target
                                          .value as CurriculumItemType,
                                      }))
                                    }
                                    className="w-full rounded-lg border border-slate-300 bg-white px-2 py-1.5 text-xs"
                                  >
                                    {ITEM_TYPE_OPTIONS.map((opt) => (
                                      <option key={opt.value} value={opt.value}>
                                        {opt.label}
                                      </option>
                                    ))}
                                  </select>
                                </div>
                              </div>

                              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                                <ChipListEditor
                                  label="Vocabulario objetivo"
                                  items={vocabList}
                                  placeholder="Añadir palabra o expresión..."
                                  onChange={(next) =>
                                    updateItem(uIdx, iIdx, (it) => ({
                                      ...it,
                                      target_content: {
                                        ...it.target_content,
                                        vocabulary: next,
                                      },
                                    }))
                                  }
                                />
                                <ChipListEditor
                                  label="Estructuras gramaticales"
                                  items={structuresList}
                                  placeholder="Añadir estructura..."
                                  onChange={(next) =>
                                    updateItem(uIdx, iIdx, (it) => ({
                                      ...it,
                                      target_content: {
                                        ...it.target_content,
                                        structures: next,
                                      },
                                    }))
                                  }
                                />
                              </div>

                              <ChipListEditor
                                label="Errores frecuentes / trampas (common_traps)"
                                items={trapsList}
                                placeholder="Ej. Confundir mustn't con don't have to..."
                                onChange={(next) =>
                                  updateItem(uIdx, iIdx, (it) => ({
                                    ...it,
                                    common_traps: next,
                                  }))
                                }
                              />

                              {/* Scaffolding Rules */}
                              <div className="space-y-1.5">
                                <div className="flex items-center justify-between gap-2">
                                  <label className="text-[11px] font-bold text-slate-600">
                                    Scaffolding por banda pedagógica
                                  </label>
                                  <div className="inline-flex rounded-lg bg-slate-200/70 p-0.5">
                                    {(['support', 'core', 'plus'] as const).map(
                                      (band) => (
                                        <button
                                          key={band}
                                          type="button"
                                          onClick={() =>
                                            setSelectedBandByItem((prev) => ({
                                              ...prev,
                                              [item.code]: band,
                                            }))
                                          }
                                          className={`px-2 py-0.5 rounded-md text-[10px] font-bold uppercase cursor-pointer ${
                                            activeBand === band
                                              ? 'bg-white text-[#0d3471] shadow-2xs'
                                              : 'text-slate-600'
                                          }`}
                                        >
                                          {band}
                                        </button>
                                      ),
                                    )}
                                  </div>
                                </div>
                                <textarea
                                  rows={2}
                                  value={getBandRuleText(
                                    item.scaffolding_rules,
                                    activeBand,
                                  )}
                                  onChange={(e) =>
                                    updateItem(uIdx, iIdx, (it) => ({
                                      ...it,
                                      scaffolding_rules: {
                                        ...it.scaffolding_rules,
                                        [activeBand]: e.target.value,
                                      },
                                    }))
                                  }
                                  placeholder={`Instrucciones de diferenciación para banda ${activeBand}...`}
                                  className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                                />
                              </div>

                              {/* Recycled items */}
                              {allItemCodes.length > 1 && (
                                <div className="space-y-1">
                                  <label className="block text-[11px] font-bold text-slate-600">
                                    Recicla ítems previos (SRS)
                                  </label>
                                  <div className="flex flex-wrap gap-1 max-h-20 overflow-y-auto">
                                    {allItemCodes
                                      .filter((c) => c !== item.code)
                                      .map((code) => {
                                        const active =
                                          item.recycles_item_codes.includes(code);
                                        return (
                                          <button
                                            key={code}
                                            type="button"
                                            onClick={() =>
                                              updateItem(uIdx, iIdx, (it) => ({
                                                ...it,
                                                recycles_item_codes: active
                                                  ? it.recycles_item_codes.filter(
                                                      (x) => x !== code,
                                                    )
                                                  : [
                                                      ...it.recycles_item_codes,
                                                      code,
                                                    ],
                                              }))
                                            }
                                            className={`px-2 py-0.5 rounded font-mono text-[10px] border cursor-pointer ${
                                              active
                                                ? 'bg-[#0d3471] text-white border-[#0d3471]'
                                                : 'bg-white text-slate-600 border-slate-200 hover:border-slate-400'
                                            }`}
                                          >
                                            {code}
                                          </button>
                                        );
                                      })}
                                  </div>
                                </div>
                              )}
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        ) : (
          /* Tab 2: Advanced JSON */
          <div className="p-4 space-y-2">
            {jsonSyntaxError && (
              <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
                <strong>Error JSON:</strong> {jsonSyntaxError}
              </div>
            )}
            <textarea
              rows={24}
              value={rawJsonText}
              onChange={(e) => handleRawJsonChange(e.target.value)}
              spellCheck={false}
              className="w-full rounded-xl border border-slate-300 bg-slate-950 text-emerald-200 font-mono text-xs p-4 focus:outline-none focus:ring-2 focus:ring-[#0d3471]"
            />
          </div>
        )}
      </div>

      {/* Sticky Footer Action Bar */}
      <div className="sticky bottom-3 z-10 rounded-2xl border border-slate-200 bg-white/95 backdrop-blur px-4 py-3 shadow-lg flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={handleDownloadJson}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-slate-300 text-slate-700 hover:bg-slate-50 cursor-pointer"
        >
          <Download className="w-4 h-4" />
          Descargar JSON
        </button>

        <div className="flex items-center gap-2.5">
          {dirty && (
            <span className="text-[11px] font-semibold text-amber-700">
              Tienes cambios pendientes por guardar
            </span>
          )}
          <button
            type="button"
            disabled={isSaving || Boolean(jsonSyntaxError)}
            onClick={() => void handleSave()}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold bg-[#0d3471] hover:bg-[#092754] text-white shadow-sm disabled:opacity-50 cursor-pointer"
          >
            <Save className="w-4 h-4" />
            {isSaving ? 'Guardando...' : 'Guardar cambios en el currículo'}
          </button>
        </div>
      </div>
    </div>
  );
};
