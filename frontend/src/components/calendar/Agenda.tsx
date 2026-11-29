import Image from "next/image";
import Link from "next/link";
import {
  entryKey,
  entryStatusLine,
  KindIcon,
  StatusPill,
} from "@/components/calendar/EntryChip";
import { entriesByDay } from "@/components/calendar/MonthGrid";
import {
  CARD_CLASS,
  GHOST_BUTTON_CLASS,
  PANEL_CLASS,
} from "@/components/console/styles";
import { dayLabel } from "@/lib/calendarDates";
import {
  type CalendarEntry,
  type CalendarItemStatus,
  KIND_LABELS,
} from "@/lib/calendarTypes";

const SKELETON_ROWS = ["first", "second", "third"];

function uniqueItems(entries: CalendarEntry[], status?: CalendarItemStatus) {
  const matching = status
    ? entries.filter((entry) => entry.status === status)
    : entries;
  return new Set(matching.map((entry) => entry.item_id)).size;
}

function Stat({ label, value }: { label: string; value: number | null }) {
  return (
    <div className="flex flex-col gap-1 rounded-2xl bg-cloud px-4 py-3.5">
      <dt className="eyebrow">{label}</dt>
      <dd className="font-bold text-inkstone text-lg tabular-nums">
        {value === null ? (
          <span aria-hidden className="block h-6 w-10 rounded-md bg-mist" />
        ) : (
          value
        )}
      </dd>
    </div>
  );
}

function AgendaSkeleton() {
  return (
    <div aria-hidden className={`${PANEL_CLASS} flex flex-col gap-4 p-5`}>
      {SKELETON_ROWS.map((row) => (
        <div key={row} className="flex items-center gap-3">
          <span className="size-8 rounded-[10px] bg-cloud" />
          <span className="flex flex-1 flex-col gap-1.5">
            <span className="h-3.5 w-1/3 rounded-full bg-cloud" />
            <span className="h-3 w-1/2 rounded-full bg-cloud" />
          </span>
        </div>
      ))}
    </div>
  );
}

function EmptyAgenda() {
  return (
    <div
      className={`${CARD_CLASS} flex flex-col items-center gap-3 py-10 text-center`}
    >
      <Image
        src="/images/empty-pebble.webp"
        alt=""
        width={120}
        height={120}
        className="size-[120px]"
      />
      <p className="font-medium text-inkstone">Nothing planned here</p>
      <p className="max-w-sm text-slate text-sm">
        The agent plans bills, card statements and research from your setup.
        Finish the{" "}
        <Link
          href="/onboarding"
          className="underline hover:text-violet focus-visible:outline-2 focus-visible:outline-violet"
        >
          setup
        </Link>{" "}
        or pick another day or month.
      </p>
    </div>
  );
}

/** The big detail area for a day or a stretch of days. */
export function Agenda({
  eyebrow,
  title,
  entries,
  selectedItemId,
  isLoading,
  onSelect,
  onReset,
}: {
  eyebrow: string;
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
  const count = (status?: CalendarItemStatus) =>
    isLoading ? null : uniqueItems(entries, status);
  return (
    <section aria-label="Agenda" className="flex flex-col gap-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-2">
          <span className="eyebrow">{eyebrow}</span>
          <h2 className="font-bold text-[26px] text-inkstone leading-[1.2] tracking-[-0.01em] first-letter:uppercase">
            {title}
          </h2>
        </div>
        {onReset && (
          <button
            type="button"
            onClick={onReset}
            className={GHOST_BUTTON_CLASS}
          >
            Show from today
          </button>
        )}
      </header>
      <dl className="grid grid-cols-3 gap-3">
        <Stat label="Items" value={count()} />
        <Stat label="Ready to pay" value={count("awaiting_payment")} />
        <Stat label="Failed" value={count("failed")} />
      </dl>
      {isLoading && <AgendaSkeleton />}
      {!isLoading && days.length === 0 && <EmptyAgenda />}
      {!isLoading && days.length > 0 && (
        <ol className={`${PANEL_CLASS} flex flex-col overflow-hidden`}>
          {days.map(([day, dayEntries]) => (
            <li
              key={day}
              className="flex flex-col border-mist border-t first:border-t-0"
            >
              <h3 className="bg-cloud px-5 py-2 font-medium text-[13px] text-smoke">
                {dayLabel(day)}
              </h3>
              <ul className="flex flex-col">
                {dayEntries.map((entry) => {
                  const isSelected = entry.item_id === selectedItemId;
                  const isPastRun =
                    entry.marker === "run" && entry.run_id !== null;
                  return (
                    <li
                      key={entryKey(entry)}
                      className="border-mist border-t first:border-t-0"
                    >
                      <button
                        type="button"
                        aria-pressed={isSelected}
                        onClick={() => onSelect(entry.item_id)}
                        className="flex min-h-13 w-full items-center gap-3 px-5 py-2.5 text-left text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet aria-pressed:bg-violet-soft aria-pressed:shadow-[inset_2px_0_0_var(--color-violet)]"
                      >
                        <KindIcon kind={entry.kind} />
                        <span className="flex min-w-0 flex-1 flex-col">
                          <span className="truncate font-medium text-inkstone">
                            <span className="sr-only">
                              {KIND_LABELS[entry.kind]}:{" "}
                            </span>
                            {entry.title}
                          </span>
                          <span className="truncate text-slate text-xs">
                            {entryStatusLine(entry)}
                          </span>
                        </span>
                        {!isPastRun && <StatusPill status={entry.status} />}
                      </button>
                    </li>
                  );
                })}
              </ul>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
