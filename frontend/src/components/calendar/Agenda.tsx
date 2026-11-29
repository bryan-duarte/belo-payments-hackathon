import Image from "next/image";
import Link from "next/link";
import {
  entryKey,
  TypeIcon,
  TypeStatus,
} from "@/components/calendar/EntryChip";
import {
  ENTRY_TYPE_LABELS,
  entryType,
  needsYou,
  shortMoney,
  sortEntries,
  sumMoney,
} from "@/components/calendar/entryTypes";
import { entriesByDay } from "@/components/calendar/MonthGrid";
import { CARD_CLASS, GHOST_BUTTON_CLASS } from "@/components/console/styles";
import { dayLabel } from "@/lib/calendarDates";
import type { CalendarEntry } from "@/lib/calendarTypes";

const SKELETON_ROWS = ["first", "second", "third"];

function uniqueItems(entries: CalendarEntry[]) {
  return new Set(entries.map((entry) => entry.item_id)).size;
}

function Stat({
  label,
  value,
  isUrgent = false,
}: {
  label: string;
  value: string | number | null;
  isUrgent?: boolean;
}) {
  return (
    <div
      className={`flex min-w-0 flex-col gap-1 rounded-2xl px-3.5 py-3 ${isUrgent ? "bg-violet-soft" : "bg-cloud"}`}
    >
      <dt className="text-[12px] text-slate leading-4">{label}</dt>
      <dd
        className={`truncate font-display font-semibold text-lg leading-7 tabular-nums ${isUrgent ? "text-violet" : "text-inkstone"}`}
      >
        {value === null ? (
          <span aria-hidden className="block h-7 w-10 rounded-md bg-mist" />
        ) : (
          value
        )}
      </dd>
    </div>
  );
}

function summary(entries: CalendarEntry[]) {
  const toPay = sumMoney(
    entries
      .filter(
        (entry) =>
          entry.marker === "due" &&
          entryType(entry) !== "done" &&
          entry.amount !== null,
      )
      .map((entry) => entry.amount as NonNullable<CalendarEntry["amount"]>),
  );
  return {
    toPay: toPay ? shortMoney(toPay) : "$0",
    needs: uniqueItems(entries.filter(needsYou)),
    scheduled: uniqueItems(
      entries.filter(
        (entry) => entry.marker === "planned" && entryType(entry) === "pay",
      ),
    ),
  };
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
  const totals = isLoading ? null : summary(entries);
  return (
    <section aria-label="Agenda" className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-col gap-2">
          <span className="eyebrow">{eyebrow}</span>
          <h2 className="font-display font-semibold text-inkstone text-xl leading-7 tracking-[-0.01em] first-letter:uppercase">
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
      <dl className="grid grid-cols-2 gap-2">
        <div className="col-span-2 grid">
          <Stat label="Por pagar" value={totals?.toPay ?? null} />
        </div>
        <Stat
          label="Te necesitan"
          value={totals?.needs ?? null}
          isUrgent={(totals?.needs ?? 0) > 0}
        />
        <Stat label="Programados" value={totals?.scheduled ?? null} />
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
                {sortEntries(dayEntries).map((entry) => {
                  const isSelected = entry.item_id === selectedItemId;
                  const type = entryType(entry);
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
                        <TypeIcon type={type} />
                        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                          <span className="truncate font-medium text-inkstone">
                            {entry.title}
                          </span>
                          <span className="text-[13px] text-slate">
                            {ENTRY_TYPE_LABELS[type]}
                            {entry.amount
                              ? ` · ${shortMoney(entry.amount)}`
                              : ""}
                          </span>
                        </span>
                        <TypeStatus entry={entry} />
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
