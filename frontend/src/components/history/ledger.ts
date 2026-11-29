import { formatAmount } from "@/lib/format";
import { withFrom } from "@/lib/navigation";
import type { AuditRecord } from "@/lib/types";

// Status pill tones follow the DESIGN.md console status table.
export type EventTone = "done" | "pending" | "stopped" | "neutral";

const EVENTS: Record<string, { label: string; tone: EventTone }> = {
  "run.started": { label: "Ejecución iniciada", tone: "pending" },
  "run.completed": { label: "Ejecución completada", tone: "done" },
  "run.failed": { label: "Ejecución fallida", tone: "stopped" },
  "run.stopped": { label: "Ejecución detenida", tone: "stopped" },
  "operation.pending_approval": {
    label: "Esperando aprobación",
    tone: "pending",
  },
  "operation.executed": { label: "Pago realizado", tone: "done" },
  "operation.blocked": { label: "Pago bloqueado", tone: "stopped" },
  "operation.rejected": { label: "Pago rechazado", tone: "stopped" },
  "suggestion.created": { label: "Sugerencia", tone: "neutral" },
  "policy.updated": { label: "Reglas actualizadas", tone: "neutral" },
  "gmail.connected": { label: "Gmail conectado", tone: "neutral" },
  "message.flagged": { label: "Mensaje marcado", tone: "neutral" },
  "statement.ingested": { label: "Estado de cuenta leído", tone: "neutral" },
  "memory.generated": { label: "Recuerdo guardado", tone: "neutral" },
  "calendar.item_created": { label: "Agregado al calendario", tone: "neutral" },
  "calendar.item_due": { label: "Pago por vencer", tone: "pending" },
  "bill.detected": { label: "Cuenta detectada", tone: "neutral" },
  "belo_order.prepared": { label: "Orden en Belo lista", tone: "pending" },
  "belo_order.paid": { label: "Orden en Belo pagada", tone: "done" },
  "onboarding.completed": { label: "Configuración terminada", tone: "neutral" },
};

// A small marker before the event label: filled for done, outlined for pending, hollow gray otherwise.
export const TONE_DOT_CLASS: Record<EventTone, string> = {
  done: "bg-inkstone",
  pending: "border-[1.5px] border-graphite",
  stopped: "bg-ash",
  neutral: "border-[1.5px] border-ash",
};

export function eventInfo(eventType: string) {
  return EVENTS[eventType] ?? { label: eventType, tone: "neutral" as const };
}

export type LedgerFilter = "all" | "payments" | "stopped" | "rules";

export const FILTERS: { id: LedgerFilter; label: string }[] = [
  { id: "all", label: "Todos" },
  { id: "payments", label: "Pagos" },
  { id: "stopped", label: "Detenidos" },
  { id: "rules", label: "Cambios de reglas" },
];

export function matchesFilter(
  record: AuditRecord,
  filter: LedgerFilter,
): boolean {
  const type = record.event_type;
  if (filter === "payments") {
    return type.startsWith("operation.") || type.startsWith("belo_order.");
  }
  if (filter === "stopped") return eventInfo(type).tone === "stopped";
  if (filter === "rules") return type === "policy.updated";
  return true;
}

function payloadText(record: AuditRecord, key: string): string | null {
  const value = record.payload[key];
  return typeof value === "string" && value !== "" ? value : null;
}

export function recordAmount(record: AuditRecord): string | null {
  const amount = payloadText(record, "amount");
  const currency = payloadText(record, "currency");
  return amount && currency
    ? `${formatAmount(amount, currency)} ${currency}`
    : null;
}

// Every agent run is listed in the inbox under its run id, so records tied to a run can open there.
export function inboxHref(record: AuditRecord): string | null {
  const runId = payloadText(record, "run_id");
  return runId ? withFrom(`/inbox?item=${runId}`, "/history") : null;
}

function csvCell(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

export function ledgerCsv(records: AuditRecord[]): string {
  const header = ["#", "Cuándo", "Evento", "Qué pasó", "Monto", "Hash"];
  const rows = records.map((record) => [
    String(record.seq),
    record.occurred_at,
    eventInfo(record.event_type).label,
    record.summary,
    recordAmount(record) ?? "",
    record.hash,
  ]);
  return [header, ...rows].map((row) => row.map(csvCell).join(",")).join("\n");
}
