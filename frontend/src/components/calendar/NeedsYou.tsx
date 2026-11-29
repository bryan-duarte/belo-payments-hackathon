import { KindIcon, needsYou } from "@/components/calendar/EntryChip";
import { dayLabel } from "@/lib/calendarDates";
import {
  type CalendarEntry,
  KIND_LABELS,
  STATUS_LABELS,
} from "@/lib/calendarTypes";

/** First entry per item that waits on the user (ready to pay or failed). */
function urgentItems(entries: CalendarEntry[]): CalendarEntry[] {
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

export function NeedsYou({
  entries,
  selectedItemId,
  isLoading,
  onSelect,
}: {
  entries: CalendarEntry[];
  selectedItemId: string | null;
  isLoading: boolean;
  onSelect: (itemId: string) => void;
}) {
  const items = urgentItems(entries);
  return (
    <section
      aria-labelledby="needs-you-heading"
      className="flex flex-col gap-2"
    >
      <h2 id="needs-you-heading" className="eyebrow flex items-center gap-2">
        Needs you
        {!isLoading && items.length > 0 && (
          <span className="rounded-full border border-violet px-1.5 text-[11px] text-violet tabular-nums tracking-normal">
            {items.length}
          </span>
        )}
      </h2>
      {isLoading && <span aria-hidden className="h-12 rounded-xl bg-cloud" />}
      {!isLoading && items.length === 0 && (
        <p className="text-slate text-sm">
          Nothing waits on you in these weeks.
        </p>
      )}
      <ul className="flex flex-col gap-0.5">
        {items.map((entry) => (
          <li key={entry.item_id}>
            <button
              type="button"
              aria-pressed={entry.item_id === selectedItemId}
              onClick={() => onSelect(entry.item_id)}
              className="flex min-h-12 w-full items-center gap-2.5 rounded-xl p-2 text-left text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet aria-pressed:bg-violet-soft aria-pressed:shadow-[inset_2px_0_0_var(--color-violet)]"
            >
              <KindIcon kind={entry.kind} />
              <span className="flex min-w-0 flex-col">
                <span className="truncate font-medium text-inkstone">
                  <span className="sr-only">{KIND_LABELS[entry.kind]}: </span>
                  {entry.title}
                </span>
                <span className="truncate text-slate text-xs">
                  {dayLabel(entry.on)} · {STATUS_LABELS[entry.status]}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
