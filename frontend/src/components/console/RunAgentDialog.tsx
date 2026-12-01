"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useId, useRef, useState } from "react";
import { NavIcon, type NavIconName } from "@/components/console/NavIcon";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api, GuardrailBlockedError } from "@/lib/api";

const MIN_INSTRUCTION_LENGTH = 3;
const MAX_INSTRUCTION_LENGTH = 2000;

type Capability = {
  key: string;
  icon: NavIconName;
  name: string;
  detail: string;
  connectHref: string;
  isReady: boolean | null;
};

const CAPABILITIES: Omit<Capability, "isReady">[] = [
  {
    key: "gmail",
    icon: "inbox",
    name: "Gmail",
    detail: "Lee tus boletas y extractos",
    connectHref: "/onboarding",
  },
  {
    key: "belo",
    icon: "belo",
    name: "Belo",
    detail: "Paga por transferencia según tus reglas",
    connectHref: "/belo",
  },
  {
    key: "whatsapp",
    icon: "whatsapp",
    name: "WhatsApp",
    detail: "Recibe boletas y te avisa",
    connectHref: "/whatsapp",
  },
  {
    key: "history",
    icon: "transactions",
    name: "Historial financiero",
    detail: "Tus movimientos y memoria",
    connectHref: "/statements",
  },
];

type Readiness = Record<string, boolean | null>;

const UNKNOWN: Readiness = {
  gmail: null,
  belo: null,
  whatsapp: null,
  history: null,
};

async function loadReadiness(): Promise<Readiness> {
  const [gmail, belo, whatsapp, statements] = await Promise.all([
    api.gmailStatus().catch(() => null),
    api.beloConnection().catch(() => null),
    api.whatsapp().catch(() => null),
    api.statements().catch(() => null),
  ]);
  return {
    gmail: gmail?.status === "active",
    belo: belo?.status === "connected",
    whatsapp: whatsapp?.status === "active",
    history: (statements?.length ?? 0) > 0,
  };
}

function startErrorMessage(error: unknown): string {
  if (error instanceof GuardrailBlockedError) {
    const reason = error.violations[0]?.message;
    return reason ? `${error.message} ${reason}` : error.message;
  }
  if (error instanceof ApiError) return error.message;
  return "No pudimos iniciar la ejecución. Inténtalo de nuevo.";
}

function CapabilityRow({
  capability,
  onNavigate,
}: {
  capability: Capability;
  onNavigate: () => void;
}) {
  return (
    <li className="flex min-h-12 items-center gap-3 py-2">
      <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-cloud text-graphite">
        <NavIcon name={capability.icon} />
      </span>
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="font-medium text-inkstone text-sm">
          {capability.name}
        </span>
        <span className="truncate text-[12px] text-slate">
          {capability.detail}
        </span>
      </span>
      {capability.isReady === null ? (
        <span
          aria-hidden
          className="h-5 w-20 animate-pulse rounded-full bg-cloud"
        />
      ) : capability.isReady ? (
        <span className="inline-flex h-6 shrink-0 items-center gap-1.5 rounded-full bg-pay-soft px-2.5 font-medium text-pay text-xs">
          <span aria-hidden className="size-1.5 rounded-full bg-pay" />
          Conectado
        </span>
      ) : (
        <Link
          href={capability.connectHref}
          onClick={onNavigate}
          className="inline-flex h-8 shrink-0 items-center rounded-full bg-cloud px-3 font-medium text-inkstone text-xs transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-violet"
        >
          Conectar
        </Link>
      )}
    </li>
  );
}

/**
 * "Ejecutar agente": the first action of the sidebar. A dialog with the instruction and,
 * below it, what the agent can use. A started run opens in the Bandeja.
 */
export function RunAgentDialog() {
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const inputId = useId();
  const [instruction, setInstruction] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [readiness, setReadiness] = useState<Readiness>(UNKNOWN);
  const [isOpen, setIsOpen] = useState(false);
  const trimmed = instruction.trim();

  useEffect(() => {
    if (!isOpen) return;
    let isCancelled = false;
    loadReadiness().then((loaded) => !isCancelled && setReadiness(loaded));
    return () => {
      isCancelled = true;
    };
  }, [isOpen]);

  function open() {
    setError(null);
    setReadiness(UNKNOWN);
    setIsOpen(true);
    dialogRef.current?.showModal();
  }

  function close() {
    dialogRef.current?.close();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSending(true);
    setError(null);
    try {
      const run = await api.startRun(trimmed);
      setInstruction("");
      close();
      router.push(`/inbox?item=${run.id}`);
    } catch (startError) {
      setError(startErrorMessage(startError));
    } finally {
      setIsSending(false);
    }
  }

  const capabilities = CAPABILITIES.map((capability) => ({
    ...capability,
    isReady: readiness[capability.key],
  }));

  return (
    <>
      <button
        type="button"
        onClick={open}
        className={`${PRIMARY_BUTTON_CLASS} w-full shrink-0 md:w-auto`}
      >
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          strokeLinecap="round"
          className="size-4"
        >
          <path d="M12 5v14M5 12h14" />
        </svg>
        Ejecutar agente
      </button>
      {/* biome-ignore lint/a11y/useKeyWithClickEvents: a click on the backdrop closes it; Escape already closes a modal dialog */}
      <dialog
        ref={dialogRef}
        aria-labelledby={titleId}
        onClose={() => setIsOpen(false)}
        onClick={(event) => {
          if (event.target === dialogRef.current) close();
        }}
        className="m-auto w-[min(560px,calc(100vw-2rem))] rounded-3xl bg-porcelain p-0 text-inkstone shadow-float backdrop:bg-inkstone/40"
      >
        <form onSubmit={submit} className="flex flex-col gap-5 p-6">
          <header className="flex items-start justify-between gap-4">
            <div className="flex flex-col gap-1">
              <h2
                id={titleId}
                className="font-display font-semibold text-xl tracking-[-0.01em]"
              >
                Ejecutar agente
              </h2>
              <p className="text-slate text-sm">
                Dile qué hacer. Si mueve dinero, tus reglas deciden.
              </p>
            </div>
            <button
              type="button"
              onClick={close}
              aria-label="Cerrar"
              className="-mt-1 -mr-2 inline-flex size-10 shrink-0 items-center justify-center rounded-full text-slate transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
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

          <div className="flex flex-col gap-2">
            <label htmlFor={inputId} className="font-medium text-sm">
              Instrucción
            </label>
            <textarea
              id={inputId}
              rows={3}
              value={instruction}
              maxLength={MAX_INSTRUCTION_LENGTH}
              disabled={isSending}
              onChange={(event) => setInstruction(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              placeholder="Por ejemplo: Paga la boleta de Herrera Contadores de 120.000 CLP"
              className={`${INPUT_CLASS} resize-none leading-relaxed`}
            />
          </div>

          <section
            aria-label="Capacidades conectadas"
            className="flex flex-col"
          >
            <p className="eyebrow pb-1 text-smoke">
              Lo que el agente puede usar
            </p>
            <ul className="flex flex-col divide-y divide-mist">
              {capabilities.map((capability) => (
                <CapabilityRow
                  key={capability.key}
                  capability={capability}
                  onNavigate={close}
                />
              ))}
            </ul>
          </section>

          {error && (
            <p role="alert" className={ERROR_CLASS}>
              {error}
            </p>
          )}

          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button
              type="button"
              onClick={close}
              className={GHOST_BUTTON_CLASS}
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isSending || trimmed.length < MIN_INSTRUCTION_LENGTH}
              className={PRIMARY_BUTTON_CLASS}
            >
              {isSending ? "Iniciando..." : "Ejecutar"}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
