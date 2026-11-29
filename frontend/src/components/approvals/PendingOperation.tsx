"use client";

import { useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { RuleResults } from "@/components/runs/RuleResults";
import { ApiError, api } from "@/lib/api";
import { formatAmount, formatMoney, formatTimestamp } from "@/lib/format";
import type { OperationRecord } from "@/lib/types";

const MAX_NOTE_LENGTH = 500;

type Decision = "approve" | "reject";

function decisionErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "No pudimos guardar tu decisión. Inténtalo de nuevo.";
}

/** One payment waiting for the user: what, how much, which rule held it, and the decision. */
export function PendingOperation({
  operation,
  onDecided,
  onFailed,
}: {
  operation: OperationRecord;
  onDecided: (outcome: OperationRecord) => void;
  onFailed: () => void;
}) {
  const [note, setNote] = useState("");
  const [pendingDecision, setPendingDecision] = useState<Decision | null>(null);
  const [error, setError] = useState<string | null>(null);
  const noteFieldId = `note-${operation.id}`;

  async function decide(decision: Decision) {
    setPendingDecision(decision);
    setError(null);
    const trimmedNote = note.trim() || null;
    try {
      const outcome =
        decision === "approve"
          ? await api.approve(operation.id, trimmedNote)
          : await api.reject(operation.id, trimmedNote);
      onDecided(outcome);
    } catch (decisionError) {
      setError(decisionErrorMessage(decisionError));
      setPendingDecision(null);
      onFailed();
    }
  }

  const isBusy = pendingDecision !== null;
  const { request } = operation;
  const latestDecision = operation.decisions.at(-1);
  const ruleResults =
    operation.decisions.findLast((decision) => decision.rule_results.length > 0)
      ?.rule_results ?? [];
  const heldBy = ruleResults.find((result) => result.effect === "review");

  return (
    <article className={`${CARD_CLASS} flex flex-col gap-6`}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <span className="inline-flex h-6 items-center rounded-full bg-porcelain px-2.5 text-slate text-xs">
          {request.run_id ? "Ejecución del agente" : "Pago"}
        </span>
        <span className="text-smoke text-xs">
          Recibido {formatTimestamp(operation.created_at)}
        </span>
        <span className="ml-auto inline-flex h-6 items-center rounded-full border border-graphite px-2.5 font-medium text-graphite text-xs">
          Esperándote
        </span>
      </div>
      <div className="flex flex-col gap-2">
        <p className="text-slate text-sm">
          Pagar a {request.counterparty}
          {request.reason ? ` · ${request.reason}` : ""}
        </p>
        <p className="font-display font-semibold text-[36px] text-inkstone tabular-nums leading-none tracking-[-0.02em] sm:text-[44px]">
          {formatAmount(request.amount.amount, request.amount.currency)}{" "}
          {request.amount.currency}
        </p>
      </div>
      {heldBy && (
        <p className="rounded-xl bg-porcelain px-4 py-3 text-inkstone text-sm">
          <span className="font-medium">Tu regla lo retuvo:</span>{" "}
          {heldBy.reason}
        </p>
      )}
      {latestDecision && (
        <p className="max-w-[65ch] text-inkstone text-sm leading-relaxed">
          {latestDecision.explanation}
        </p>
      )}
      <RuleResults results={ruleResults} />
      <div className="flex flex-col gap-2">
        <label htmlFor={noteFieldId} className="text-inkstone text-sm">
          Nota para el agente (opcional)
        </label>
        <input
          id={noteFieldId}
          maxLength={MAX_NOTE_LENGTH}
          value={note}
          disabled={isBusy}
          onChange={(event) => setNote(event.target.value)}
          placeholder="Por ejemplo: mejor paga el mínimo"
          className={INPUT_CLASS}
        />
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={isBusy}
          onClick={() => decide("approve")}
          className={`${PRIMARY_BUTTON_CLASS} sm:px-7`}
        >
          {pendingDecision === "approve"
            ? "Aprobando..."
            : `Aprobar ${formatMoney(request.amount)}`}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => decide("reject")}
          className={GHOST_BUTTON_CLASS}
        >
          {pendingDecision === "reject" ? "Rechazando..." : "Rechazar"}
        </button>
      </div>
    </article>
  );
}
