import type { CurriculumUnitTree } from '../types/homework';

export interface SeasonCatalogEntry {
  tag: string;
  label: string;
  emoji: string;
  defaultTerm: 1 | 2 | 3 | 4;
  order: number;
  patterns: RegExp[];
}

export const SEASONAL_CATALOG: ReadonlyArray<SeasonCatalogEntry> = [
  // Term 1 (Sept - Dec)
  {
    tag: 'halloween',
    label: 'Halloween',
    emoji: '🎃',
    defaultTerm: 1,
    order: 10,
    patterns: [/\bhalloween\b/i, /\ball\s+hallows\b/i, /\btrick\s+or\s+treat\b/i],
  },
  {
    tag: 'bonfire_night',
    label: 'Bonfire Night',
    emoji: '🎆',
    defaultTerm: 1,
    order: 20,
    patterns: [/\bbonfire\s+night\b/i, /\bguy\s+fawkes\b/i, /\bfireworks\s+night\b/i],
  },
  {
    tag: 'thanksgiving',
    label: 'Thanksgiving',
    emoji: '🦃',
    defaultTerm: 1,
    order: 30,
    patterns: [/\bthanksgiving\b/i, /\bacci[oó]n\s+de\s+gracias\b/i],
  },
  {
    tag: 'christmas',
    label: 'Christmas',
    emoji: '🎄',
    defaultTerm: 1,
    order: 40,
    patterns: [
      /\bchristmas\b/i,
      /\bxmas\b/i,
      /\bnavidad(?:es|eñ[ao]s?)?\b/i,
      /\bwinter\s+(?:holidays?|vacation|break)\b/i,
      /\bvacaciones\s+de\s+(?:invierno|navidad)\b/i,
      /\bthree\s+kings\b/i,
      /\breyes\s+magos\b/i,
    ],
  },
  // Term 2 (Jan - Apr)
  {
    tag: 'new_year',
    label: 'New Year',
    emoji: '🎉',
    defaultTerm: 2,
    order: 50,
    patterns: [/\bnew\s+year(?:'s)?\b/i, /\ba[nñ]o\s+nuevo\b/i],
  },
  {
    tag: 'chinese_new_year',
    label: 'Chinese New Year',
    emoji: '🏮',
    defaultTerm: 2,
    order: 55,
    patterns: [
      /\bchinese\s+new\s+year\b/i,
      /\blunar\s+new\s+year\b/i,
      /\ba[nñ]o\s+nuevo\s+chino\b/i,
    ],
  },
  {
    tag: 'valentines',
    label: "Valentine's Day",
    emoji: '💘',
    defaultTerm: 2,
    order: 60,
    patterns: [/\bvalentine(?:'?s)?(?:\s+day)?\b/i, /\bsan\s+valent[ií]n\b/i],
  },
  {
    tag: 'carnival',
    label: 'Carnival',
    emoji: '🎭',
    defaultTerm: 2,
    order: 70,
    patterns: [
      /\bcarnival\b/i,
      /\bcarnaval(?:es)?\b/i,
      /\bpancake\s+day\b/i,
      /\bshrove\s+tuesday\b/i,
      /\bmardi\s+gras\b/i,
    ],
  },
  {
    tag: 'st_patricks',
    label: "St. Patrick's Day",
    emoji: '☘️',
    defaultTerm: 2,
    order: 80,
    patterns: [
      /\bst\.?\s*patrick(?:'?s)?\b/i,
      /\bsaint\s+patrick(?:'?s)?\b/i,
      /\bsan\s+patricio\b/i,
    ],
  },
  {
    tag: 'easter',
    label: 'Easter',
    emoji: '🐣',
    defaultTerm: 2,
    order: 90,
    patterns: [
      /\beaster\b/i,
      /\bpascua\b/i,
      /\bsemana\s+santa\b/i,
      /\bspring\s+(?:holidays?|vacation|break)\b/i,
      /\bvacaciones\s+de\s+(?:primavera|semana\s+santa|pascua)\b/i,
    ],
  },
  // Term 3 (Apr - Jun)
  {
    tag: 'april_fools',
    label: "April Fools' Day",
    emoji: '🃏',
    defaultTerm: 3,
    order: 100,
    patterns: [/\bapril\s+fool(?:'?s|s')?(?:\s+day)?\b/i],
  },
  {
    tag: 'world_book_day',
    label: 'World Book Day',
    emoji: '📚',
    defaultTerm: 3,
    order: 110,
    patterns: [
      /\bworld\s+book\s+day\b/i,
      /\bsant\s+jordi\b/i,
      /\bsaint\s+george(?:'?s)?\b/i,
      /\bd[ií]a\s+del\s+libro\b/i,
    ],
  },
  {
    tag: 'earth_day',
    label: 'Earth Day',
    emoji: '🌍',
    defaultTerm: 3,
    order: 120,
    patterns: [/\bearth\s+day\b/i, /\bd[ií]a\s+de\s+la\s+tierra\b/i],
  },
  {
    tag: 'mothers_day',
    label: "Mother's Day",
    emoji: '💐',
    defaultTerm: 3,
    order: 130,
    patterns: [/\bmother(?:'?s|s')\s+day\b/i, /\bd[ií]a\s+de\s+la\s+madre\b/i],
  },
  {
    tag: 'fathers_day',
    label: "Father's Day",
    emoji: '👔',
    defaultTerm: 3,
    order: 140,
    patterns: [/\bfather(?:'?s|s')\s+day\b/i, /\bd[ií]a\s+del\s+padre\b/i],
  },
  {
    tag: 'end_of_year',
    label: 'End of Year',
    emoji: '🎓',
    defaultTerm: 3,
    order: 150,
    patterns: [
      /\bend\s+of\s+(?:the\s+)?(?:school\s+)?year\b/i,
      /\bfin\s+de\s+curso\b/i,
      /\bgraduation\s+(?:day|party|special)\b/i,
    ],
  },
  // Term 4 (Summer Vacation)
  {
    tag: 'summer',
    label: 'Summer',
    emoji: '☀️',
    defaultTerm: 4,
    order: 200,
    patterns: [
      /\bsummer\s+(?:holidays?|vacation|review|pack|fun|special|camp|activities|break|workbook|plan)\b/i,
      /\bvacaciones\s+de\s+verano\b/i,
      /\brepaso\s+de\s+verano\b/i,
      /^\s*summer\b/i,
    ],
  },
];

const CATALOG_BY_TAG = new Map<string, SeasonCatalogEntry>(
  SEASONAL_CATALOG.map((entry) => [entry.tag, entry]),
);

const SLUG_ALIASES: Record<string, string> = {
  xmas: 'christmas',
  navidad: 'christmas',
  winter_holidays: 'christmas',
  winter_break: 'christmas',
  pascua: 'easter',
  semana_santa: 'easter',
  spring_break: 'easter',
  spring_holidays: 'easter',
  valentine: 'valentines',
  valentines_day: 'valentines',
  san_valentin: 'valentines',
  carnaval: 'carnival',
  pancake_day: 'carnival',
  st_patrick: 'st_patricks',
  st_patricks_day: 'st_patricks',
  saint_patricks: 'st_patricks',
  guy_fawkes: 'bonfire_night',
  bonfire: 'bonfire_night',
  summer_review: 'summer',
  summer_holidays: 'summer',
  summer_vacation: 'summer',
  verano: 'summer',
};

const NOISE_WORDS = new Set([
  'festivity',
  'festividad',
  'special',
  'especial',
  'activity',
  'activities',
  'actividad',
  'actividades',
  'holiday',
  'holidays',
  'vacation',
  'vacations',
  'vacaciones',
  'unit',
  'unidad',
  'term',
  'trimestre',
  't1',
  't2',
  't3',
  't4',
  'fun',
  'pack',
  'review',
  'the',
  'and',
  'de',
  'la',
  'el',
]);

export function normalizeSeasonTag(raw?: string | null): string | null {
  if (!raw) return null;
  const ascii = raw
    .normalize('NFKD')
    .replace(/[\u0300-\u036f]/g, '')
    .trim()
    .toLowerCase();
  if (!ascii) return null;
  let cleaned = ascii
    .replace(/['’]/g, '')
    .replace(/[^a-z0-9_-]+/g, '_')
    .replace(/_+/g, '_')
    .replace(/^[_-]+|[_-]+$/g, '');
  if (!cleaned) return null;
  if (!/^[a-z]/.test(cleaned)) {
    cleaned = `fest_${cleaned}`;
  }
  cleaned = cleaned.slice(0, 40).replace(/[_-]+$/g, '');
  if (cleaned.length < 2) return null;
  return SLUG_ALIASES[cleaned] ?? cleaned;
}

export function matchCatalogFestivity(text: string): SeasonCatalogEntry | null {
  if (!text) return null;
  const ordered = [
    CATALOG_BY_TAG.get('chinese_new_year')!,
    ...SEASONAL_CATALOG.filter((e) => e.tag !== 'chinese_new_year'),
  ];
  for (const entry of ordered) {
    if (entry.patterns.some((pat) => pat.test(text))) {
      return entry;
    }
  }
  return null;
}

function deriveDynamicSlugFromTitle(title: string, code: string): string {
  const cleanedTitle = title
    .trim()
    .replace(
      /^(?:festivity|festividad|holiday|vacaciones?|special)\s*(?:t[1-4])?\s*[:\-–.]?\s*/i,
      '',
    );
  const segment = cleanedTitle.split(/[:&–—|]/)[0]?.trim() ?? cleanedTitle;
  const tokens = (
    segment
      .normalize('NFKD')
      .replace(/[\u0300-\u036f]/g, '')
      .match(/[a-zA-Z0-9]+/g) ?? []
  ).filter((tok) => !NOISE_WORDS.has(tok.toLowerCase()));
  const candidate = tokens.length > 0 ? tokens.slice(0, 4).join('_') : segment;
  return (
    normalizeSeasonTag(candidate) ?? normalizeSeasonTag(code) ?? 'festivity'
  );
}

export function isSeasonalUnit(
  unit: Pick<CurriculumUnitTree, 'unit_type' | 'season_tag'>,
): boolean {
  return (
    unit.unit_type === 'festivity' ||
    unit.unit_type === 'summer_review' ||
    Boolean(normalizeSeasonTag(unit.season_tag))
  );
}

export function resolveUnitSeasonTag(
  unit: Pick<CurriculumUnitTree, 'unit_type' | 'season_tag' | 'title' | 'code'>,
): string | null {
  const normTag = normalizeSeasonTag(unit.season_tag);
  if (unit.unit_type === 'summer_review' || normTag === 'summer') {
    return 'summer';
  }
  const combined = `${unit.title} ${unit.code.replace(/[_-]+/g, ' ')}`;
  const matched = matchCatalogFestivity(combined);
  if (unit.unit_type === 'festivity' || normTag !== null) {
    if (matched) return matched.tag;
    if (normTag) return normTag;
    return deriveDynamicSlugFromTitle(unit.title, unit.code);
  }
  return null;
}

export function getSeasonMeta(tag: string): {
  tag: string;
  label: string;
  emoji: string;
  defaultTerm: 1 | 2 | 3 | 4;
  order: number;
} {
  const normalized = normalizeSeasonTag(tag) ?? tag;
  const known = CATALOG_BY_TAG.get(normalized);
  if (known) {
    return {
      tag: known.tag,
      label: known.label,
      emoji: known.emoji,
      defaultTerm: known.defaultTerm,
      order: known.order,
    };
  }
  const label = normalized
    .split(/[_-]+/)
    .filter(Boolean)
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(' ');
  return {
    tag: normalized,
    label: label || 'Festivity',
    emoji: '🎉',
    defaultTerm: 1,
    order: 500,
  };
}

export interface TermNestedFestivityTab {
  tag: string;
  label: string;
  emoji: string;
  count: number;
  order: number;
}

/**
 * Compute the specific nested festivity / vacation tabs for a given academic term.
 *
 * - T1 always includes baseline 'christmas' plus any other T1 festivities found in
 *   the curriculum (e.g. 'halloween', 'bonfire_night', 'thanksgiving', dynamic).
 * - T2 always includes baseline 'easter' plus any other T2 festivities found in
 *   the curriculum (e.g. 'carnival', 'valentines', 'st_patricks', dynamic).
 * - T3 includes every T3 festivity present in the curriculum (empty if none).
 * - T4 (Summer) always includes 'summer' plus any other T4 vacation sub-tags.
 */
export function getTermNestedFestivities(
  units: CurriculumUnitTree[],
  term: 1 | 2 | 3 | 4,
): TermNestedFestivityTab[] {
  const countsByTag = new Map<string, number>();

  for (const unit of units) {
    const tag = resolveUnitSeasonTag(unit);
    if (!tag) continue;
    const effectiveTerm =
      unit.unit_type === 'summer_review' || tag === 'summer' ? 4 : unit.term;
    if (effectiveTerm !== term) continue;
    countsByTag.set(tag, (countsByTag.get(tag) ?? 0) + unit.items.length);
  }

  // Ensure standard anchor tabs remain available even if empty
  if (term === 1 && !countsByTag.has('christmas')) {
    countsByTag.set('christmas', 0);
  } else if (term === 2 && !countsByTag.has('easter')) {
    countsByTag.set('easter', 0);
  } else if (term === 4 && !countsByTag.has('summer')) {
    countsByTag.set('summer', 0);
  }

  const tabs: TermNestedFestivityTab[] = [];
  for (const [tag, count] of countsByTag.entries()) {
    const meta = getSeasonMeta(tag);
    tabs.push({
      tag: meta.tag,
      label: meta.label,
      emoji: meta.emoji,
      count,
      order: meta.order,
    });
  }

  return tabs.sort(
    (a, b) => a.order - b.order || a.label.localeCompare(b.label),
  );
}
