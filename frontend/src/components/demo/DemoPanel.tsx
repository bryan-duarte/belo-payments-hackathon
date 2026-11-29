"use client";

import Link from "next/link";
import { useEffect, useId, useState } from "react";
import {
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import { ApiError, api } from "@/lib/api";
import { formatAmount } from "@/lib/format";
import type {
  DemoInfo,
  DemoScenarioKind,
  DemoScenarioResult,
} from "@/lib/types";

const SECTION_LABEL_CLASS =
  "font-medium text-[12px] text-smoke uppercase tracking-[0.08em]";

function scenarioError(error: unknown): string {
  if (error instanceof ApiError && error.message) {
    const detail = error.message.replace(/\.$/, "");
    return `${detail.charAt(0).toUpperCase()}${detail.slice(1)}.`;
  }
  return "La simulación no respondió. Intenta otra vez.";
}

function SparkGlyph() {
  return (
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
      <path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6" />
    </svg>
  );
}

/**
 * The judges' remote control: each button feeds the real pipeline with a simulated event,
 * a bill by Gmail or WhatsApp, or a scan of the account history.
 */
export function DemoPanel() {
  const panelId = useId();
  const [isOpen, setIsOpen] = useState(false);
  const [info, setInfo] = useState<DemoInfo | null>(null);
  const [billKey, setBillKey] = useState<string | null>(null);
  const [running, setRunning] = useState<DemoScenarioKind | null>(null);
  const [result, setResult] = useState<DemoScenarioResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen || info) return;
    api
      .demoInfo()
      .then((loaded) => {
        setInfo(loaded);
        setBillKey((current) => current ?? loaded.bills[0]?.key ?? null);
      })
      .catch(() => setError("No pude cargar el modo demo."));
  }, [isOpen, info]);

  useEffect(() => {
    if (!isOpen) return;
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") setIsOpen(false);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [isOpen]);

  async function run(kind: DemoScenarioKind) {
    setRunning(kind);
    setError(null);
    setResult(null);
    try {
      setResult(await api.demoScenario(kind, billKey ?? undefined));
    } catch (runError) {
      setError(scenarioError(runError));
    } finally {
      setRunning(null);
    }
  }

  const isBusy = running !== null;

  return (
    <div className="fixed right-4 bottom-4 z-40 flex flex-col items-end gap-3 md:right-6 md:bottom-6">
      {isOpen && (
        <section
          id={panelId}
          aria-label="Modo demo"
          className="flex max-h-[calc(100vh-6rem)] w-[min(380px,calc(100vw-2rem))] flex-col gap-5 overflow-y-auto rounded-3xl bg-porcelain p-5 shadow-[0_24px_60px_-20px_rgba(31,31,31,0.35)] ring-1 ring-mist"
        >
          <header className="flex items-start justify-between gap-3">
            <div className="flex flex-col gap-1">
              <h2 className="flex items-center gap-2 font-display font-semibold text-base text-inkstone">
                Modo demo
                <SimulatedBadge />
              </h2>
              <p className="text-pretty text-[13px] text-slate leading-[1.5]">
                Cuenta ficticia de {info?.holder_name ?? "Camila Rojas"}. Cada
                acción pasa por el mismo flujo real de Kalendium.
              </p>
            </div>
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              aria-label="Cerrar el modo demo"
              className="-mt-1 -mr-1 inline-flex size-9 shrink-0 items-center justify-center rounded-full text-slate transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
            >
              <svg
                aria-hidden="true"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth={1.75}
                strokeLinecap="round"
                className="size-4"
              >
                <path d="M6 6l12 12M18 6 6 18" />
              </svg>
            </button>
          </header>

          <div className="flex flex-col gap-3">
            <p className={SECTION_LABEL_CLASS}>Llega una boleta</p>
            {info ? (
              <fieldset className="grid grid-cols-2 gap-2">
                <legend className="sr-only">Boleta a simular</legend>
                {info.bills.map((bill) => {
                  const isChosen = bill.key === billKey;
                  return (
                    <button
                      key={bill.key}
                      type="button"
                      aria-pressed={isChosen}
                      onClick={() => setBillKey(bill.key)}
                      className={`flex min-h-16 flex-col items-start justify-center gap-0.5 rounded-2xl px-3 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-violet ${
                        isChosen
                          ? "bg-inkstone text-white"
                          : "bg-cloud text-inkstone hover:bg-mist"
                      }`}
                    >
                      <span className="font-medium text-[13px] leading-5">
                        {bill.company}
                      </span>
                      <span
                        className={`text-[12px] tabular-nums ${isChosen ? "text-white/75" : "text-slate"}`}
                      >
                        ${formatAmount(bill.amount, "CLP")}
                      </span>
                    </button>
                  );
                })}
              </fieldset>
            ) : (
              <div className="h-[136px] animate-pulse rounded-2xl bg-cloud" />
            )}
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={isBusy || !billKey}
                onClick={() => void run("bill_gmail")}
                className={PRIMARY_BUTTON_CLASS}
              >
                {running === "bill_gmail" ? "Enviando..." : "Por Gmail"}
              </button>
              <button
                type="button"
                disabled={isBusy || !billKey}
                onClick={() => void run("bill_whatsapp")}
                className={PRIMARY_BUTTON_CLASS}
              >
                {running === "bill_whatsapp" ? "Enviando..." : "Por WhatsApp"}
              </button>
            </div>
            <p className="text-pretty text-[12px] text-smoke leading-[1.5]">
              El agente lee el PDF, lo agenda en tu calendario y propone el pago
              según tus reglas.
            </p>
          </div>

          <div className="flex flex-col gap-3">
            <p className={SECTION_LABEL_CLASS}>Revisa tus movimientos</p>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => void run("advisor_scan")}
              className={`${GHOST_BUTTON_CLASS} justify-start`}
            >
              <SparkGlyph />
              {running === "advisor_scan"
                ? "Revisando..."
                : "Buscar cobros dobles y sospechosos"}
            </button>
          </div>

          {(result || error) && (
            <output className="flex flex-col gap-2 rounded-2xl bg-violet-soft px-4 py-3 text-[13px] text-inkstone leading-[1.5]">
              <span>{error ?? result?.message}</span>
              {result?.link && (
                <Link
                  href={result.link}
                  onClick={() => setIsOpen(false)}
                  className="w-fit font-medium text-violet underline-offset-2 hover:underline"
                >
                  Ver el resultado
                </Link>
              )}
            </output>
          )}

          {info && (
            <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 border-mist border-t pt-4 text-[13px]">
              <dt className="text-slate">Clave PDF de BCI</dt>
              <dd className="font-medium text-inkstone tabular-nums">
                {info.pdf_password}
              </dd>
              <dt className="text-slate">Correo simulado</dt>
              <dd className="truncate text-inkstone">{info.email}</dd>
            </dl>
          )}
        </section>
      )}
      <button
        type="button"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={() => setIsOpen((open) => !open)}
        className="inline-flex min-h-12 items-center gap-2 rounded-full bg-inkstone pr-5 pl-4 font-medium text-sm text-white shadow-[0_12px_30px_-12px_rgba(31,31,31,0.6)] transition-colors hover:bg-graphite focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
      >
        <span aria-hidden className="size-2 rounded-full bg-violet-on-dark" />
        Modo demo
      </button>
    </div>
  );
}
