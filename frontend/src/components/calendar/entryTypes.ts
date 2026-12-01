import {
  type CalendarEntry,
  type CalendarItemKind,
  type CalendarItemStatus,
  NEEDS_YOU_STATUSES,
  STATUS_LABELS,
} from "@/lib/calendarTypes";
import { formatAmount, formatMoney } from "@/lib/format";
import type { Money } from "@/lib/types";

/**
 * What a calendar entry means to the person, from what they must do to what
 * only informs. Each type has one icon, one color and one plain label, so a
 * day reads at a glance (DESIGN.md "Calendar item types").
 */
export type EntryType =
  | "need"
  | "due"
  | "pay"
  | "charge"
  | "offer"
  | "review"
  | "done";

/** Display order inside a day: what needs the person first. */
export const ENTRY_TYPE_ORDER: readonly EntryType[] = [
  "need",
  "due",
  "pay",
  "charge",
  "offer",
  "review",
  "done",
];

/** Types shown in the legend and filter. "done" is a state, not a type. */
export const FILTER_TYPES: readonly EntryType[] = [
  "need",
  "due",
  "pay",
  "charge",
  "offer",
  "review",
];

export const ENTRY_TYPE_LABELS: Record<EntryType, string> = {
  need: "Te necesita",
  due: "Vence",
  pay: "Solicitud programada",
  charge: "Cobro automático",
  offer: "Oferta",
  review: "Revisión del agente",
  done: "Pagado",
};

export const ENTRY_TYPE_HINTS: Record<EntryType, string> = {
  need: "Aprueba o revisa una solicitud",
  due: "Fecha límite de una cuenta",
  pay: "El agente crea la solicitud en Belo; tú la apruebas",
  charge: "Suscripción que se cobra sola",
  offer: "Descuento con tus tarjetas",
  review: "El agente revisa por ti",
  done: "Ya está pagado",
};

/** Text color for the icon and status text of each type. */
export const ENTRY_TYPE_TEXT: Record<EntryType, string> = {
  need: "text-white",
  due: "text-due",
  pay: "text-pay",
  charge: "text-charge",
  offer: "text-offer",
  review: "text-review",
  done: "text-smoke",
};

/** Soft fill behind chips and icons of each type. */
export const ENTRY_TYPE_FILL: Record<EntryType, string> = {
  need: "bg-violet",
  due: "bg-due-soft",
  pay: "bg-pay-soft",
  charge: "bg-charge-soft",
  offer: "bg-offer-soft",
  review: "bg-review-soft",
  done: "bg-cloud",
};

const SETTLED: ReadonlySet<CalendarItemStatus> = new Set([
  "paid",
  "done",
  "cancelled",
  "blocked",
]);

export function needsYou(entry: CalendarEntry): boolean {
  return NEEDS_YOU_STATUSES.has(entry.status);
}

export function entryType(entry: CalendarEntry): EntryType {
  if (needsYou(entry)) return "need";
  if (entry.marker === "run") return "review";
  if (SETTLED.has(entry.status)) return "done";
  switch (entry.marker) {
    case "due":
      return "due";
    case "planned":
      return "pay";
    case "charge":
      return "charge";
    case "offer":
      return "offer";
  }
}

/** A status that fits the type: an offer is "Vigente", never "Programado". */
export function entryStatusText(entry: CalendarEntry): string {
  const type = entryType(entry);
  if (type === "need") return STATUS_LABELS[entry.status];
  if (type === "review") {
    if (entry.run_id !== null) return "Revisado";
    if (entry.status === "running") return "Revisando";
    if (entry.status === "paused") return "En pausa";
    return "Programada";
  }
  if (type === "done") return STATUS_LABELS[entry.status];
  if (entry.status === "paused") return "En pausa";
  if (type === "pay" && entry.status === "running") return "Creando solicitud";
  const byType: Record<"due" | "pay" | "charge" | "offer", string> = {
    due: "Vence",
    pay: "Solicitud en Belo",
    charge: "Se cobra solo",
    offer: "Vigente",
  };
  return byType[type];
}

/** Item-level status label (detail panel), with the offer fix applied. */
export function itemStatusText(
  kind: CalendarItemKind,
  status: CalendarItemStatus,
): string {
  if (kind === "offer" && status === "scheduled") return "Vigente";
  if (kind === "research" && status === "scheduled") return "Programada";
  return STATUS_LABELS[status];
}

export function sortEntries(entries: CalendarEntry[]): CalendarEntry[] {
  return [...entries].sort(
    (left, right) =>
      ENTRY_TYPE_ORDER.indexOf(entryType(left)) -
      ENTRY_TYPE_ORDER.indexOf(entryType(right)),
  );
}

/** "$48.320" for CLP, the full "1.234,50 USD" form for anything else. */
export function shortMoney(money: Money): string {
  if (money.currency === "CLP")
    return `$${formatAmount(money.amount, money.currency)}`;
  return formatMoney(money);
}

/** Sum of the amounts in the first currency found (mixed sums are not added). */
export function sumMoney(amounts: Money[]): Money | null {
  if (amounts.length === 0) return null;
  const currency = amounts[0].currency;
  const total = amounts
    .filter((money) => money.currency === currency)
    .reduce((sum, money) => sum + Number(money.amount), 0);
  return { amount: total.toFixed(2), currency };
}

/** The type an item reads as in its detail panel. */
export function itemEntryType(
  kind: CalendarItemKind,
  status: CalendarItemStatus,
): EntryType {
  if (NEEDS_YOU_STATUSES.has(status)) return "need";
  if (kind === "research") return "review";
  if (SETTLED.has(status)) return "done";
  if (kind === "offer") return "offer";
  if (kind === "subscription") return "charge";
  return "due";
}
