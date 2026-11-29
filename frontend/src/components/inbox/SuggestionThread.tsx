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
  freeze_card:
    "Listo. La tarjeta está congelada. Puedes descongelarla desde Tarjetas.",
  agent_run:
    "El agente inició una ejecución para esto. Sigue tus reglas, así que igual podría pedirte aprobación.",
  acknowledge: "Marcada como hecha.",
};

const IF_ACCEPTED: Record<Suggestion["action"]["kind"], string[]> = {
  freeze_card: [
    "La tarjeta se congela de inmediato",
    "Puedes descongelarla desde Tarjetas",
  ],
  agent_run: [
    "El agente inicia una ejecución para hacerlo",
    "Tus reglas siguen aplicando. Podría pedirte aprobación",
  ],
  acknowledge: ["La sugerencia se marca como hecha"],
};

const LIST_ROW_CLASS =
  "border-mist border-b py-2 text-inkstone text-sm leading-relaxed";

function errorMessage(error: unknown): string {
  return error instanceof ApiError
    ? error.message
    : "No funcionó. Inténtalo de nuevo.";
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
          No pudimos cargar el detalle de esta sugerencia.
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
          <h3 className="eyebrow text-smoke">Cómo lo encontró el agente</h3>
          <ul>
            {suggestion.evidence.map((line) => (
              <li key={line} className={LIST_ROW_CLASS}>
                {line}
              </li>
            ))}
          </ul>
          <p className="pt-1 text-smoke text-xs">
            Encontrada {formatRelative(suggestion.created_at)} por el{" "}
            {suggestion.trigger === "manual"
              ? "análisis que pediste"
              : "análisis diario"}
          </p>
        </section>
      )}
      {suggestion && isOpen && (
        <section className="flex flex-col gap-1">
          <h3 className="eyebrow text-smoke">Si aceptas</h3>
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
              Abrir la ejecución
            </button>
          )}
        </div>
      )}
      {suggestion?.status === "dismissed" && (
        <p className="rounded-xl bg-cloud px-4 py-3 text-inkstone text-sm">
          Descartada. El asesor no volverá a mencionarla.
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
            No pasa nada hasta que elijas. El agente solo sugiere.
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
                  Trabajando...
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
              {busy === "dismiss" ? "Descartando..." : "Descartar"}
            </button>
          </div>
        </footer>
      )}
    </article>
  );
}
