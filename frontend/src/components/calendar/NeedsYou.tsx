import { TypeIcon } from "@/components/calendar/EntryChip";
import { needsYou, shortMoney } from "@/components/calendar/entryTypes";
import { dayLabel } from "@/lib/calendarDates";
import { type CalendarEntry, STATUS_LABELS } from "@/lib/calendarTypes";

/** First entry per item that waits on the user (ready to pay or failed). */
export function urgentItems(entries: CalendarEntry[]): CalendarEntry[] {
  const byItem = new Map<string, CalendarEntry>();
  for (const entry of [...entries].sort((left, right) =>
    left.on.localeCompare(right.on),
  )) {
    if (needsYou(entry) && !byItem.has(entry.item_id)) {
      byItem.set(entry.item_id, entry);
    }
  }
  return [...byItem.values()];
}

/** Violet strip above the month: the only things that wait on the person. */
export function NeedsYou({
  entries,
  selectedItemId,
  onSelect,
}: {
  entries: CalendarEntry[];
  selectedItemId: string | null;
  onSelect: (itemId: string) => void;
}) {
  const items = urgentItems(entries);
  if (items.length === 0) return null;
  return (
    <section
      aria-labelledby="needs-you-heading"
      className="flex flex-wrap items-center gap-2 rounded-2xl bg-violet-soft p-2 pl-4"
    >
      <h2
        id="needs-you-heading"
        className="mr-1 font-semibold text-sm text-violet"
      >
        {items.length === 1
          ? "1 cosa te necesita"
          : `${items.length} cosas te necesitan`}
      </h2>
      <ul className="flex min-w-0 flex-wrap gap-1.5">
        {items.map((entry) => (
          <li key={entry.item_id} className="min-w-0">
            <button
              type="button"
              aria-pressed={entry.item_id === selectedItemId}
              onClick={() => onSelect(entry.item_id)}
              className="flex min-h-9 max-w-full items-center gap-2 rounded-full bg-porcelain py-1 pr-3.5 pl-1 text-left text-[13px] transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet aria-pressed:ring-2 aria-pressed:ring-violet"
            >
              <TypeIcon type="need" size="sm" />
              <span className="min-w-0 truncate font-medium text-inkstone">
                {entry.title}
              </span>
              <span className="shrink-0 text-slate">
                {STATUS_LABELS[entry.status]} · {dayLabel(entry.on)}
                {entry.amount ? ` · ${shortMoney(entry.amount)}` : ""}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
