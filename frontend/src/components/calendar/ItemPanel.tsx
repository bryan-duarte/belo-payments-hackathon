import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { StatusPill, TypeIcon } from "@/components/calendar/EntryChip";
import { itemEntryType } from "@/components/calendar/entryTypes";
import { plainPreview } from "@/components/console/AgentText";
import { BackButton } from "@/components/console/BackButton";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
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
import { useCurrentPath, withFrom } from "@/lib/navigation";
import type { RunView } from "@/lib/types";

const FREQUENCY_DAYS = [7, 14, 30];
const PAYABLE_KINDS = new Set(["bill", "card_statement"]);
const RUNNABLE_STATUSES = new Set(["scheduled", "failed"]);
const CLOSED_STATUSES = new Set(["paid", "cancelled"]);

function actionError(error: unknown): string {
  if (error instanceof ApiError && error.status === 409) return error.message;
  if (error instanceof ApiError && error.status === 422) return error.message;
  return "No pudimos guardarlo. Inténtalo de nuevo.";
}

function tiles(item: CalendarItem): [string, string][] {
  const rows: [string, string][] = [];
  if (item.amount) rows.push(["Monto", formatMoney(item.amount)]);
  if (item.due_date) rows.push(["Vence", dayLabel(item.due_date)]);
  if (item.planned_date)
    rows.push(["Día de pago planificado", dayLabel(item.planned_date)]);
  if (item.next_run_at && item.status === "scheduled") {
    rows.push(["Próxima ejecución", formatTimestamp(item.next_run_at)]);
  }
  return rows;
}

function dateLine(item: CalendarItem): string | null {
  const parts: string[] = [];
  if (item.planned_date)
    parts.push(`Pagar a más tardar el ${dayLabel(item.planned_date)}`);
  if (item.due_date) parts.push(`vence el ${dayLabel(item.due_date)}`);
  return parts.length > 0 ? parts.join(" · ") : null;
}

function RunHistory({ runs }: { runs: RunView[] | null }) {
  const from = useCurrentPath();
  if (runs === null) {
    return <span aria-hidden className="h-14 rounded-[10px] bg-cloud" />;
  }
  if (runs.length === 0) {
    return (
      <p className="text-slate text-sm">El agente aún no ha ejecutado esto.</p>
    );
  }
  return (
    <ol className="flex flex-col">
      {runs.map((run) => (
        <li key={run.id} className="border-mist border-t first:border-t-0">
          <Link
            href={withFrom(`/inbox?item=${run.id}`, from)}
            className="-mx-3 flex min-h-14 items-center justify-between gap-4 rounded-[10px] px-3 py-3 text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet"
          >
            <span className="flex min-w-0 flex-col gap-0.5">
              <span className="font-medium text-inkstone">
                {formatTimestamp(run.created_at)}
              </span>
              {run.summary && (
                <span className="line-clamp-2 max-w-[68ch] text-[13px] text-slate">
                  {plainPreview(run.summary)}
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
      aria-label="Frecuencia"
      value={item.frequency_days ?? FREQUENCY_DAYS[0]}
      disabled={busy}
      onChange={(event) =>
        onChange({ frequency_days: Number(event.target.value) })
      }
      className={`${INPUT_CLASS} max-w-[220px]`}
    >
      {FREQUENCY_DAYS.map((days) => (
        <option key={days} value={days}>
          Cada {days} días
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
        {isPaused ? "Reanudar" : "Pausar"}
      </button>
      <button
        type="button"
        onClick={onRunNow}
        disabled={busy || !RUNNABLE_STATUSES.has(item.status)}
        className={PRIMARY_BUTTON_CLASS}
      >
        Ejecutar ahora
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
  const from = useCurrentPath();
  const [item, setItem] = useState<CalendarItem | null>(null);
  const [runs, setRuns] = useState<RunView[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [actionErrorText, setActionErrorText] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // State updates land after a re-render, so a fast second click could start a second run.
  const isRunStarting = useRef(false);

  const load = useCallback(() => {
    Promise.all([api.calendarItem(itemId), api.calendarItemRuns(itemId)])
      .then(([loadedItem, loadedRuns]) => {
        setItem(loadedItem);
        setRuns(loadedRuns);
        setLoadError(null);
      })
      .catch(() => setLoadError("No pudimos cargar este elemento."));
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
    if (isRunStarting.current) return;
    isRunStarting.current = true;
    try {
      const started = await act(() => api.runCalendarItem(itemId));
      if (started) router.push(withFrom(`/inbox?item=${started.run_id}`, from));
    } finally {
      isRunStarting.current = false;
    }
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
        <BackButton label="Volver al calendario" onClick={onClose} />
      </div>
    );
  }
  if (item === null) {
    return (
      <div aria-hidden className="flex flex-col gap-8">
        <span className="flex flex-col gap-3">
          <span className="h-8 w-28 rounded-full bg-cloud" />
          <span className="h-8 w-2/3 rounded-lg bg-cloud" />
        </span>
        <span className="h-[84px] rounded-2xl bg-cloud" />
        <div className="grid gap-3 md:grid-cols-2">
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
  return (
    <article className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <BackButton label="Volver al calendario" onClick={onClose} />
        <div className="flex flex-wrap items-center justify-between gap-3">
          <span className="flex items-center gap-2.5">
            <TypeIcon type={itemEntryType(item.kind, item.status)} />
            <span className="eyebrow">{KIND_LABELS[item.kind]}</span>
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
          </div>
        </div>
        <h2 className={`${PAGE_HEADING_CLASS} max-w-[28ch] text-balance`}>
          {item.title}
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          {NEEDS_YOU_STATUSES.has(item.status) && (
            <span className="sr-only">Te necesita:</span>
          )}
          <StatusPill status={item.status} kind={item.kind} />
          {subline && (
            <span className="inline-block text-[13px] text-slate first-letter:uppercase">
              {subline}
            </span>
          )}
        </div>
      </header>
      {tileRows.length > 0 && (
        <dl className="grid grid-cols-[repeat(auto-fit,minmax(200px,1fr))] gap-x-6 gap-y-5 rounded-2xl bg-cloud px-6 py-5">
          {tileRows.map(([label, value]) => (
            <div key={label} className="flex flex-col gap-1.5">
              <dt className="text-[13px] text-slate">{label}</dt>
              <dd className="font-display font-semibold text-inkstone text-lg tabular-nums">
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
      {item.kind === "offer" && (
        <section className="flex flex-col gap-3">
          <h3 className={SECTION_HEADING_CLASS}>Lo que encontró el agente</h3>
          <FindingsList offers={[item.details as unknown as Offer]} />
        </section>
      )}
      <div className="flex flex-col gap-4">
        <section className={`${CARD_CLASS} flex flex-col gap-4`}>
          <h3 className={SECTION_HEADING_CLASS}>Detalle</h3>
          <dl className="grid grid-cols-[112px_minmax(0,1fr)] items-center gap-x-4 md:grid-cols-[140px_minmax(0,1fr)] md:gap-x-6 gap-y-3 text-sm">
            <dt className="text-slate">Tipo</dt>
            <dd className="text-inkstone">{KIND_LABELS[item.kind]}</dd>
            {item.payee && (
              <>
                <dt className="text-slate">Destinatario</dt>
                <dd className="text-inkstone">{item.payee}</dd>
              </>
            )}
            {isResearch ? (
              <>
                <dt className="self-center text-slate">Frecuencia</dt>
                <dd>
                  <FrequencySelect item={item} onChange={change} busy={busy} />
                </dd>
              </>
            ) : (
              item.frequency_days && (
                <>
                  <dt className="text-slate">Frecuencia</dt>
                  <dd className="text-inkstone">
                    Cada {item.frequency_days} días
                  </dd>
                </>
              )
            )}
            {item.last_run_at && (
              <>
                <dt className="text-slate">Última ejecución</dt>
                <dd className="text-inkstone">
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
          <section className={`${CARD_CLASS} flex flex-col gap-4`}>
            <h3 className={SECTION_HEADING_CLASS}>Orden en Belo</h3>
            <p className="text-slate text-sm">
              El agente prepara una orden en Belo el día de pago planificado.
            </p>
            <button
              type="button"
              onClick={markPaid}
              disabled={busy}
              className={`${GHOST_BUTTON_CLASS} self-start`}
            >
              Marcar como pagada
            </button>
          </section>
        )}
      </div>
      {item.kind !== "subscription" && item.kind !== "offer" && (
        <section className="flex flex-col gap-2">
          <h3 className={SECTION_HEADING_CLASS}>Ejecuciones</h3>
          <RunHistory runs={runs} />
        </section>
      )}
    </article>
  );
}
