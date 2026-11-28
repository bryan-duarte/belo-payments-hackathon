"use client";

import { useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { OperationCard } from "@/components/runs/OperationCard";
import { ApiError, api } from "@/lib/api";
import type { OperationRecord } from "@/lib/types";

const MAX_NOTE_LENGTH = 500;

type Decision = "approve" | "reject";

function decisionErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return "Could not save your decision. Try again.";
}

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

  return (
    <OperationCard operation={operation}>
      <div className="flex flex-col gap-3 border-line border-t pt-4">
        <label htmlFor={noteFieldId} className="text-sm">
          Note (optional)
        </label>
        <input
          id={noteFieldId}
          maxLength={MAX_NOTE_LENGTH}
          value={note}
          disabled={isBusy}
          onChange={(event) => setNote(event.target.value)}
          className={INPUT_CLASS}
        />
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
            className={PRIMARY_BUTTON_CLASS}
          >
            {pendingDecision === "approve" ? "Approving..." : "Approve"}
          </button>
          <button
            type="button"
            disabled={isBusy}
            onClick={() => decide("reject")}
            className={GHOST_BUTTON_CLASS}
          >
            {pendingDecision === "reject" ? "Rejecting..." : "Reject"}
          </button>
        </div>
      </div>
    </OperationCard>
  );
}
