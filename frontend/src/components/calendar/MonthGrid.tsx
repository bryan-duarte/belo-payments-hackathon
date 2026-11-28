import { EntryChip } from "@/components/calendar/EntryChip";
import { CALENDAR_CELL_CLASS } from "@/components/console/styles";
import { dayLabel, isoDay, weekdayLabels } from "@/lib/calendarDates";
import type { CalendarEntry } from "@/lib/calendarTypes";

const VISIBLE_CHIPS = 3;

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

function DayCell({
  day,
  entries,
  isOutside,
  isToday,
  selectedItemId,
  onSelect,
  onShowDay,
}: {
  day: Date;
  entries: CalendarEntry[];
  isOutside: boolean;
  isToday: boolean;
  selectedItemId: string | null;
  onSelect: (itemId: string) => void;
  onShowDay: (day: string) => void;
}) {
  const hidden = entries.length - VISIBLE_CHIPS;
  const dayTone = isToday
    ? "bg-ink text-white"
    : isOutside
      ? "text-muted"
      : "text-ink";
  return (
    <div
      aria-current={isToday ? "date" : undefined}
      className={`${CALENDAR_CELL_CLASS} ${isOutside ? "bg-sunken/60" : ""}`}
    >
      <span
        className={`flex size-6 items-center justify-center self-end rounded-full text-xs ${dayTone}`}
      >
        <span className="sr-only">{dayLabel(isoDay(day))} </span>
        <span aria-hidden>{day.getDate()}</span>
      </span>
      {entries.slice(0, VISIBLE_CHIPS).map((entry) => (
        <EntryChip
          key={`${entry.item_id}-${entry.marker}-${entry.run_id ?? ""}`}
          entry={entry}
          isSelected={entry.item_id === selectedItemId}
          onSelect={onSelect}
        />
      ))}
      {hidden > 0 && (
        <button
          type="button"
          onClick={() => onShowDay(isoDay(day))}
          className="self-start rounded-full px-1.5 text-muted text-xs transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-ink"
        >
          +{hidden} more
        </button>
      )}
    </div>
  );
}

export function MonthGrid({
  weeks,
  monthIndex,
  entries,
  today,
  selectedItemId,
  isLoading,
  onSelect,
  onShowDay,
}: {
  weeks: Date[][];
  monthIndex: number;
  entries: CalendarEntry[];
  today: string;
  selectedItemId: string | null;
  isLoading: boolean;
  onSelect: (itemId: string) => void;
  onShowDay: (day: string) => void;
}) {
  const byDay = entriesByDay(entries);
  return (
    <div aria-busy={isLoading} className="border-line border-r border-b">
      <div aria-hidden className="grid grid-cols-7">
        {weekdayLabels().map((label) => (
          <span
            key={label}
            className="border-line border-t border-l px-2 py-1.5 font-medium text-muted text-xs uppercase tracking-wide"
          >
            {label}
          </span>
        ))}
      </div>
      {weeks.map((week) => (
        <div key={isoDay(week[0])} className="grid grid-cols-7">
          {week.map((day) => {
            const key = isoDay(day);
            return (
              <DayCell
                key={key}
                day={day}
                entries={byDay.get(key) ?? []}
                isOutside={day.getMonth() !== monthIndex}
                isToday={key === today}
                selectedItemId={selectedItemId}
                onSelect={onSelect}
                onShowDay={onShowDay}
              />
            );
          })}
        </div>
      ))}
    </div>
  );
}
