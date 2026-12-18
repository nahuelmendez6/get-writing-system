import type {
  CourseRosterStudent,
  CurriculumItemTree,
  CurriculumUnitTree,
  ItemCoveredWeek,
  LearningBand,
  SeasonSubFilter,
  TermFilter,
  UnitType,
  UnitTypeFilter,
} from '../types/homework';
import { isSeasonalUnit, resolveUnitSeasonTag } from './seasonalUtils';
import { formatShortWeekBadge } from './weekUtils';

export interface UnitTypeCounts {
  all: number;
  book: number;
  bridging: number;
  phonics: number;
  festivity: number;
  summer_review: number;
}

export interface BandDistribution {
  support: number;
  core: number;
  plus: number;
}

function normalizeQuery(raw: string): string {
  return raw
    .trim()
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '');
}

function itemMatchesQuery(
  item: CurriculumItemTree,
  unit: CurriculumUnitTree,
  normalizedQuery: string,
): boolean {
  if (!normalizedQuery) {
    return true;
  }
  const haystackParts: string[] = [
    unit.code,
    unit.title,
    item.code,
    item.title,
    item.item_type,
    ...item.recycles_item_codes,
  ];

  // Include lightweight string values from target_content for instant teacher search
  for (const val of Object.values(item.target_content)) {
    if (typeof val === 'string') {
      haystackParts.push(val);
    } else if (Array.isArray(val)) {
      for (const entry of val) {
        if (typeof entry === 'string') {
          haystackParts.push(entry);
        }
      }
    }
  }

  return normalizeQuery(haystackParts.join(' ')).includes(normalizedQuery);
}

/**
 * Filter curriculum units and items by unit type tab, term, and instant text query.
 */
export function filterCurriculumTree(
  units: CurriculumUnitTree[],
  options: {
    unitType: UnitTypeFilter;
    term: TermFilter;
    seasonSubFilter?: SeasonSubFilter;
    searchQuery: string;
  },
): CurriculumUnitTree[] {
  const normalizedQuery = normalizeQuery(options.searchQuery);
  const seasonSub = options.seasonSubFilter ?? 'all';
  const filtered: CurriculumUnitTree[] = [];

  for (const unit of units) {
    const resolvedTag = resolveUnitSeasonTag(unit);
    const effectiveTerm =
      unit.unit_type === 'summer_review' || resolvedTag === 'summer'
        ? 4
        : unit.term;

    if (options.unitType !== 'all' && unit.unit_type !== options.unitType) {
      continue;
    }
    if (options.term !== 'all' && effectiveTerm !== options.term) {
      continue;
    }
    if (seasonSub === 'regular' && isSeasonalUnit(unit)) {
      continue;
    }
    if (
      seasonSub !== 'all' &&
      seasonSub !== 'regular' &&
      resolvedTag !== seasonSub
    ) {
      continue;
    }
    const matchingItems = normalizedQuery
      ? unit.items.filter((item) => itemMatchesQuery(item, unit, normalizedQuery))
      : unit.items;

    if (matchingItems.length > 0) {
      filtered.push({
        ...unit,
        items: matchingItems,
      });
    }
  }

  return filtered;
}

/**
 * Compute item counts per unit_type tab for quick tab badges.
 */
export function countItemsByUnitType(
  units: CurriculumUnitTree[],
  term: TermFilter = 'all',
  seasonSubFilter: SeasonSubFilter = 'all',
): UnitTypeCounts {
  const counts: UnitTypeCounts = {
    all: 0,
    book: 0,
    bridging: 0,
    phonics: 0,
    festivity: 0,
    summer_review: 0,
  };
  for (const unit of units) {
    const resolvedTag = resolveUnitSeasonTag(unit);
    const effectiveTerm =
      unit.unit_type === 'summer_review' || resolvedTag === 'summer'
        ? 4
        : unit.term;
    if (term !== 'all' && effectiveTerm !== term) {
      continue;
    }
    if (seasonSubFilter === 'regular' && isSeasonalUnit(unit)) {
      continue;
    }
    if (
      seasonSubFilter !== 'all' &&
      seasonSubFilter !== 'regular' &&
      resolvedTag !== seasonSubFilter
    ) {
      continue;
    }
    const itemCount = unit.items.length;
    counts.all += itemCount;
    counts[unit.unit_type] += itemCount;
  }
  return counts;
}

/**
 * Return prior covered weeks excluding the currently active week_start_date.
 */
export function getPriorCoveredWeeks(
  item: CurriculumItemTree,
  activeWeekStartDate: string,
): ItemCoveredWeek[] {
  return item.covered_weeks.filter(
    (entry) => entry.week_start_date !== activeWeekStartDate,
  );
}

/**
 * Build the discreet English badge label: "Already covered in week X" (or latest + count).
 */
export function formatPreviouslyCoveredLabel(
  priorWeeks: ItemCoveredWeek[],
): string | null {
  if (priorWeeks.length === 0) {
    return null;
  }
  const latest = priorWeeks[priorWeeks.length - 1];
  const latestLabel = formatShortWeekBadge(latest.week_start_date);
  if (priorWeeks.length === 1) {
    return `Already covered in ${latestLabel}`;
  }
  return `Already covered in ${latestLabel} (+${priorWeeks.length - 1})`;
}

export function getUnitTypeLabel(unitType: UnitType): string {
  switch (unitType) {
    case 'book':
      return 'Book / Booklet';
    case 'bridging':
      return 'Bridging';
    case 'phonics':
      return 'Phonics';
    case 'festivity':
      return 'Festivity';
    case 'summer_review':
      return 'Summer';
  }
}

export function getItemTypeLabel(itemType: CurriculumItemTree['item_type']): string {
  switch (itemType) {
    case 'vocabulary':
      return 'Vocabulary';
    case 'grammar':
      return 'Grammar';
    case 'bridging':
      return 'Bridging';
    case 'phonics':
      return 'Phonics';
    case 'reading_writing':
      return 'Reading & Writing';
    case 'listening':
      return 'Listening';
  }
}

/**
 * Pure optimistic update helper for CourseBandsDrawer.
 */
export function applyOptimisticBand(
  students: CourseRosterStudent[],
  studentId: string,
  nextBand: LearningBand,
): { updated: CourseRosterStudent[]; previousBand: LearningBand | null } {
  let previousBand: LearningBand | null = null;
  const updated = students.map((student) => {
    if (student.student_id === studentId) {
      previousBand = student.learning_band;
      return { ...student, learning_band: nextBand };
    }
    return student;
  });
  return { updated, previousBand };
}

/**
 * Pure rollback helper when PATCH .../band fails.
 */
export function revertOptimisticBand(
  students: CourseRosterStudent[],
  studentId: string,
  previousBand: LearningBand,
): CourseRosterStudent[] {
  return students.map((student) =>
    student.student_id === studentId
      ? { ...student, learning_band: previousBand }
      : student,
  );
}

/**
 * Count how many students belong to each private pedagogical band.
 */
export function countBandDistribution(
  students: CourseRosterStudent[],
): BandDistribution {
  const dist: BandDistribution = { support: 0, core: 0, plus: 0 };
  for (const student of students) {
    dist[student.learning_band] += 1;
  }
  return dist;
}
