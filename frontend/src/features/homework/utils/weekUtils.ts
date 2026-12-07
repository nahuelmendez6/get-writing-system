/**
 * Pure date utilities ensuring WeeklyClassLog week selectors always snap to Monday (YYYY-MM-DD).
 */

const SHORT_MONTHS_ES = [
  'ene',
  'feb',
  'mar',
  'abr',
  'may',
  'jun',
  'jul',
  'ago',
  'sep',
  'oct',
  'nov',
  'dic',
] as const;

function pad2(n: number): string {
  return n < 10 ? `0${n}` : `${n}`;
}

export function formatUtcDateIso(date: Date): string {
  return `${date.getUTCFullYear()}-${pad2(date.getUTCMonth() + 1)}-${pad2(date.getUTCDate())}`;
}

/**
 * Parse a YYYY-MM-DD string safely into a UTC Date at 00:00:00Z.
 * Returns null if the string is malformed.
 */
export function parseIsoDateUtc(isoDate: string): Date | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate.trim());
  if (!match) {
    return null;
  }
  const year = Number(match[1]);
  const month = Number(match[2]);
  const day = Number(match[3]);
  const dt = new Date(Date.UTC(year, month - 1, day));
  if (
    dt.getUTCFullYear() !== year ||
    dt.getUTCMonth() !== month - 1 ||
    dt.getUTCDate() !== day
  ) {
    return null;
  }
  return dt;
}

/**
 * Snap any YYYY-MM-DD date to the Monday of that ISO week (Mon..Sun).
 */
export function toMondayIsoDate(isoDate: string): string {
  const parsed = parseIsoDateUtc(isoDate);
  if (!parsed) {
    return getCurrentMondayIsoDate();
  }
  const dayOfWeek = parsed.getUTCDay(); // 0 = Sunday, 1 = Monday, ..., 6 = Saturday
  const diffToMonday = dayOfWeek === 0 ? -6 : 1 - dayOfWeek;
  parsed.setUTCDate(parsed.getUTCDate() + diffToMonday);
  return formatUtcDateIso(parsed);
}

/**
 * Return the Monday of the current local week in YYYY-MM-DD format.
 */
export function getCurrentMondayIsoDate(referenceDate: Date = new Date()): string {
  const localIso = `${referenceDate.getFullYear()}-${pad2(referenceDate.getMonth() + 1)}-${pad2(referenceDate.getDate())}`;
  return toMondayIsoDate(localIso);
}

/**
 * Move a Monday ISO date forward or backward by `deltaWeeks` weeks.
 */
export function shiftMondayIsoDate(mondayIso: string, deltaWeeks: number): string {
  const parsed = parseIsoDateUtc(toMondayIsoDate(mondayIso));
  if (!parsed) {
    return getCurrentMondayIsoDate();
  }
  parsed.setUTCDate(parsed.getUTCDate() + deltaWeeks * 7);
  return formatUtcDateIso(parsed);
}

/**
 * Compute ISO-8601 week number (1..53) for a given YYYY-MM-DD date.
 */
export function getIsoWeekNumber(isoDate: string): number {
  const parsed = parseIsoDateUtc(isoDate);
  if (!parsed) {
    return 1;
  }
  const target = new Date(parsed.getTime());
  const dayNr = (target.getUTCDay() + 6) % 7;
  target.setUTCDate(target.getUTCDate() - dayNr + 3);
  const firstThursday = new Date(Date.UTC(target.getUTCFullYear(), 0, 4));
  const firstDayNr = (firstThursday.getUTCDay() + 6) % 7;
  firstThursday.setUTCDate(firstThursday.getUTCDate() - firstDayNr + 3);
  const diffWeeks = Math.round(
    (target.getTime() - firstThursday.getTime()) / (7 * 24 * 60 * 60 * 1000),
  );
  return 1 + diffWeeks;
}

/**
 * Format a Monday ISO date as a readable Spanish school-week range (L–V).
 * Example: "14–18 sep 2026 (Sem. 38)"
 */
export function formatWeekRangeLabel(mondayIso: string): string {
  const monday = parseIsoDateUtc(toMondayIsoDate(mondayIso));
  if (!monday) {
    return mondayIso;
  }
  const friday = new Date(monday.getTime());
  friday.setUTCDate(friday.getUTCDate() + 4);

  const monDay = monday.getUTCDate();
  const monMonth = SHORT_MONTHS_ES[monday.getUTCMonth()];
  const friDay = friday.getUTCDate();
  const friMonth = SHORT_MONTHS_ES[friday.getUTCMonth()];
  const year = friday.getUTCFullYear();
  const weekNum = getIsoWeekNumber(formatUtcDateIso(monday));

  if (monMonth === friMonth) {
    return `${monDay}–${friDay} ${friMonth} ${year} (Sem. ${weekNum})`;
  }
  return `${monDay} ${monMonth} – ${friDay} ${friMonth} ${year} (Sem. ${weekNum})`;
}

/**
 * Compact Spanish week reference for "Ya visto en semana X" badges.
 * Example: "semana 38 (14 sep)"
 */
export function formatShortWeekBadge(mondayIso: string): string {
  const monday = parseIsoDateUtc(mondayIso);
  if (!monday) {
    return `semana ${mondayIso}`;
  }
  const weekNum = getIsoWeekNumber(mondayIso);
  const day = monday.getUTCDate();
  const month = SHORT_MONTHS_ES[monday.getUTCMonth()];
  return `semana ${weekNum} (${day} ${month})`;
}
