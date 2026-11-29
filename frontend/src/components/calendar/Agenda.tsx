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
  PAGE_HEADING_CLASS,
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
    <div className="flex flex-col gap-2 rounded-2xl bg-cloud px-4 py-4 md:px-5">
      <dt className="text-[13px] text-slate">{label}</dt>
      <dd className="font-display font-semibold text-2xl text-inkstone leading-8 tabular-nums">
        {value === null ? (
          <span aria-hidden className="block h-8 w-10 rounded-md bg-mist" />
        ) : (
          value
        )}
      </dd>
    </div>
  );
}

function AgendaSkeleton() {
  return (
    <div aria-hidden className="flex flex-col">
      <span className="mb-1 h-3 w-24 rounded-full bg-cloud" />
      {SKELETON_ROWS.map((row) => (
        <div
          key={row}
          className="flex items-center gap-3 border-mist border-t py-3.5 first-of-type:border-t-0"
        >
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
      className={`${CARD_CLASS} flex flex-col items-center gap-3 py-12 text-center`}
    >
      <Image
        src="/images/empty-pebble.webp"
        alt=""
        width={120}
        height={120}
        className="size-[120px]"
      />
      <p className="font-display font-semibold text-base text-inkstone">
        No hay nada planificado aquí
      </p>
      <p className="max-w-sm text-slate text-sm">
        El agente planifica cuentas, estados de cuenta e investigaciones a
        partir de tu configuración. Termina la{" "}
        <Link
          href="/onboarding"
          className="underline hover:text-violet focus-visible:outline-2 focus-visible:outline-violet"
        >
          configuración
        </Link>{" "}
        o elige otro día u otro mes.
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
    <section aria-label="Agenda" className="flex flex-col gap-8">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-2">
          <span className="eyebrow">{eyebrow}</span>
          <h2 className={`${PAGE_HEADING_CLASS} first-letter:uppercase`}>
            {title}
          </h2>
        </div>
        {onReset && (
          <button
            type="button"
            onClick={onReset}
            className={GHOST_BUTTON_CLASS}
          >
            Ver desde hoy
          </button>
        )}
      </header>
      <dl className="grid grid-cols-3 gap-3">
        <Stat label="Elementos" value={count()} />
        <Stat label="Listos para pagar" value={count("awaiting_payment")} />
        <Stat label="Fallidos" value={count("failed")} />
      </dl>
      {isLoading && <AgendaSkeleton />}
      {!isLoading && days.length === 0 && <EmptyAgenda />}
      {!isLoading && days.length > 0 && (
        <ol className="flex flex-col gap-6">
          {days.map(([day, dayEntries]) => (
            <li key={day} className="flex flex-col gap-1">
              <h3 className="font-medium text-[13px] text-slate">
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
                        className="-mx-3 flex min-h-16 w-[calc(100%+1.5rem)] items-center gap-3 rounded-[10px] px-3 py-3 text-left text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet aria-pressed:bg-violet-soft"
                      >
                        <KindIcon kind={entry.kind} />
                        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                          <span className="truncate font-medium text-inkstone">
                            <span className="sr-only">
                              {KIND_LABELS[entry.kind]}:{" "}
                            </span>
                            {entry.title}
                          </span>
                          <span className="truncate text-[13px] text-slate">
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
