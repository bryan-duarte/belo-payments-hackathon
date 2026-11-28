import Link from "next/link";
import { EntryMark, entryStatusLine } from "@/components/calendar/EntryChip";
import { entriesByDay } from "@/components/calendar/MonthGrid";
import { dayLabel } from "@/lib/calendarDates";
import { type CalendarEntry, KIND_LABELS } from "@/lib/calendarTypes";

const SKELETON_ROWS = ["first", "second", "third"];

function AgendaSkeleton() {
  return (
    <div aria-hidden className="flex flex-col gap-3 px-4 py-4">
      {SKELETON_ROWS.map((row) => (
        <div key={row} className="flex flex-col gap-2">
          <span className="h-3 w-24 rounded-full bg-sunken" />
          <span className="h-10 rounded-lg bg-sunken" />
        </div>
      ))}
    </div>
  );
}

export function Agenda({
  title,
  entries,
  selectedItemId,
  isLoading,
  onSelect,
  onReset,
}: {
  title: string;
  entries: CalendarEntry[];
  selectedItemId: string | null;
  isLoading: boolean;
  onSelect: (itemId: string) => void;
  onReset: (() => void) | null;
}) {
  const days = [...entriesByDay(entries)].sort(([left], [right]) =>
    left.localeCompare(right),
  );
  return (
    <section aria-label="Agenda" className="flex flex-col">
      <header className="flex items-center justify-between gap-3 border-line border-b px-4 py-3">
        <h2 className="font-medium text-muted text-xs uppercase tracking-wide">
          {title}
        </h2>
        {onReset && (
          <button
            type="button"
            onClick={onReset}
            className="rounded-full text-muted text-xs transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-ink"
          >
            Show from today
          </button>
        )}
      </header>
      {isLoading && <AgendaSkeleton />}
      {!isLoading && days.length === 0 && (
        <div className="px-4 py-8">
          <p className="text-sm">Nothing planned here</p>
          <p className="mt-1 text-muted text-sm">
            The agent plans bills, card statements and research from your setup.
            Finish the{" "}
            <Link href="/onboarding" className="underline hover:text-belo">
              setup
            </Link>{" "}
            or move to another month.
          </p>
        </div>
      )}
      <ol className="flex flex-col">
        {days.map(([day, dayEntries]) => (
          <li key={day} className="flex flex-col border-line border-b">
            <h3 className="px-4 pt-3 pb-1 text-muted text-xs">
              {dayLabel(day)}
            </h3>
            <ul className="flex flex-col pb-2">
              {dayEntries.map((entry) => {
                const isSelected = entry.item_id === selectedItemId;
                return (
                  <li key={`${entry.item_id}-${entry.marker}-${entry.run_id}`}>
                    <button
                      type="button"
                      aria-pressed={isSelected}
                      onClick={() => onSelect(entry.item_id)}
                      className="flex w-full items-start gap-3 px-4 py-2 text-left text-sm transition-colors hover:bg-sunken focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-ink aria-pressed:bg-sunken"
                    >
                      <span className="mt-0.5">
                        <EntryMark entry={entry} />
                      </span>
                      <span className="flex min-w-0 flex-col">
                        <span className="font-medium">
                          <span className="sr-only">
                            {KIND_LABELS[entry.kind]}:{" "}
                          </span>
                          {entry.title}
                        </span>
                        <span className="text-muted text-xs">
                          {entryStatusLine(entry)}
                        </span>
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </li>
        ))}
      </ol>
    </section>
  );
}
