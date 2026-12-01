"use client";

import { useEffect, useId, useRef, useState } from "react";
import { GHOST_BUTTON_CLASS } from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import { ApiError, api } from "@/lib/api";
import { formatAmount } from "@/lib/format";
import type {
  DemoBillResult,
  DemoInfo,
  DemoScenarioKind,
  DemoScenarioResult,
} from "@/lib/types";

const MENU_WIDTH_PX = 400;
const EDGE_GAP_PX = 16;

type BillSource = Extract<DemoScenarioKind, "bill_gmail" | "bill_whatsapp">;

const SOURCE_LABELS: Record<BillSource, string> = {
  bill_gmail: "por correo",
  bill_whatsapp: "por WhatsApp",
};

const RESULT_LABELS: Record<DemoBillResult, string> = {
  within_rules: "Genera solicitud en Belo",
  over_limit: "Supera tu límite",
  blocked: "Se bloquea",
};

const RESULT_TONES: Record<DemoBillResult, string> = {
  within_rules: "bg-pay-soft text-pay",
  over_limit: "bg-violet-soft text-violet",
  blocked: "bg-review-soft text-review",
};

const ROW_CLASS =
  "flex min-h-12 w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-sm text-inkstone transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

const ICON_PATHS = {
  mail: "M4 6h16a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1Zm0 1 8 6 8-6",
  whatsapp:
    "M4 20l1.3-3.9A8 8 0 1 1 8 18.8L4 20Zm5-11c0 3.3 2.7 6 6 6l1.2-1.4-2-1-.9.8a4 4 0 0 1-2.7-2.7l.8-.9-1-2L9 9Z",
  scan: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm9 2-4-4",
  back: "M15 6l-6 6 6 6",
};

function RowIcon({ name }: { name: keyof typeof ICON_PATHS }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-4 shrink-0 text-graphite"
    >
      <path d={ICON_PATHS[name]} />
    </svg>
  );
}

function scenarioError(error: unknown): string {
  if (error instanceof ApiError && error.message) {
    const detail = error.message.replace(/\.$/, "");
    return `${detail.charAt(0).toUpperCase()}${detail.slice(1)}.`;
  }
  return "La simulación no respondió. Intenta otra vez.";
}

/**
 * The judges' control in the Bandeja header: each action feeds the real pipeline with a
 * simulated event, a bill by Gmail or WhatsApp, or a scan of the account history.
 */
export function SimulateAction({
  onDone,
}: {
  onDone: (result: DemoScenarioResult) => void;
}) {
  const menuId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const [isOpen, setIsOpen] = useState(false);
  const [opensLeft, setOpensLeft] = useState(false);
  const [source, setSource] = useState<BillSource | null>(null);
  const [info, setInfo] = useState<DemoInfo | null>(null);
  const [running, setRunning] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || info) return;
    api
      .demoInfo()
      .then(setInfo)
      .catch(() => setError("No pude cargar las acciones de la demo."));
  }, [isOpen, info]);

  useEffect(() => {
    if (!isOpen) return;
    function dismiss() {
      setIsOpen(false);
      setSource(null);
      setError(null);
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") dismiss();
    }
    function onPointer(event: PointerEvent) {
      if (!rootRef.current?.contains(event.target as Node)) dismiss();
    }
    window.addEventListener("keydown", onKey);
    window.addEventListener("pointerdown", onPointer);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("pointerdown", onPointer);
    };
  }, [isOpen]);

  function close() {
    setIsOpen(false);
    setSource(null);
    setError(null);
  }

  async function run(kind: DemoScenarioKind, billKey?: string) {
    setRunning(billKey ?? kind);
    setError(null);
    try {
      const result = await api.demoScenario(kind, billKey);
      close();
      onDone(result);
    } catch (runError) {
      setError(scenarioError(runError));
    } finally {
      setRunning(null);
    }
  }

  const isBusy = running !== null;

  return (
    <div ref={rootRef} className="relative w-full sm:w-auto">
      <button
        type="button"
        aria-expanded={isOpen}
        aria-controls={menuId}
        aria-haspopup="true"
        onClick={() => {
          if (isOpen) {
            close();
            return;
          }
          // Open toward the side with room, so the menu is never cut at the window edge.
          const left = rootRef.current?.getBoundingClientRect().left ?? 0;
          setOpensLeft(left + MENU_WIDTH_PX > window.innerWidth - EDGE_GAP_PX);
          setIsOpen(true);
        }}
        className={`${GHOST_BUTTON_CLASS} w-full sm:w-auto`}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.75}
          strokeLinecap="round"
          strokeLinejoin="round"
          className="size-4 shrink-0"
        >
          <path d="M9.5 3.5 11 8l4.5 1.5L11 11l-1.5 4.5L8 11 3.5 9.5 8 8l1.5-4.5ZM17 14l.8 2.2L20 17l-2.2.8L17 20l-.8-2.2L14 17l2.2-.8L17 14Z" />
        </svg>
        Simular acción
      </button>
      {isOpen && (
        <section
          id={menuId}
          aria-label="Simular acción"
          className={`absolute ${opensLeft ? "right-0" : "left-0"} z-50 mt-2 flex max-h-[calc(100vh-8rem)] w-[min(400px,calc(100vw-2rem))] flex-col gap-3 overflow-y-auto rounded-2xl bg-porcelain p-3 shadow-float ring-1 ring-mist`}
        >
          <header className="flex items-center justify-between gap-3 px-3 pt-1">
            {source ? (
              <button
                type="button"
                onClick={() => setSource(null)}
                className="-ml-1 inline-flex min-h-9 items-center gap-1.5 rounded-full pr-2 text-slate text-sm transition-colors hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
              >
                <RowIcon name="back" />
                Recibir boleta {SOURCE_LABELS[source]}
              </button>
            ) : (
              <span className="font-display font-semibold text-inkstone text-sm">
                Simular una acción
              </span>
            )}
            <SimulatedBadge />
          </header>

          {source === null ? (
            <div className="flex flex-col">
              <button
                type="button"
                onClick={() => setSource("bill_gmail")}
                className={ROW_CLASS}
              >
                <RowIcon name="mail" />
                Recibir boleta por correo
              </button>
              <button
                type="button"
                onClick={() => setSource("bill_whatsapp")}
                className={ROW_CLASS}
              >
                <RowIcon name="whatsapp" />
                Recibir boleta por WhatsApp
              </button>
              <button
                type="button"
                disabled={isBusy}
                onClick={() => void run("advisor_scan")}
                className={ROW_CLASS}
              >
                <RowIcon name="scan" />
                {running === "advisor_scan"
                  ? "Revisando tus movimientos..."
                  : "Buscar cobros dobles y sospechosos"}
              </button>
            </div>
          ) : (
            <div className="flex flex-col gap-2">
              <p className="px-3 text-[13px] text-slate leading-[1.5]">
                Elige quién te cobra. El agente lee la boleta y crea la
                solicitud de transferencia en Belo. Nada se transfiere hasta que
                la apruebes.
              </p>
              {info ? (
                <ul className="flex flex-col">
                  {info.bills.map((bill) => (
                    <li key={bill.key}>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => void run(source, bill.key)}
                        className={ROW_CLASS}
                      >
                        <span className="flex min-w-0 flex-1 flex-col">
                          <span className="truncate font-medium">
                            {running === bill.key
                              ? "Enviando boleta..."
                              : bill.company}
                          </span>
                          <span className="truncate text-[12px] text-slate">
                            {bill.service}
                          </span>
                        </span>
                        <span className="flex shrink-0 flex-col items-end gap-1">
                          <span className="font-medium text-[13px] tabular-nums">
                            ${formatAmount(bill.amount, "CLP")}
                          </span>
                          <span
                            className={`inline-flex h-5 items-center whitespace-nowrap rounded-full px-2 text-[11px] ${RESULT_TONES[bill.expected]}`}
                          >
                            {RESULT_LABELS[bill.expected]}
                          </span>
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              ) : (
                <div
                  aria-hidden
                  className="mx-3 h-60 animate-pulse rounded-xl bg-cloud"
                />
              )}
              <p className="px-3 text-[12px] text-smoke leading-[1.5]">
                Cada etiqueta muestra qué pasa con las reglas por defecto.
              </p>
            </div>
          )}

          {error && (
            <p
              role="alert"
              className="mx-3 rounded-[10px] bg-cloud px-3 py-2 text-inkstone text-sm"
            >
              {error}
            </p>
          )}
        </section>
      )}
    </div>
  );
}
