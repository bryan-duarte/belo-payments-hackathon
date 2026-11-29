const DAYS_PER_WEEK = 7;
const GRID_WEEKS = 6;
const LOCALE = "es-CL";

/** Local calendar day as YYYY-MM-DD, never through toISOString (that shifts to UTC). */
export function isoDay(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

/** Reads a YYYY-MM-DD day as a local date (new Date("YYYY-MM-DD") is UTC). */
export function parseIsoDay(day: string): Date {
  const [year, month, date] = day.split("-").map(Number);
  return new Date(year, month - 1, date);
}

export function addMonths(
  year: number,
  monthIndex: number,
  delta: number,
): [number, number] {
  const moved = new Date(year, monthIndex + delta, 1);
  return [moved.getFullYear(), moved.getMonth()];
}

/** Six Monday-first weeks that cover the month. */
export function monthMatrix(year: number, monthIndex: number): Date[][] {
  const first = new Date(year, monthIndex, 1);
  const mondayOffset = (first.getDay() + 6) % DAYS_PER_WEEK;
  return Array.from({ length: GRID_WEEKS }, (_, week) =>
    Array.from(
      { length: DAYS_PER_WEEK },
      (_, weekday) =>
        new Date(
          year,
          monthIndex,
          1 - mondayOffset + week * DAYS_PER_WEEK + weekday,
        ),
    ),
  );
}

export function monthLabel(
  year: number,
  monthIndex: number,
  locale = LOCALE,
): string {
  // "noviembre 2026": the es-CL default "noviembre de 2026" does not fit the month header.
  const month = new Intl.DateTimeFormat(locale, { month: "long" }).format(
    new Date(year, monthIndex, 1),
  );
  return `${month} ${year}`;
}

/** "mié, 2 dic", with the year when the day is not in the current year ("mié, 1 ene 2025"). */
export function dayLabel(
  day: string,
  locale = LOCALE,
  today: Date = new Date(),
): string {
  const date = parseIsoDay(day);
  const isOtherYear = date.getFullYear() !== today.getFullYear();
  return new Intl.DateTimeFormat(locale, {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: isOtherYear ? "numeric" : undefined,
  }).format(date);
}

/** Monday-first short weekday names. */
export function weekdayLabels(locale = LOCALE): string[] {
  const format = new Intl.DateTimeFormat(locale, { weekday: "short" });
  // 2 November 2026 is a Monday.
  return Array.from({ length: DAYS_PER_WEEK }, (_, offset) =>
    format.format(new Date(2026, 10, 2 + offset)),
  );
}

/** "2026-12" for the ?month= query. */
export function monthKey(year: number, monthIndex: number): string {
  return `${year}-${String(monthIndex + 1).padStart(2, "0")}`;
}

export function parseMonthKey(
  key: string | null,
  today: Date,
): [number, number] {
  const match = key?.match(/^(\d{4})-(\d{2})$/);
  const monthNumber = match ? Number(match[2]) : 0;
  if (!match || monthNumber < 1 || monthNumber > 12) {
    return [today.getFullYear(), today.getMonth()];
  }
  return [Number(match[1]), monthNumber - 1];
}
