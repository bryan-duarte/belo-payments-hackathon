// Mirror of backend/contracts/calendar.py.
import type { Money } from "@/lib/types";

export type CalendarItemKind =
  | "research"
  | "bill"
  | "card_statement"
  | "subscription"
  | "offer";

export type CalendarItemStatus =
  | "scheduled"
  | "running"
  | "awaiting_payment"
  | "paid"
  | "done"
  | "paused"
  | "cancelled"
  | "failed"
  | "blocked";

export type CalendarMarker = "run" | "planned" | "due" | "charge" | "offer";

export type CalendarEntry = {
  item_id: string;
  kind: CalendarItemKind;
  on: string;
  marker: CalendarMarker;
  title: string;
  amount: Money | null;
  status: CalendarItemStatus;
  run_id: string | null;
  is_projection: boolean;
};

export type CalendarWindow = {
  start: string;
  end: string;
  entries: CalendarEntry[];
};

export type BeloOrder = {
  payee: string;
  amount: Money;
  reference: string | null;
  pay_by: string;
  console_url: string;
  notes: string[];
  prepared_by_run: string;
  prepared_at: string;
};

export type Offer = {
  title: string;
  source_url: string;
  requires: string | null;
  discount: string | null;
  valid_on: string | null;
  valid_until: string | null;
};

export type CalendarItem = {
  id: string;
  owner_id: string;
  kind: CalendarItemKind;
  status: CalendarItemStatus;
  title: string;
  subject_key: string | null;
  payee: string | null;
  amount: Money | null;
  due_date: string | null;
  planned_date: string | null;
  next_run_at: string | null;
  frequency_days: number | null;
  last_run_id: string | null;
  last_run_at: string | null;
  source: string;
  source_ref: string | null;
  fingerprint: string;
  details: Record<string, unknown>;
  order: BeloOrder | null;
  user_edited: boolean;
  created_at: string;
  updated_at: string;
};

export type CalendarItemUpdate = {
  frequency_days?: number;
  planned_date?: string;
  paused?: boolean;
};

export const NEEDS_YOU_STATUSES: ReadonlySet<CalendarItemStatus> = new Set([
  "awaiting_payment",
  "failed",
]);

export const STATUS_LABELS: Record<CalendarItemStatus, string> = {
  scheduled: "Programado",
  running: "En curso",
  awaiting_payment: "Por aprobar",
  paid: "Pagado",
  done: "Hecho",
  paused: "En pausa",
  cancelled: "Cancelado",
  failed: "Falló",
  blocked: "Bloqueada",
};

export const KIND_LABELS: Record<CalendarItemKind, string> = {
  research: "Investigación",
  bill: "Cuenta",
  card_statement: "Estado de cuenta",
  subscription: "Suscripción",
  offer: "Oferta",
};
