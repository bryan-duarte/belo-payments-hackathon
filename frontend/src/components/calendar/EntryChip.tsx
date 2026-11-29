import {
  type CalendarEntry,
  type CalendarItemKind,
  type CalendarItemStatus,
  NEEDS_YOU_STATUSES,
  STATUS_LABELS,
} from "@/lib/calendarTypes";
import { formatMoney } from "@/lib/format";

// Monoline 16px kind icons. Stroke follows the text color.
const KIND_PATHS: Record<CalendarItemKind, string> = {
  research: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm9 2-4-4",
  subscription:
    "M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4",
  bill: "M6 3.5h9l3.5 3.5v13.5H6ZM14.5 3.5v4h4M9 11h6m-6 3.5h6M9 18h3",
  card_statement:
    "M5.5 5.5h13A2.5 2.5 0 0 1 21 8v8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 16V8a2.5 2.5 0 0 1 2.5-2.5ZM3 10h18M7 15h4",
  offer: "M3.5 12.5v-8h8l9 9-8 8-9-9ZM8 8.5h.01",
};

const MARKER_LABELS: Record<CalendarEntry["marker"], string> = {
  run: "Ejecución del agente",
  planned: "Día de pago",
  due: "Vencimiento",
  charge: "Cobro",
  offer: "Oferta",
};

export function KindIcon({ kind }: { kind: CalendarItemKind }) {
  return (
    <span
      aria-hidden
      className="flex size-8 shrink-0 items-center justify-center rounded-[10px] bg-cloud text-inkstone"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="size-4"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.6}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d={KIND_PATHS[kind]} />
      </svg>
    </span>
  );
}

// DESIGN.md console status table: done is filled, waiting is outlined,
// failed is a cloud fill, and only "needs your action" uses violet.
const STATUS_TONES: Record<CalendarItemStatus, string> = {
  scheduled: "border border-graphite text-graphite",
  running: "border border-graphite text-graphite",
  paused: "border border-graphite text-graphite",
  awaiting_payment: "border border-violet text-violet",
  paid: "bg-inkstone text-white",
  done: "bg-inkstone text-white",
  cancelled: "bg-cloud text-inkstone",
  failed: "bg-cloud text-inkstone",
};

export function StatusPill({ status }: { status: CalendarItemStatus }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium text-xs ${STATUS_TONES[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}

export function needsYou(entry: CalendarEntry): boolean {
  return NEEDS_YOU_STATUSES.has(entry.status);
}

/** A past run is done even when its item is scheduled again. */
export function entryStatus(entry: CalendarEntry): string {
  if (entry.marker === "run" && entry.run_id !== null) return "Ejecutado";
  return STATUS_LABELS[entry.status];
}

export function entryStatusLine(entry: CalendarEntry): string {
  const parts = [MARKER_LABELS[entry.marker], entryStatus(entry)];
  if (entry.amount) parts.push(formatMoney(entry.amount));
  return parts.join(" · ");
}

export function entryKey(entry: CalendarEntry): string {
  return `${entry.item_id}-${entry.marker}-${entry.on}-${entry.run_id ?? ""}`;
}
