import React from 'react';
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  Clock,
  Layers,
  Link2,
  Sparkles,
  Sun,
  Volume2,
} from 'lucide-react';
import type { CurriculumUnitTree, UnitType } from '../types/homework';
import { getSeasonMeta, resolveUnitSeasonTag } from '../utils/seasonalUtils';
import {
  formatPreviouslyCoveredLabel,
  getItemTypeLabel,
  getPriorCoveredWeeks,
  getUnitTypeLabel,
} from '../utils/treeUtils';

export interface CurriculumUnitAccordionProps {
  unit: CurriculumUnitTree;
  isExpanded: boolean;
  onToggleExpand: (unitId: string) => void;
  selectedItemIds: ReadonlySet<string>;
  onToggleItem: (itemId: string) => void;
  onToggleUnitItems: (unit: CurriculumUnitTree, selectAll: boolean) => void;
  activeWeekStartDate: string;
  disabled?: boolean;
  /** Optional badges showing which weekdays (1..5) or full-week an item is tagged in. */
  itemDayTags?: ReadonlyMap<string, string[]>;
  /** Optional hint badge when viewing a single day and item is already inherited from full-week. */
  inheritedWeekItemIds?: ReadonlySet<string>;
}

const UNIT_TYPE_STYLES: Record<
  UnitType,
  { badge: string; icon: React.ComponentType<{ className?: string }> }
> = {
  book: {
    badge: 'bg-blue-50 text-[#0d3471] border-blue-200',
    icon: BookOpen,
  },
  bridging: {
    badge: 'bg-violet-50 text-violet-800 border-violet-200',
    icon: Layers,
  },
  phonics: {
    badge: 'bg-amber-50 text-amber-800 border-amber-200',
    icon: Volume2,
  },
  festivity: {
    badge: 'bg-rose-50 text-rose-800 border-rose-200',
    icon: Sparkles,
  },
  summer_review: {
    badge: 'bg-orange-50 text-orange-800 border-orange-200',
    icon: Sun,
  },
};

export const CurriculumUnitAccordion: React.FC<CurriculumUnitAccordionProps> = ({
  unit,
  isExpanded,
  onToggleExpand,
  selectedItemIds,
  onToggleItem,
  onToggleUnitItems,
  activeWeekStartDate,
  disabled = false,
  itemDayTags,
  inheritedWeekItemIds,
}) => {
  const unitSelectedCount = unit.items.reduce(
    (count, item) => (selectedItemIds.has(item.id) ? count + 1 : count),
    0,
  );
  const allUnitItemsSelected =
    unit.items.length > 0 && unitSelectedCount === unit.items.length;

  const typeMeta = UNIT_TYPE_STYLES[unit.unit_type];
  const TypeIcon = typeMeta.icon;
  const resolvedSeasonTag = resolveUnitSeasonTag(unit);
  const seasonMeta = resolvedSeasonTag ? getSeasonMeta(resolvedSeasonTag) : null;

  return (
    <section
      className="bg-white rounded-2xl border border-slate-200/90 shadow-card overflow-hidden transition-colors"
      aria-label={`${unit.code} ${unit.title}`}
    >
      {/* Unit header */}
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 bg-slate-50/90 border-b border-slate-200/70">
        <button
          type="button"
          onClick={() => onToggleExpand(unit.id)}
          aria-expanded={isExpanded}
          className="flex items-center gap-3 min-w-0 flex-1 text-left group cursor-pointer focus:outline-none"
        >
          <span className="w-6 h-6 rounded-lg bg-white border border-slate-200 flex items-center justify-center text-slate-500 group-hover:text-[#0d3471] group-hover:border-[#0d3471]/40 transition-colors flex-shrink-0">
            {isExpanded ? (
              <ChevronDown className="w-4 h-4" />
            ) : (
              <ChevronRight className="w-4 h-4" />
            )}
          </span>

          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[11px] font-mono font-bold text-slate-500 bg-slate-200/70 px-1.5 py-0.5 rounded">
                {unit.code}
              </span>
              <span
                className={`inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full border ${typeMeta.badge}`}
              >
                {unit.unit_type === 'festivity' && seasonMeta ? (
                  <>
                    <span aria-hidden="true">{seasonMeta.emoji}</span>
                    {seasonMeta.label}
                  </>
                ) : (
                  <>
                    <TypeIcon className="w-3 h-3" />
                    {getUnitTypeLabel(unit.unit_type)}
                  </>
                )}
              </span>
              <span className="text-[11px] font-medium text-slate-500 bg-white border border-slate-200 px-2 py-0.5 rounded-full">
                {unit.term === 4 ? 'Summer' : `Trimestre ${unit.term}`}
              </span>
              {unit.paired_unit_code && (
                <span
                  className="inline-flex items-center gap-1 text-[11px] text-slate-500"
                  title={`Emparejada con ${unit.paired_unit_code}`}
                >
                  <Link2 className="w-3 h-3" />
                  {unit.paired_unit_code}
                </span>
              )}
            </div>
            <h3 className="text-sm font-semibold text-slate-900 mt-1 truncate group-hover:text-[#0d3471] transition-colors">
              {unit.title}
            </h3>
          </div>
        </button>

        {/* Unit selection summary & quick toggle */}
        <div className="flex items-center gap-2.5 flex-shrink-0">
          <span
            className={`text-xs font-semibold px-2.5 py-1 rounded-full border ${
              unitSelectedCount > 0
                ? 'bg-[#0d3471]/10 text-[#0d3471] border-[#0d3471]/25'
                : 'bg-white text-slate-500 border-slate-200'
            }`}
          >
            {unitSelectedCount} / {unit.items.length}
          </span>
          <button
            type="button"
            disabled={disabled || unit.items.length === 0}
            onClick={() => onToggleUnitItems(unit, !allUnitItemsSelected)}
            className="text-xs font-medium px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-600 hover:border-[#0d3471] hover:text-[#0d3471] transition-colors disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            {allUnitItemsSelected ? 'Quitar unidad' : 'Marcar unidad'}
          </button>
        </div>
      </div>

      {/* Collapsible item list */}
      {isExpanded && (
        <ul className="divide-y divide-slate-100">
          {unit.items.map((item) => {
            const isSelected = selectedItemIds.has(item.id);
            const priorWeeks = getPriorCoveredWeeks(item, activeWeekStartDate);
            const priorLabel = formatPreviouslyCoveredLabel(priorWeeks);
            const priorTooltip = priorWeeks
              .map(
                (w) =>
                  `${w.week_start_date} (${w.status === 'published' ? 'publicado' : 'borrador'})`,
              )
              .join(' · ');

            return (
              <li key={item.id}>
                <label
                  className={`flex items-start gap-3 px-4 py-3 cursor-pointer transition-colors select-none ${
                    isSelected
                      ? 'bg-[#0d3471]/[0.04] hover:bg-[#0d3471]/[0.07]'
                      : 'hover:bg-slate-50/80'
                  } ${disabled ? 'opacity-70 cursor-not-allowed' : ''}`}
                >
                  <input
                    type="checkbox"
                    checked={isSelected}
                    disabled={disabled}
                    onChange={() => onToggleItem(item.id)}
                    className="sr-only"
                  />
                  <span
                    aria-hidden="true"
                    className={`mt-0.5 w-5 h-5 rounded-md border flex items-center justify-center flex-shrink-0 transition-all ${
                      isSelected
                        ? 'bg-[#0d3471] border-[#0d3471] text-white shadow-2xs'
                        : 'bg-white border-slate-300 text-transparent'
                    }`}
                  >
                    <Check className="w-3.5 h-3.5 stroke-[3]" />
                  </span>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`text-sm leading-snug ${
                          isSelected
                            ? 'font-semibold text-slate-900'
                            : 'font-medium text-slate-800'
                        }`}
                      >
                        {item.title}
                      </span>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 mt-1.5">
                      <span className="text-[11px] font-mono text-slate-500">
                        {item.code}
                      </span>
                      <span className="text-[11px] font-medium px-2 py-0.5 rounded-md bg-slate-100 text-slate-600">
                        {getItemTypeLabel(item.item_type)}
                      </span>

                      {inheritedWeekItemIds?.has(item.id) && (
                        <span className="inline-flex items-center text-[10px] font-semibold px-2 py-0.5 rounded-full bg-sky-50 text-sky-800 border border-sky-200/80">
                          Incluido en toda la semana
                        </span>
                      )}

                      {itemDayTags?.get(item.id)?.map((dayLabel) => (
                        <span
                          key={dayLabel}
                          className="inline-flex items-center text-[10px] font-bold px-1.5 py-0.5 rounded bg-indigo-50 text-indigo-700 border border-indigo-200/80"
                        >
                          {dayLabel}
                        </span>
                      ))}

                      {priorLabel && (
                        <span
                          title={`Cobertura previa: ${priorTooltip}`}
                          className="inline-flex items-center gap-1 text-[11px] font-medium px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200/80"
                        >
                          <Clock className="w-3 h-3" />
                          {priorLabel}
                        </span>
                      )}
                    </div>
                  </div>
                </label>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
};
