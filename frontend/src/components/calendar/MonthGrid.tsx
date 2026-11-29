import { needsYou } from "@/components/calendar/EntryChip";
import { dayLabel, isoDay, weekdayLabels } from "@/lib/calendarDates";
import type { CalendarEntry } from "@/lib/calendarTypes";

const MAX_DOTS = 3;

export function entriesByDay(
  entries: CalendarEntry[],
): Map<string, CalendarEntry[]> {
  const byDay = new Map<string, CalendarEntry[]>();
  for (const entry of entries) {
    const dayEntries = byDay.get(entry.on) ?? [];
    dayEntries.push(entry);
    byDay.set(entry.on, dayEntries);
  }
  return byDay;
}

function dayDescription(day: string, entries: CalendarEntry[]): string {
  const urgent = entries.filter(needsYou).length;
  const parts = [dayLabel(day)];
  if (entries.length > 0) {
    parts.push(`${entries.length} ${entries.length === 1 ? "item" : "items"}`);
  }
  if (urgent > 0)
    parts.push(`${urgent} ${urgent === 1 ? "needs" : "need"} you`);
  return parts.join(", ");
}

function DayDots({ entries }: { entries: CalendarEntry[] }) {
  // Needs-you entries first so the violet dot survives the cap.
  const sorted = [...entries].sort(
    (left, right) => Number(needsYou(right)) - Number(needsYou(left)),
  );
  return (
    <span aria-hidden className="flex h-1 gap-0.5">
      {sorted.slice(0, MAX_DOTS).map((entry) => (
        <i
          key={`${entry.item_id}-${entry.marker}-${entry.run_id ?? ""}`}
          className={`size-1 rounded-full ${needsYou(entry) ? "bg-violet" : "bg-graphite"}`}
        />
      ))}
    </span>
  );
}

/** Compact month used as navigation: one button per day, dots for entries. */
export function MonthGrid({
  weeks,
  monthIndex,
  entries,
  today,
  selectedDay,
  isLoading,
  onShowDay,
}: {
  weeks: Date[][];
  monthIndex: number;
  entries: CalendarEntry[];
  today: string;
  selectedDay: string | null;
  isLoading: boolean;
  onShowDay: (day: string) => void;
}) {
  const byDay = entriesByDay(entries);
  return (
    <div aria-busy={isLoading} className="flex flex-col gap-0.5">
      <div aria-hidden className="grid grid-cols-7 text-center">
        {weekdayLabels().map((label) => (
          <span key={label} className="py-1 text-[11px] text-smoke">
            {label.slice(0, 1)}
          </span>
        ))}
      </div>
      {weeks.map((week) => (
        <div key={isoDay(week[0])} className="grid grid-cols-7 gap-0.5">
          {week.map((day) => {
            const key = isoDay(day);
            const dayEntries = byDay.get(key) ?? [];
            const isSelected = key === selectedDay;
            const isToday = key === today;
            const tone =
              day.getMonth() !== monthIndex ? "text-ash" : "text-inkstone";
            const frame = isSelected
              ? "bg-violet-soft shadow-[inset_0_0_0_2px_var(--color-violet)]"
              : isToday
                ? "shadow-[inset_0_0_0_1px_var(--color-inkstone)] hover:bg-cloud"
                : "hover:bg-cloud";
            return (
              <button
                key={key}
                type="button"
                aria-pressed={isSelected}
                aria-current={isToday ? "date" : undefined}
                aria-label={dayDescription(key, dayEntries)}
                onClick={() => onShowDay(key)}
                className={`flex h-10 flex-col items-center justify-center gap-0.5 rounded-[10px] font-medium text-[13px] tabular-nums transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet ${tone} ${frame}`}
              >
                {day.getDate()}
                <DayDots entries={dayEntries} />
              </button>
            );
          })}
        </div>
      ))}
    </div>
  );
}
