"use client";

import { useEffect, useState } from "react";
import { AgentWorking } from "@/components/brand/AgentWorking";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import type { InboxItem, Suggestion } from "@/lib/types";

const ACCEPTED_NOTES: Record<Suggestion["action"]["kind"], string> = {
  freeze_card: "Done. The card is frozen. You can unfreeze it from Cards.",
  agent_run:
    "The agent started a run for this. It follows your rules, so it may still ask for your approval.",
  acknowledge: "Marked as done.",
};

const IF_ACCEPTED: Record<Suggestion["action"]["kind"], string[]> = {
  freeze_card: [
    "The card is frozen right away",
    "You can unfreeze it from Cards",
  ],
  agent_run: [
    "The agent starts a run to do it",
    "Your rules still apply. It may ask for your approval",
  ],
  acknowledge: ["The suggestion is marked as done"],
};

const LIST_ROW_CLASS =
  "border-mist border-b py-2 text-inkstone text-sm leading-relaxed";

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
  const [loadFailed, setLoadFailed] = useState(false);

  useEffect(() => {
    api
      .suggestion(item.id)
      .then(setSuggestion)
      .catch(() => {
        setSuggestion(null);
        setLoadFailed(true);
      });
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

  const isOpen = suggestion?.status === "open";

  return (
    <article className="flex flex-1 flex-col gap-6">
      <h2 className="font-semibold text-inkstone text-xl leading-snug">
        {item.title}
      </h2>
      <p className="text-[15px] text-slate leading-relaxed">
        {suggestion?.insight ?? item.subtitle}
      </p>
      {loadFailed && (
        <p role="alert" className={ERROR_CLASS}>
          Could not load the details of this suggestion.
        </p>
      )}
      {suggestion === null && !loadFailed && (
        <div aria-hidden className="flex flex-col gap-2">
          <div className="h-3 w-1/3 animate-pulse rounded bg-cloud" />
          <div className="h-9 animate-pulse rounded bg-cloud" />
          <div className="h-9 animate-pulse rounded bg-cloud" />
        </div>
      )}
      {suggestion && suggestion.evidence.length > 0 && (
        <section className="flex flex-col gap-1">
          <h3 className="eyebrow text-smoke">How the agent found it</h3>
          <ul>
            {suggestion.evidence.map((line) => (
              <li key={line} className={LIST_ROW_CLASS}>
                {line}
              </li>
            ))}
          </ul>
          <p className="pt-1 text-smoke text-xs">
            Found {formatRelative(suggestion.created_at)} by the{" "}
            {suggestion.trigger === "manual"
              ? "scan you asked for"
              : "daily scan"}
          </p>
        </section>
      )}
      {suggestion && isOpen && (
        <section className="flex flex-col gap-1">
          <h3 className="eyebrow text-smoke">If you accept</h3>
          <ul>
            {IF_ACCEPTED[suggestion.action.kind].map((line) => (
              <li key={line} className={LIST_ROW_CLASS}>
                {line}
              </li>
            ))}
          </ul>
        </section>
      )}
      {suggestion?.status === "accepted" && (
        <div className="flex flex-col gap-2 rounded-xl bg-cloud px-4 py-3 text-inkstone text-sm">
          <p>{ACCEPTED_NOTES[suggestion.action.kind]}</p>
          {suggestion.run_id && (
            <button
              type="button"
              onClick={() => onOpenRun(suggestion.run_id as string)}
              className="self-start rounded-sm font-medium underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
            >
              Open the run
            </button>
          )}
        </div>
      )}
      {suggestion?.status === "dismissed" && (
        <p className="rounded-xl bg-cloud px-4 py-3 text-inkstone text-sm">
          Dismissed. The advisor will not raise this again.
        </p>
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      {suggestion && isOpen && (
        <footer className="mt-auto flex flex-col gap-3 pt-2">
          <p className="text-slate text-xs">
            Nothing happens until you choose. The agent only suggests.
          </p>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => decide("accept")}
              className={PRIMARY_BUTTON_CLASS}
            >
              {busy === "accept" ? (
                <>
                  <AgentWorking
                    className="size-4"
                    litColor="currentColor"
                    trackOpacity={0.35}
                  />
                  Working...
                </>
              ) : (
                suggestion.action.label
              )}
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
        </footer>
      )}
    </article>
  );
}
