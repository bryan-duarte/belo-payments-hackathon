import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { BeloOrderCard } from "@/components/runs/BeloOrderCard";
import { FindingsList } from "@/components/runs/FindingsList";
import { StatusTag } from "@/components/runs/StatusTag";
import { ApiError, api } from "@/lib/api";
import { dayLabel } from "@/lib/calendarDates";
import {
  type CalendarItem,
  type CalendarItemUpdate,
  KIND_LABELS,
  NEEDS_YOU_STATUSES,
  type Offer,
  STATUS_LABELS,
} from "@/lib/calendarTypes";
import { formatMoney, formatTimestamp } from "@/lib/format";
import type { RunView } from "@/lib/types";

const FREQUENCY_DAYS = [7, 14, 30];
const PAYABLE_KINDS = new Set(["bill", "card_statement"]);
const RUNNABLE_STATUSES = new Set(["scheduled", "failed"]);
const CLOSED_STATUSES = new Set(["paid", "cancelled"]);

function actionError(error: unknown): string {
  if (error instanceof ApiError && error.status === 409) return error.message;
  if (error instanceof ApiError && error.status === 422) return error.message;
  return "Could not save it. Try again.";
}

function ItemStatus({ item }: { item: CalendarItem }) {
  const needsYou = NEEDS_YOU_STATUSES.has(item.status);
  const tone = needsYou
    ? "bg-belo text-white"
    : item.status === "paid" || item.status === "done"
      ? "bg-ink text-white"
      : "border border-ink text-ink";
  return (
    <span
      className={`inline-flex shrink-0 items-center self-start rounded-full px-2.5 py-0.5 font-medium text-xs ${tone}`}
    >
      {needsYou
        ? `Needs you · ${STATUS_LABELS[item.status]}`
        : STATUS_LABELS[item.status]}
    </span>
  );
}

function facts(item: CalendarItem): [string, string][] {
  const rows: [string, string][] = [];
  if (item.payee) rows.push(["Payee", item.payee]);
  if (item.amount) rows.push(["Amount", formatMoney(item.amount)]);
  if (item.due_date) rows.push(["Due", dayLabel(item.due_date)]);
  if (item.planned_date)
    rows.push(["Planned pay day", dayLabel(item.planned_date)]);
  if (item.next_run_at && item.status === "scheduled") {
    rows.push(["Next run", formatTimestamp(item.next_run_at)]);
  }
  if (item.frequency_days) rows.push(["Every", `${item.frequency_days} days`]);
  return rows;
}

function RunHistory({ runs }: { runs: RunView[] | null }) {
  if (runs === null) {
    return <span aria-hidden className="h-10 rounded-lg bg-sunken" />;
  }
  if (runs.length === 0) {
    return (
      <p className="text-muted text-sm">The agent has not run this yet.</p>
    );
  }
  return (
    <ol className="flex flex-col">
      {runs.map((run) => (
        <li key={run.id}>
          <Link
            href={`/inbox?item=${run.id}`}
            className="flex items-start justify-between gap-3 border-line border-t py-2.5 text-sm transition-colors hover:text-belo focus-visible:outline-2 focus-visible:outline-ink"
          >
            <span className="flex min-w-0 flex-col">
              <span>{formatTimestamp(run.created_at)}</span>
              {run.summary && (
                <span className="line-clamp-2 text-muted text-xs">
                  {run.summary}
                </span>
              )}
            </span>
            <span className="flex shrink-0 items-center gap-2">
              <StatusTag status={run.status} />
              <span aria-hidden>›</span>
            </span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function ResearchControls({
  item,
  onChange,
  onRunNow,
  busy,
}: {
  item: CalendarItem;
  onChange: (change: CalendarItemUpdate) => void;
  onRunNow: () => void;
  busy: boolean;
}) {
  const isPaused = item.status === "paused";
  return (
    <div className="flex flex-col gap-3">
      <label className="flex flex-col gap-1 text-sm">
        <span className="text-muted text-xs">How often</span>
        <select
          value={item.frequency_days ?? FREQUENCY_DAYS[0]}
          disabled={busy}
          onChange={(event) =>
            onChange({ frequency_days: Number(event.target.value) })
          }
          className={INPUT_CLASS}
        >
          {FREQUENCY_DAYS.map((days) => (
            <option key={days} value={days}>
              Every {days} days
            </option>
          ))}
        </select>
      </label>
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={onRunNow}
          disabled={busy || !RUNNABLE_STATUSES.has(item.status)}
          className={PRIMARY_BUTTON_CLASS}
        >
          Run now
        </button>
        <button
          type="button"
          onClick={() => onChange({ paused: !isPaused })}
          disabled={busy || !(isPaused || item.status === "scheduled")}
          className={GHOST_BUTTON_CLASS}
        >
          {isPaused ? "Resume" : "Pause"}
        </button>
      </div>
    </div>
  );
}

export function ItemPanel({
  itemId,
  onClose,
  onChanged,
}: {
  itemId: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const router = useRouter();
  const [item, setItem] = useState<CalendarItem | null>(null);
  const [runs, setRuns] = useState<RunView[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionErrorText, setActionErrorText] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    Promise.all([api.calendarItem(itemId), api.calendarItemRuns(itemId)])
      .then(([loadedItem, loadedRuns]) => {
        setItem(loadedItem);
        setRuns(loadedRuns);
        setLoadError(null);
      })
      .catch(() => setLoadError("Could not load this item."));
  }, [itemId]);

  useEffect(load, [load]);

  async function act<T>(action: () => Promise<T>): Promise<T | null> {
    setBusy(true);
    setActionErrorText(null);
    try {
      return await action();
    } catch (error) {
      setActionErrorText(actionError(error));
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function change(update: CalendarItemUpdate) {
    const updated = await act(() => api.updateCalendarItem(itemId, update));
    if (updated) {
      setItem(updated);
      onChanged();
    }
  }

  async function runNow() {
    const started = await act(() => api.runCalendarItem(itemId));
    if (started) router.push(`/inbox?item=${started.run_id}`);
  }

  async function markPaid() {
    const updated = await act(() => api.markPaid(itemId));
    if (updated) {
      setItem(updated);
      onChanged();
    }
  }

  if (loadError) {
    return (
      <p role="alert" className={`${ERROR_CLASS} m-4`}>
        {loadError}
      </p>
    );
  }
  if (item === null) {
    return (
      <div aria-hidden className="flex flex-col gap-3 p-4">
        <span className="h-3 w-24 rounded-full bg-sunken" />
        <span className="h-8 w-3/4 rounded-lg bg-sunken" />
        <span className="h-24 rounded-lg bg-sunken" />
      </div>
    );
  }

  const isPayable = PAYABLE_KINDS.has(item.kind);
  return (
    <article className="flex flex-col gap-5 p-4">
      <header className="flex flex-col gap-2">
        <div className="flex items-center justify-between gap-3">
          <span className="font-medium text-muted text-xs uppercase tracking-wide">
            {KIND_LABELS[item.kind]}
          </span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-full px-2 text-muted text-sm transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-ink"
          >
            Close
          </button>
        </div>
        <h2 className="font-serif text-[28px] leading-tight">{item.title}</h2>
        <ItemStatus item={item} />
      </header>
      <dl className="grid grid-cols-2 gap-3">
        {facts(item).map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-muted text-xs">{label}</dt>
            <dd className="text-sm">{value}</dd>
          </div>
        ))}
      </dl>
      {item.kind === "offer" && (
        <FindingsList offers={[item.details as unknown as Offer]} />
      )}
      {item.kind === "research" && (
        <ResearchControls
          item={item}
          onChange={change}
          onRunNow={runNow}
          busy={busy}
        />
      )}
      {isPayable && item.order && (
        <BeloOrderCard
          key={`${item.id}-${item.status}`}
          itemId={item.id}
          order={item.order}
          isPaid={item.status === "paid"}
          onPaid={() => {
            load();
            onChanged();
          }}
        />
      )}
      {isPayable && !item.order && !CLOSED_STATUSES.has(item.status) && (
        <div className="flex flex-col gap-2">
          <p className="text-muted text-sm">
            The agent prepares a Belo order on the planned pay day.
          </p>
          <button
            type="button"
            onClick={markPaid}
            disabled={busy}
            className={`${GHOST_BUTTON_CLASS} self-start`}
          >
            Mark as paid
          </button>
        </div>
      )}
      {actionErrorText && (
        <p role="alert" className={ERROR_CLASS}>
          {actionErrorText}
        </p>
      )}
      {item.kind !== "subscription" && item.kind !== "offer" && (
        <section className="flex flex-col gap-2">
          <h3 className="font-medium text-muted text-xs uppercase tracking-wide">
            Runs
          </h3>
          <RunHistory runs={runs} />
        </section>
      )}
    </article>
  );
}
