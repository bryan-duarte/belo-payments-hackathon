import { formatAmount } from "@/lib/format";
import type { AuditRecord } from "@/lib/types";

// Status pill tones follow the DESIGN.md console status table.
export type EventTone = "done" | "pending" | "stopped" | "neutral";

const EVENTS: Record<string, { label: string; tone: EventTone }> = {
  "run.started": { label: "Run started", tone: "pending" },
  "run.completed": { label: "Run completed", tone: "done" },
  "run.failed": { label: "Run failed", tone: "stopped" },
  "run.stopped": { label: "Run stopped", tone: "stopped" },
  "operation.pending_approval": {
    label: "Waiting for approval",
    tone: "pending",
  },
  "operation.executed": { label: "Payment made", tone: "done" },
  "operation.blocked": { label: "Payment blocked", tone: "stopped" },
  "operation.rejected": { label: "Payment rejected", tone: "stopped" },
  "suggestion.created": { label: "Suggestion", tone: "neutral" },
  "policy.updated": { label: "Rules updated", tone: "neutral" },
  "gmail.connected": { label: "Gmail connected", tone: "neutral" },
  "message.flagged": { label: "Message flagged", tone: "neutral" },
  "statement.ingested": { label: "Statement read", tone: "neutral" },
  "memory.generated": { label: "Memory saved", tone: "neutral" },
  "calendar.item_created": { label: "Added to calendar", tone: "neutral" },
  "calendar.item_due": { label: "Payment due", tone: "pending" },
  "bill.detected": { label: "Bill detected", tone: "neutral" },
  "belo_order.prepared": { label: "Belo order ready", tone: "pending" },
  "belo_order.paid": { label: "Belo order paid", tone: "done" },
  "onboarding.completed": { label: "Setup finished", tone: "neutral" },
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
  { id: "all", label: "All" },
  { id: "payments", label: "Payments" },
  { id: "stopped", label: "Stopped" },
  { id: "rules", label: "Rules changes" },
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
  return amount && currency ? `${formatAmount(amount)} ${currency}` : null;
}

// Every agent run is listed in the inbox under its run id, so records tied to a run can open there.
export function inboxHref(record: AuditRecord): string | null {
  const runId = payloadText(record, "run_id");
  return runId ? `/inbox?item=${runId}` : null;
}

function csvCell(value: string): string {
  return /[",\n]/.test(value) ? `"${value.replaceAll('"', '""')}"` : value;
}

export function ledgerCsv(records: AuditRecord[]): string {
  const header = ["#", "When", "Event", "What happened", "Amount", "Hash"];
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
