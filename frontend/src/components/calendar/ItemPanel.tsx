import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { KindIcon, StatusPill } from "@/components/calendar/EntryChip";
import {
  CARD_CLASS,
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

function tiles(item: CalendarItem): [string, string][] {
  const rows: [string, string][] = [];
  if (item.amount) rows.push(["Amount", formatMoney(item.amount)]);
  if (item.due_date) rows.push(["Due", dayLabel(item.due_date)]);
  if (item.planned_date)
    rows.push(["Planned pay day", dayLabel(item.planned_date)]);
  if (item.next_run_at && item.status === "scheduled") {
    rows.push(["Next run", formatTimestamp(item.next_run_at)]);
  }
  return rows;
}

function dateLine(item: CalendarItem): string | null {
  const parts: string[] = [];
  if (item.planned_date) parts.push(`Pay by ${dayLabel(item.planned_date)}`);
  if (item.due_date) parts.push(`due ${dayLabel(item.due_date)}`);
  return parts.length > 0 ? parts.join(" · ") : null;
}

function RunHistory({ runs }: { runs: RunView[] | null }) {
  if (runs === null) {
    return <span aria-hidden className="h-10 rounded-lg bg-cloud" />;
  }
  if (runs.length === 0) {
    return (
      <p className="text-slate text-sm">The agent has not run this yet.</p>
    );
  }
  return (
    <ol className="flex flex-col">
      {runs.map((run) => (
        <li key={run.id}>
          <Link
            href={`/inbox?item=${run.id}`}
            className="flex min-h-12 items-start justify-between gap-3 border-mist border-t py-2.5 text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet"
          >
            <span className="flex min-w-0 flex-col">
              <span className="text-inkstone">
                {formatTimestamp(run.created_at)}
              </span>
              {run.summary && (
                <span className="line-clamp-2 text-slate text-xs">
                  {run.summary}
                </span>
              )}
            </span>
            <span className="flex shrink-0 items-center gap-2">
              <StatusTag status={run.status} />
              <span aria-hidden className="text-smoke">
                ›
              </span>
            </span>
          </Link>
        </li>
      ))}
    </ol>
  );
}

function FrequencySelect({
  item,
  onChange,
  busy,
}: {
  item: CalendarItem;
  onChange: (change: CalendarItemUpdate) => void;
  busy: boolean;
}) {
  return (
    <select
      aria-label="How often"
      value={item.frequency_days ?? FREQUENCY_DAYS[0]}
      disabled={busy}
      onChange={(event) =>
        onChange({ frequency_days: Number(event.target.value) })
      }
      className={`${INPUT_CLASS} w-auto`}
    >
      {FREQUENCY_DAYS.map((days) => (
        <option key={days} value={days}>
          Every {days} days
        </option>
      ))}
    </select>
  );
}

function ResearchActions({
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
    <>
      <button
        type="button"
        onClick={() => onChange({ paused: !isPaused })}
        disabled={busy || !(isPaused || item.status === "scheduled")}
        className={GHOST_BUTTON_CLASS}
      >
        {isPaused ? "Resume" : "Pause"}
      </button>
      <button
        type="button"
        onClick={onRunNow}
        disabled={busy || !RUNNABLE_STATUSES.has(item.status)}
        className={PRIMARY_BUTTON_CLASS}
      >
        Run now
      </button>
    </>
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
      <div className="flex flex-wrap items-center gap-3">
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
        <button type="button" onClick={onClose} className={GHOST_BUTTON_CLASS}>
          Close
        </button>
      </div>
    );
  }
  if (item === null) {
    return (
      <div aria-hidden className="flex flex-col gap-5">
        <span className="h-3 w-28 rounded-full bg-cloud" />
        <span className="h-8 w-2/3 rounded-lg bg-cloud" />
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <span className="h-[72px] rounded-2xl bg-cloud" />
          <span className="h-[72px] rounded-2xl bg-cloud" />
        </div>
        <div className="grid gap-4 md:grid-cols-2">
          <span className="h-44 rounded-2xl bg-cloud" />
          <span className="h-44 rounded-2xl bg-cloud" />
        </div>
      </div>
    );
  }

  const isPayable = PAYABLE_KINDS.has(item.kind);
  const isResearch = item.kind === "research";
  const subline = dateLine(item);
  const tileRows = tiles(item);
  const showMarkPaid =
    isPayable && !item.order && !CLOSED_STATUSES.has(item.status);
  const hasSideCard =
    (isPayable && item.order !== null) || showMarkPaid || item.kind === "offer";
  return (
    <article className="flex flex-col gap-5">
      <header className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="eyebrow flex items-center gap-2">
            <KindIcon kind={item.kind} />
            {KIND_LABELS[item.kind]}
          </span>
          <div className="flex flex-wrap items-center gap-2">
            {isResearch && (
              <ResearchActions
                item={item}
                onChange={change}
                onRunNow={runNow}
                busy={busy}
              />
            )}
            <button
              type="button"
              onClick={onClose}
              className={GHOST_BUTTON_CLASS}
            >
              Close
            </button>
          </div>
        </div>
        <h2 className="font-bold text-[26px] text-inkstone leading-[1.2] tracking-[-0.01em]">
          {item.title}
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {NEEDS_YOU_STATUSES.has(item.status) && (
            <span className="sr-only">Needs you:</span>
          )}
          <StatusPill status={item.status} />
          {subline && <span className="text-[13px] text-slate">{subline}</span>}
        </div>
      </header>
      {tileRows.length > 0 && (
        <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {tileRows.map(([label, value]) => (
            <div
              key={label}
              className="flex flex-col gap-1 rounded-2xl bg-cloud px-4 py-3.5"
            >
              <dt className="eyebrow">{label}</dt>
              <dd className="font-bold text-inkstone text-lg tabular-nums">
                {value}
              </dd>
            </div>
          ))}
        </dl>
      )}
      {actionErrorText && (
        <p role="alert" className={ERROR_CLASS}>
          {actionErrorText}
        </p>
      )}
      <div
        className={`grid items-start gap-4 ${hasSideCard ? "md:grid-cols-2" : ""}`}
      >
        <section className={`${CARD_CLASS} flex flex-col gap-3 p-5`}>
          <h3 className="font-bold text-base text-inkstone">Item</h3>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2.5 text-[13px]">
            <dt className="text-slate">Kind</dt>
            <dd className="text-right text-inkstone">
              {KIND_LABELS[item.kind]}
            </dd>
            {item.payee && (
              <>
                <dt className="text-slate">Payee</dt>
                <dd className="text-right text-inkstone">{item.payee}</dd>
              </>
            )}
            {isResearch ? (
              <>
                <dt className="self-center text-slate">How often</dt>
                <dd className="text-right">
                  <FrequencySelect item={item} onChange={change} busy={busy} />
                </dd>
              </>
            ) : (
              item.frequency_days && (
                <>
                  <dt className="text-slate">How often</dt>
                  <dd className="text-right text-inkstone">
                    Every {item.frequency_days} days
                  </dd>
                </>
              )
            )}
            {item.last_run_at && (
              <>
                <dt className="text-slate">Last run</dt>
                <dd className="text-right text-inkstone">
                  {formatTimestamp(item.last_run_at)}
                </dd>
              </>
            )}
          </dl>
        </section>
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
        {showMarkPaid && (
          <section className={`${CARD_CLASS} flex flex-col gap-3 p-5`}>
            <h3 className="font-bold text-base text-inkstone">Belo order</h3>
            <p className="text-slate text-sm">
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
          </section>
        )}
        {item.kind === "offer" && (
          <section className={`${CARD_CLASS} flex flex-col gap-3 p-5`}>
            <h3 className="font-bold text-base text-inkstone">
              What the agent found
            </h3>
            <FindingsList offers={[item.details as unknown as Offer]} />
          </section>
        )}
      </div>
      {item.kind !== "subscription" && item.kind !== "offer" && (
        <section className={`${CARD_CLASS} flex flex-col gap-2 p-5`}>
          <h3 className="font-bold text-base text-inkstone">Runs</h3>
          <RunHistory runs={runs} />
        </section>
      )}
    </article>
  );
}
