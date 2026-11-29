import { Icon } from "@/components/onboarding/forms/FormCard";
import type { OnboardingMessage } from "@/lib/onboardingTypes";

// While the agent reads statements it posts one progress line per PDF. A Gmail search can
// find dozens, so consecutive per-bank lines collapse into one summary card with counts per
// bank, and the raw lines stay one tap away.

type StatementEvent =
  | { kind: "found"; bank: string; count: number }
  | { kind: "status"; bank: string; status: StatementStatusKey }
  | { kind: "password_ok"; bank: string }
  | { kind: "file_failed"; bank: string; file: string };

type StatementStatusKey = "needs_password" | "extracted" | "flagged" | "failed";

// The fixed lines from backend/modules/onboarding/templates.py, read when a message has no data
// (sessions recorded before progress lines carried structured data).
const STATUS_BY_LABEL: Record<string, StatementStatusKey> = {
  "el PDF tiene clave": "needs_password",
  "movimientos leídos": "extracted",
  "PDF retenido para revisión": "flagged",
  "no pude leer un PDF": "failed",
};

const FOUND_PATTERN = /^(.+): (\d+) estados? de cuenta encontrados?$/;

function stringField(
  data: Record<string, unknown>,
  key: string,
): string | null {
  const value = data[key];
  return typeof value === "string" && value.length > 0 ? value : null;
}

function fromData(data: Record<string, unknown>): StatementEvent | null {
  const bank = stringField(data, "bank");
  const event = stringField(data, "event");
  if (!bank || !event) return null;
  if (event === "found" && typeof data.count === "number") {
    return { kind: "found", bank, count: data.count };
  }
  if (event === "status") {
    const status = stringField(data, "status");
    if (status && Object.values(STATUS_BY_LABEL).includes(status as never)) {
      return { kind: "status", bank, status: status as StatementStatusKey };
    }
    return null;
  }
  if (event === "password_ok") return { kind: "password_ok", bank };
  if (event === "file_failed") {
    return { kind: "file_failed", bank, file: stringField(data, "file") ?? "" };
  }
  return null;
}

function fromText(text: string): StatementEvent | null {
  const found = FOUND_PATTERN.exec(text);
  if (found) return { kind: "found", bank: found[1], count: Number(found[2]) };
  const split = text.lastIndexOf(": ");
  if (split <= 0) return null;
  const bank = text.slice(0, split);
  const label = text.slice(split + 2);
  if (label === "clave correcta") return { kind: "password_ok", bank };
  const status = STATUS_BY_LABEL[label];
  return status ? { kind: "status", bank, status } : null;
}

/** The statement event a progress message describes, or null for other progress lines. */
export function statementEvent(
  message: OnboardingMessage,
): StatementEvent | null {
  if (message.kind !== "progress") return null;
  if (message.data) return fromData(message.data);
  return message.text ? fromText(message.text) : null;
}

type BankTally = {
  bank: string;
  found: number;
  locked: number;
  read: number;
  held: number;
  failed: number;
  unlocked: boolean;
};

function tally(events: StatementEvent[]): BankTally[] {
  const banks = new Map<string, BankTally>();
  for (const event of events) {
    const row = banks.get(event.bank) ?? {
      bank: event.bank,
      found: 0,
      locked: 0,
      read: 0,
      held: 0,
      failed: 0,
      unlocked: false,
    };
    if (event.kind === "found") row.found += event.count;
    if (event.kind === "password_ok") row.unlocked = true;
    if (event.kind === "file_failed") row.failed += 1;
    if (event.kind === "status") {
      if (event.status === "needs_password") row.locked += 1;
      if (event.status === "extracted") row.read += 1;
      if (event.status === "flagged") row.held += 1;
      if (event.status === "failed") row.failed += 1;
    }
    banks.set(event.bank, row);
  }
  return [...banks.values()];
}

function plural(count: number, one: string, many: string): string {
  return `${count} ${count === 1 ? one : many}`;
}

function tallyParts(row: BankTally): string[] {
  const parts: string[] = [];
  if (row.found > 0) parts.push(plural(row.found, "encontrado", "encontrados"));
  if (row.read > 0) parts.push(plural(row.read, "leído", "leídos"));
  if (row.locked > 0) parts.push(plural(row.locked, "con clave", "con clave"));
  if (row.held > 0) parts.push(plural(row.held, "retenido", "retenidos"));
  if (row.failed > 0) {
    parts.push(plural(row.failed, "sin poder leer", "sin poder leer"));
  }
  if (row.unlocked) parts.push("clave correcta");
  return parts;
}

function headline(rows: BankTally[]): string {
  const found = rows.reduce((sum, row) => sum + row.found, 0);
  const handled = rows.reduce(
    (sum, row) => sum + row.read + row.locked + row.held + row.failed,
    0,
  );
  const total = Math.max(found, handled);
  if (total === 0) return "Claves revisadas";
  const banks = plural(rows.length, "banco", "bancos");
  return `${plural(total, "estado de cuenta", "estados de cuenta")} · ${banks}`;
}

/** Identical lines (one per PDF) shown once with how many times they appeared, in first-seen order. */
function repeatedLines(messages: OnboardingMessage[]): [string, number][] {
  const counts = new Map<string, number>();
  for (const message of messages) {
    if (!message.text) continue;
    counts.set(message.text, (counts.get(message.text) ?? 0) + 1);
  }
  return [...counts.entries()];
}

export function StatementProgressGroup({
  messages,
}: {
  messages: OnboardingMessage[];
}) {
  const events = messages
    .map(statementEvent)
    .filter((event): event is StatementEvent => event !== null);
  const rows = tally(events);
  return (
    <div className="flex flex-col gap-3 rounded-xl bg-cloud px-4 py-3.5 sm:ml-10">
      <p className="flex items-center gap-2 font-medium text-inkstone text-sm">
        <Icon name="file" />
        {headline(rows)}
      </p>
      <ul className="flex flex-col">
        {rows.map((row) => (
          <li
            key={row.bank}
            className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 border-mist border-t py-2 text-[13px] first:border-t-0"
          >
            <span className="font-medium text-inkstone">{row.bank}</span>
            <span className="text-slate tabular-nums">
              {tallyParts(row).join(" · ")}
            </span>
          </li>
        ))}
      </ul>
      <details className="group text-[13px]">
        <summary className="flex min-h-8 w-fit cursor-pointer list-none items-center gap-1.5 rounded-md text-slate transition-colors hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet [&::-webkit-details-marker]:hidden">
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            className="size-3.5 transition-transform group-open:rotate-90"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="m6 4 4 4-4 4" />
          </svg>
          <span className="group-open:hidden">
            Ver detalle ({messages.length} avisos)
          </span>
          <span className="hidden group-open:inline">Ocultar detalle</span>
        </summary>
        <ol className="mt-2 flex max-h-60 flex-col gap-1.5 overflow-y-auto pr-2 text-slate">
          {repeatedLines(messages).map(([text, count]) => (
            <li key={text} className="flex justify-between gap-4">
              <span>{text}</span>
              {count > 1 && (
                <span className="shrink-0 text-smoke tabular-nums">
                  ×{count}
                </span>
              )}
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
