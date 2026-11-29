"use client";

import { type FormEvent, useEffect, useRef, useState } from "react";
import { PendingOperation } from "@/components/approvals/PendingOperation";
import { AgentWorking } from "@/components/brand/AgentWorking";
import { AgentText } from "@/components/console/AgentText";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { OffersBadge, shortTitle } from "@/components/inbox/InboxList";
import { ThreadEntry, threadEntries } from "@/components/inbox/ThreadEntries";
import { OperationCard } from "@/components/runs/OperationCard";
import { StatusTag } from "@/components/runs/StatusTag";
import { ApiError, api, GuardrailBlockedError } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import {
  LIVE_RUN_STATUSES,
  type OperationRecord,
  type RunDetail,
  type RunEvent,
} from "@/lib/types";
import { useRunStream } from "@/lib/useRunStream";

const MAX_STEER_LENGTH = 1000;

function controlErrorMessage(error: unknown): string {
  if (error instanceof GuardrailBlockedError) {
    return error.violations[0]?.message ?? error.message;
  }
  if (error instanceof ApiError && error.status === 409) {
    return "La ejecución ya terminó.";
  }
  return "No pudimos comunicarnos con el agente. Inténtalo de nuevo.";
}

function operationFromEvents(events: RunEvent[]): OperationRecord | null {
  const operationEvent = events.findLast((event) => event.type === "operation");
  const operation = operationEvent?.payload.operation;
  return operation ? (operation as OperationRecord) : null;
}

function auditStats(events: RunEvent[]) {
  let modelCalls = 0;
  let inputTokens = 0;
  let outputTokens = 0;
  let toolCalls = 0;
  for (const event of events) {
    if (event.type === "llm_call") {
      modelCalls += 1;
      inputTokens += Number(event.payload.input_tokens ?? 0);
      outputTokens += Number(event.payload.output_tokens ?? 0);
    }
    if (event.type === "tool_started") toolCalls += 1;
  }
  const first = events.at(0);
  const last = events.at(-1);
  const seconds =
    first && last
      ? (new Date(last.at).getTime() - new Date(first.at).getTime()) / 1000
      : 0;
  return { modelCalls, inputTokens, outputTokens, toolCalls, seconds };
}

function AuditPanel({ events }: { events: RunEvent[] }) {
  const stats = auditStats(events);
  const cells = [
    ["Duración", `${stats.seconds.toFixed(1).replace(".", ",")} s`],
    ["Llamadas a herramientas", String(stats.toolCalls)],
    ["Llamadas al modelo", String(stats.modelCalls)],
    [
      "Tokens de entrada / salida",
      `${stats.inputTokens} / ${stats.outputTokens}`,
    ],
  ];
  return (
    <section className="flex flex-col gap-3 border-mist border-t pt-6">
      <h3 className="eyebrow text-smoke">Auditoría</h3>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {cells.map(([label, value]) => (
          <div key={label} className="flex flex-col">
            <dt className="text-slate text-xs">{label}</dt>
            <dd className="font-medium text-inkstone text-sm tabular-nums">
              {value}
            </dd>
          </div>
        ))}
      </dl>
      <details className="text-xs">
        <summary className="cursor-pointer select-none rounded-sm text-slate hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet">
          Todos los eventos ({events.length})
        </summary>
        <ol className="mt-2 flex max-h-72 flex-col gap-1 overflow-auto rounded-xl bg-cloud p-3 font-mono text-graphite">
          {events.map((event) => (
            <li key={event.seq} className="break-all">
              <span className="text-smoke">
                #{event.seq} {formatTimestamp(event.at)}
              </span>{" "}
              {event.type} {JSON.stringify(event.payload).slice(0, 300)}
            </li>
          ))}
        </ol>
      </details>
    </section>
  );
}

function RunControls({
  runId,
  onChanged,
}: {
  runId: string;
  onChanged: () => void;
}) {
  const [steer, setSteer] = useState("");
  const [busy, setBusy] = useState<"steer" | "stop" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function sendSteer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = steer.trim();
    if (!message) return;
    setBusy("steer");
    setError(null);
    try {
      await api.steerRun(runId, message);
      setSteer("");
      setNotice("Enviado. El agente lo leerá antes de su próximo paso.");
      onChanged();
    } catch (steerError) {
      setError(controlErrorMessage(steerError));
    } finally {
      setBusy(null);
    }
  }

  async function stop() {
    setBusy("stop");
    setError(null);
    try {
      await api.stopRun(runId, steer.trim() || null);
      setNotice("Deteniendo. Si hay un pago en curso, primero termina.");
      onChanged();
    } catch (stopError) {
      setError(controlErrorMessage(stopError));
      setBusy(null);
    }
  }

  return (
    <form
      onSubmit={sendSteer}
      className="sticky bottom-0 -mx-5 -mb-8 flex flex-col gap-2 border-mist border-t bg-porcelain px-5 py-4 md:-mx-8 md:px-8"
    >
      <label htmlFor={`steer-${runId}`} className="sr-only">
        Guía al agente
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          id={`steer-${runId}`}
          value={steer}
          maxLength={MAX_STEER_LENGTH}
          disabled={busy !== null}
          onChange={(event) => setSteer(event.target.value)}
          placeholder="Guía al agente, por ejemplo: Usa mejor la cuenta en CLP"
          className={INPUT_CLASS}
        />
        <div className="flex shrink-0 gap-2">
          <button
            type="submit"
            disabled={busy !== null || steer.trim().length < 2}
            className={PRIMARY_BUTTON_CLASS}
          >
            {busy === "steer" ? "Enviando..." : "Guiar"}
          </button>
          <button
            type="button"
            onClick={stop}
            disabled={busy !== null}
            className={GHOST_BUTTON_CLASS}
          >
            <span aria-hidden className="size-2.5 rounded-[2px] bg-current" />
            {busy === "stop" ? "Deteniendo..." : "Detener"}
          </button>
        </div>
      </div>
      {notice && !error && (
        <output className="text-slate text-xs">{notice}</output>
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </form>
  );
}

export function RunThread({
  runId,
  owner,
  refreshKey,
  onChanged,
}: {
  runId: string;
  owner: string;
  refreshKey: number;
  onChanged: () => void;
}) {
  const { events, isDone, error: streamError } = useRunStream(runId);
  const [run, setRun] = useState<RunDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [decidedOperation, setDecidedOperation] =
    useState<OperationRecord | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  // biome-ignore lint/correctness/useExhaustiveDependencies: isDone and refreshKey re-fetch the run when it ends or the inbox changes
  useEffect(() => {
    api
      .run(runId)
      .then((detail) => {
        setRun(detail);
        setLoadError(null);
      })
      .catch(() => setLoadError("No pudimos cargar esta ejecución."));
  }, [runId, isDone, refreshKey]);

  const isLive = run !== null && LIVE_RUN_STATUSES.has(run.status) && !isDone;
  const entries = threadEntries(events, owner);

  // biome-ignore lint/correctness/useExhaustiveDependencies: scroll on every new event while the run is live
  useEffect(() => {
    if (isLive) bottomRef.current?.scrollIntoView({ block: "end" });
  }, [events.length, isLive]);

  if (loadError) {
    return (
      <p role="alert" className={ERROR_CLASS}>
        {loadError}
      </p>
    );
  }

  const operation =
    decidedOperation ?? run?.operation ?? operationFromEvents(events);

  function handleDecided(outcome: OperationRecord) {
    setDecidedOperation(outcome);
    onChanged();
  }
  const title = run ? shortTitle(run.title ?? run.instruction) : "";
  const hasFullText = run !== null && title !== run.instruction.trim();

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <div className="flex items-start justify-between gap-4">
          {run ? (
            <h2
              title={run.instruction}
              className="line-clamp-2 min-w-0 flex-1 break-words font-semibold text-inkstone text-xl leading-snug"
            >
              {title}
            </h2>
          ) : (
            <span
              aria-hidden
              className="h-6 w-2/3 animate-pulse rounded bg-cloud"
            />
          )}
          {run && (
            <span className="flex shrink-0 items-center gap-2 pt-0.5">
              {run.purpose === "research" && run.status === "completed" && (
                <OffersBadge count={run.offers_found ?? 0} size="md" />
              )}
              <StatusTag status={run.status} />
            </span>
          )}
        </div>
        {hasFullText && (
          <p className="max-h-32 overflow-y-auto rounded-xl [overflow-wrap:anywhere] bg-cloud px-4 py-3 font-mono text-slate text-xs leading-relaxed">
            {run.instruction}
          </p>
        )}
        {run?.summary && !isLive && (
          <AgentText
            text={run.summary}
            className="text-slate text-sm leading-relaxed"
          />
        )}
      </header>
      <div aria-live="polite" className="flex flex-col gap-4">
        {entries.length === 0 && !streamError && (
          <p className="flex items-center gap-2.5 text-slate text-sm">
            <AgentWorking className="size-4 text-inkstone" />
            Esperando al agente...
          </p>
        )}
        {entries.map((entry) => (
          <ThreadEntry key={entry.key} entry={entry} isLive={isLive} />
        ))}
        {streamError && (
          <p role="alert" className={ERROR_CLASS}>
            {streamError}
          </p>
        )}
      </div>
      {operation &&
        (operation.status === "pending_approval" ? (
          <PendingOperation
            operation={operation}
            onDecided={handleDecided}
            onFailed={onChanged}
          />
        ) : (
          <OperationCard operation={operation} />
        ))}
      {events.length > 0 && <AuditPanel events={events} />}
      {isLive && <RunControls runId={runId} onChanged={onChanged} />}
      <div ref={bottomRef} />
    </div>
  );
}
