import { TypeIcon } from "@/components/calendar/EntryChip";
import {
  ENTRY_TYPE_FILL,
  ENTRY_TYPE_LABELS,
  type EntryType,
  entryType,
  needsYou,
  shortMoney,
  sortEntries,
} from "@/components/calendar/entryTypes";
import { dayLabel, isoDay, weekdayLabels } from "@/lib/calendarDates";
import type { CalendarEntry } from "@/lib/calendarTypes";

const MAX_CHIPS = 3;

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
    parts.push(
      `${entries.length} ${entries.length === 1 ? "elemento" : "elementos"}`,
    );
  }
  if (urgent > 0)
    parts.push(`${urgent} ${urgent === 1 ? "te necesita" : "te necesitan"}`);
  return parts.join(", ");
}

function chipKey(entry: CalendarEntry): string {
  return `${entry.item_id}-${entry.marker}-${entry.run_id ?? ""}`;
}

function EntryChip({
  entry,
  isSelected,
  onSelect,
}: {
  entry: CalendarEntry;
  isSelected: boolean;
  onSelect: (itemId: string) => void;
}) {
  const type: EntryType = entryType(entry);
  const isNeed = type === "need";
  return (
    <button
      type="button"
      aria-pressed={isSelected}
      onClick={(event) => {
        event.stopPropagation();
        onSelect(entry.item_id);
      }}
      className={`flex min-h-6 w-full min-w-0 items-start gap-1 rounded-md py-0.5 pr-1.5 pl-0.5 text-left text-xs leading-4 transition-[filter] hover:brightness-95 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet aria-pressed:ring-2 aria-pressed:ring-inkstone ${ENTRY_TYPE_FILL[type]} ${isNeed ? "text-white" : "text-inkstone"} ${type === "done" ? "line-through decoration-ash" : ""}`}
    >
      <TypeIcon type={type} size="sm" bare />
      <span className="sr-only">{ENTRY_TYPE_LABELS[type]}: </span>
      <span className="hidden min-w-0 flex-1 break-words sm:line-clamp-2">
        {entry.title}
      </span>
      {entry.amount && (
        <span
          className={`hidden shrink-0 tabular-nums 2xl:inline ${isNeed ? "text-white/80" : "text-slate"}`}
        >
          {shortMoney(entry.amount)}
        </span>
      )}
    </button>
  );
}

/**
 * The month as the page's main surface: each day lists its entries as chips
 * with the type icon, title and amount. Clicking a day opens it in the side
 * panel; clicking a chip opens that item.
 */
export function MonthGrid({
  weeks,
  monthIndex,
  entries,
  today,
  selectedDay,
  selectedItemId,
  isLoading,
  onShowDay,
  onSelectItem,
}: {
  weeks: Date[][];
  monthIndex: number;
  entries: CalendarEntry[];
  today: string;
  selectedDay: string | null;
  selectedItemId: string | null;
  isLoading: boolean;
  onShowDay: (day: string) => void;
  onSelectItem: (itemId: string) => void;
}) {
  const byDay = entriesByDay(entries);
  return (
    <div aria-busy={isLoading} className="flex flex-col">
      <div aria-hidden className="grid grid-cols-7">
        {weekdayLabels().map((label) => (
          <span
            key={label}
            className="px-2 pb-2 font-medium text-[11px] text-smoke uppercase tracking-[0.075em]"
          >
            <span className="sm:hidden">{label.slice(0, 1)}</span>
            <span className="hidden sm:inline">{label.slice(0, 3)}</span>
          </span>
        ))}
      </div>
      {weeks.map((week) => (
        <div
          key={isoDay(week[0])}
          className="grid grid-cols-7 border-mist border-t"
        >
          {week.map((day) => {
            const key = isoDay(day);
            const dayEntries = sortEntries(byDay.get(key) ?? []);
            const isSelected = key === selectedDay;
            const isToday = key === today;
            const isOtherMonth = day.getMonth() !== monthIndex;
            const shown = dayEntries.slice(0, MAX_CHIPS);
            const hidden = dayEntries.length - shown.length;
            return (
              // biome-ignore lint/a11y/noStaticElementInteractions: the day number button is the keyboard target; the cell click is a mouse shortcut
              // biome-ignore lint/a11y/useKeyWithClickEvents: see above
              <div
                key={key}
                onClick={() => onShowDay(key)}
                className={`flex min-h-16 min-w-0 cursor-pointer flex-col gap-1 rounded-xl p-1 transition-colors sm:min-h-28 sm:p-1.5 ${isSelected ? "bg-cloud" : "hover:bg-cloud/60"}`}
              >
                <button
                  type="button"
                  aria-pressed={isSelected}
                  aria-current={isToday ? "date" : undefined}
                  aria-label={dayDescription(key, dayEntries)}
                  onClick={(event) => {
                    event.stopPropagation();
                    onShowDay(key);
                  }}
                  className={`inline-flex size-7 items-center justify-center self-start rounded-full font-medium text-[13px] tabular-nums focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet ${
                    isToday
                      ? "bg-violet font-semibold text-white"
                      : isSelected
                        ? "bg-inkstone font-semibold text-white"
                        : isOtherMonth
                          ? "text-ash"
                          : "text-inkstone"
                  }`}
                >
                  {day.getDate()}
                </button>
                <div
                  className={`flex min-w-0 flex-wrap gap-0.5 sm:flex-col sm:flex-nowrap ${isOtherMonth ? "opacity-50" : ""}`}
                >
                  {shown.map((entry) => (
                    <div key={chipKey(entry)} className="sm:w-full">
                      <EntryChip
                        entry={entry}
                        isSelected={entry.item_id === selectedItemId}
                        onSelect={onSelectItem}
                      />
                    </div>
                  ))}
                  {hidden > 0 && (
                    <span className="px-1 text-[11px] text-slate sm:text-xs">
                      +{hidden}
                      <span className="hidden sm:inline"> más</span>
                    </span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ))}
    </div>
  );
}
