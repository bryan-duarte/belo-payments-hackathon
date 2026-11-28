import { useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { api } from "@/lib/api";
import { dayLabel } from "@/lib/calendarDates";
import type { BeloOrder } from "@/lib/calendarTypes";
import { formatMoney, formatTimestamp } from "@/lib/format";

export type OrderCheck = { id: string; result: string; reason: string };

const CHECK_LABELS: Record<string, string> = {
  pass: "Pass",
  warn: "Look first",
  fail: "Fail",
};

const CHECK_TONES: Record<string, string> = {
  pass: "bg-ink text-white",
  warn: "border border-ink text-ink",
  fail: "bg-sunken text-ink",
};

function CheckRows({ checks }: { checks: OrderCheck[] }) {
  return (
    <ul className="flex flex-col gap-2">
      {checks.map((check) => (
        <li key={check.id} className="flex items-start gap-3 text-sm">
          <span
            className={`inline-flex w-20 shrink-0 justify-center rounded-full px-2.5 py-0.5 font-medium text-xs ${CHECK_TONES[check.result] ?? CHECK_TONES.warn}`}
          >
            {CHECK_LABELS[check.result] ?? check.result}
          </span>
          <span>{check.reason}</span>
        </li>
      ))}
    </ul>
  );
}

export function BeloOrderCard({
  itemId,
  order,
  checks = [],
  isPaid,
  onPaid,
}: {
  itemId: string;
  order: BeloOrder;
  checks?: OrderCheck[];
  isPaid: boolean;
  onPaid?: () => void;
}) {
  const [paid, setPaid] = useState(isPaid);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function markPaid() {
    setBusy(true);
    setError(null);
    try {
      await api.markPaid(itemId);
      setPaid(true);
      onPaid?.();
    } catch {
      setError("Could not save it. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const facts = [
    ["Pay by", dayLabel(order.pay_by)],
    ["Reference", order.reference ?? "None"],
    ["Prepared", formatTimestamp(order.prepared_at)],
  ];

  return (
    <article className={`${CARD_CLASS} flex flex-col gap-4`}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <span className="font-medium text-muted text-xs uppercase tracking-wide">
            Belo order
          </span>
          <p className="font-medium text-lg">
            {formatMoney(order.amount)} to {order.payee}
          </p>
        </div>
        <span
          className={`inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 font-medium text-xs ${paid ? "bg-ink text-white" : "border border-ink text-ink"}`}
        >
          {paid ? "Paid" : "Ready to pay"}
        </span>
      </header>
      <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        {facts.map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-muted text-xs">{label}</dt>
            <dd className="text-sm">{value}</dd>
          </div>
        ))}
      </dl>
      {checks.length > 0 && <CheckRows checks={checks} />}
      {order.notes.map((note) => (
        <p key={note} className="rounded-lg bg-sunken px-4 py-3 text-sm">
          {note}
        </p>
      ))}
      {!paid && (
        <div className="flex flex-col gap-2">
          <div className="flex flex-wrap gap-2">
            <a
              href={order.console_url}
              target="_blank"
              rel="noopener noreferrer"
              className={PRIMARY_BUTTON_CLASS}
            >
              Open Belo
            </a>
            <button
              type="button"
              onClick={markPaid}
              disabled={busy}
              className={GHOST_BUTTON_CLASS}
            >
              {busy ? "Saving..." : "Mark as paid"}
            </button>
          </div>
          <p className="text-muted text-xs">
            You pay in Belo. &quot;Mark as paid&quot; only tells the agent that
            you paid. This app moves no money.
          </p>
        </div>
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </article>
  );
}
