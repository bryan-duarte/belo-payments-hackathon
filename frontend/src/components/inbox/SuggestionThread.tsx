"use client";

import { useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import type { InboxItem, Suggestion, SuggestionSeverity } from "@/lib/types";

const SEVERITY_LABELS: Record<SuggestionSeverity, string> = {
  high: "Act soon",
  warning: "Worth a look",
  info: "For you",
};

const ACCEPTED_NOTES: Record<Suggestion["action"]["kind"], string> = {
  freeze_card: "Done. The card is frozen. You can unfreeze it from Cards.",
  agent_run:
    "The agent started a run for this. It follows your rules, so it may still ask for your approval.",
  acknowledge: "Marked as done.",
};

function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "That did not work. Try again.";
}

export function SuggestionThread({
  item,
  onChanged,
  onOpenRun,
}: {
  item: InboxItem;
  onChanged: () => void;
  onOpenRun: (runId: string) => void;
}) {
  const [suggestion, setSuggestion] = useState<Suggestion | null>(null);
  const [busy, setBusy] = useState<"accept" | "dismiss" | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .suggestion(item.id)
      .then(setSuggestion)
      .catch(() => setSuggestion(null));
  }, [item.id]);

  async function decide(choice: "accept" | "dismiss") {
    setBusy(choice);
    setError(null);
    try {
      const updated =
        choice === "accept"
          ? await api.acceptSuggestion(item.id)
          : await api.dismissSuggestion(item.id);
      setSuggestion(updated);
      onChanged();
    } catch (decideError) {
      setError(errorMessage(decideError));
    } finally {
      setBusy(null);
    }
  }

  const severity = suggestion?.severity;
  const isOpen = suggestion?.status === "open";

  return (
    <article className="flex flex-col gap-4">
      <span className="flex items-center gap-2 font-medium text-muted text-xs uppercase tracking-wide">
        Suggestion
        {severity && (
          <span
            className={`rounded-full px-2 py-0.5 normal-case tracking-normal ${severity === "high" ? "bg-belo text-white" : "bg-sunken text-ink"}`}
          >
            {SEVERITY_LABELS[severity]}
          </span>
        )}
      </span>
      <h2 className="font-serif text-[28px] leading-tight">{item.title}</h2>
      <p className="text-sm leading-relaxed">
        {suggestion?.insight ?? item.subtitle}
      </p>
      {suggestion && (
        <p className="text-muted text-xs">
          Found {formatRelative(suggestion.created_at)} by the{" "}
          {suggestion.trigger === "manual"
            ? "scan you asked for"
            : "daily scan"}{" "}
          · based on {suggestion.evidence.length}{" "}
          {suggestion.evidence.length === 1 ? "transaction" : "transactions"}
        </p>
      )}
      {suggestion && isOpen && (
        <div className="flex flex-wrap gap-2 pt-2">
          <button
            type="button"
            disabled={busy !== null}
            onClick={() => decide("accept")}
            className={PRIMARY_BUTTON_CLASS}
          >
            {busy === "accept" ? "Working..." : suggestion.action.label}
          </button>
          <button
            type="button"
            disabled={busy !== null}
            onClick={() => decide("dismiss")}
            className={GHOST_BUTTON_CLASS}
          >
            {busy === "dismiss" ? "Dismissing..." : "Dismiss"}
          </button>
        </div>
      )}
      {suggestion && isOpen && (
        <p className="text-muted text-xs">
          Nothing happens until you choose. The agent only suggests.
        </p>
      )}
      {suggestion?.status === "accepted" && (
        <div className="flex flex-col gap-2 rounded-lg bg-sunken px-4 py-3 text-sm">
          <p>{ACCEPTED_NOTES[suggestion.action.kind]}</p>
          {suggestion.run_id && (
            <button
              type="button"
              onClick={() => onOpenRun(suggestion.run_id as string)}
              className="self-start font-medium underline underline-offset-4"
            >
              Open the run
            </button>
          )}
        </div>
      )}
      {suggestion?.status === "dismissed" && (
        <p className="rounded-lg bg-sunken px-4 py-3 text-sm">
          Dismissed. The advisor will not raise this again.
        </p>
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </article>
  );
}
