"use client";

import Image from "next/image";
import qrcode from "qrcode-generator";
import {
  type ReactNode,
  type SubmitEvent,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import { ApiError, api } from "@/lib/api";
import { useIsDemo } from "@/lib/demo";
import type { WhatsAppState } from "@/lib/types";

const HTTP_CONFLICT = 409;
const HTTP_UNPROCESSABLE = 422;
const PHONE_MAX_LENGTH = 20;
const POLL_INTERVAL_MS = 4000;
const SECOND_MS = 1000;
const QR_CELL_SIZE = 4;
const QR_MARGIN_CELLS = 2;
export const WHATSAPP_RETURN_KEY = "kalendium_whatsapp_return";
const LABEL_CLASS = "text-[13px] font-medium text-graphite";
const STEP_NUMBER_CLASS =
  "flex size-6 shrink-0 items-center justify-center rounded-full bg-inkstone text-xs font-medium text-white tabular-nums";

type Benefit = { icon: GlyphName; title: string; text: string };

export const WHATSAPP_BENEFITS: Benefit[] = [
  {
    icon: "bill",
    title: "Reenvía tus boletas",
    text: "Luz, agua, internet o gastos comunes en PDF. Quedan en tu calendario con su monto y vencimiento.",
  },
  {
    icon: "statement",
    title: "Y tus estados de cuenta",
    text: "Los leo como si los subieras aquí, aprendo de tus gastos y actualizo tu plan.",
  },
  {
    icon: "shield",
    title: "Revisado antes de leerlo",
    text: "Cada archivo pasa controles de seguridad. Si mandas una foto o un texto, te pido el PDF.",
  },
];

const GLYPHS = {
  bill: (
    <>
      <path d="M7 3.5h10a.5.5 0 0 1 .5.5v16.5l-2.5-1.5-2.5 1.5-2.5-1.5-2.5 1.5V4a.5.5 0 0 1 .5-.5Z" />
      <path d="M9.5 8h5M9.5 11.5h5M9.5 15h3" />
    </>
  ),
  statement: (
    <>
      <path d="M7 3.5h7l4 4V20a.5.5 0 0 1-.5.5h-11A.5.5 0 0 1 6 20V4a.5.5 0 0 1 .5-.5Z" />
      <path d="M14 3.5V8h4M9 12h6M9 15.5h6" />
    </>
  ),
  shield: (
    <>
      <path d="M12 3.5 5 6v5.5c0 4.2 3 7.6 7 9 4-1.4 7-4.8 7-9V6l-7-2.5Z" />
      <path d="m9 12 2 2 4-4" />
    </>
  ),
  chat: (
    <path d="M12 20.5a8.5 8.5 0 1 0-7.4-4.3L3.5 20.5l4.4-1.1a8.5 8.5 0 0 0 4.1 1.1Z" />
  ),
  check: <path d="m5 12.5 4.5 4.5L19 7" />,
} as const;

type GlyphName = keyof typeof GLYPHS;

export function Glyph({
  name,
  className = "size-[18px]",
}: {
  name: GlyphName;
  className?: string;
}) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      {GLYPHS[name]}
    </svg>
  );
}

/** "Powered by Kapso": the WhatsApp engine behind Kalendium. */
export function PoweredByKapso({ className = "" }: { className?: string }) {
  return (
    <a
      href="https://kapso.ai"
      target="_blank"
      rel="noopener noreferrer"
      className={`inline-flex w-fit items-center gap-2 rounded-full bg-cloud py-1 pr-3 pl-1 text-xs text-slate transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet ${className}`}
    >
      <Image
        src="/brand/partners/kapso-mark.png"
        alt=""
        width={20}
        height={20}
        className="size-5 rounded-full"
      />
      <span>
        Powered by <span className="font-medium text-inkstone">Kapso</span>
      </span>
    </a>
  );
}

export function BenefitList({ compact = false }: { compact?: boolean }) {
  return (
    <ul
      className={`grid gap-4 ${compact ? "sm:grid-cols-3" : "md:grid-cols-3 md:gap-6"}`}
    >
      {WHATSAPP_BENEFITS.map((benefit) => (
        <li key={benefit.title} className="flex gap-3 sm:flex-col sm:gap-2.5">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-[10px] bg-cloud text-inkstone">
            <Glyph name={benefit.icon} />
          </span>
          <div className="flex flex-col gap-0.5 text-[13px] leading-[1.5]">
            <span className="font-medium text-inkstone">{benefit.title}</span>
            <span className="text-slate">{benefit.text}</span>
          </div>
        </li>
      ))}
    </ul>
  );
}

function maskPhone(phone: string): string {
  const visibleDigits = 4;
  const prefix = phone.startsWith("+56") ? "+56 " : `${phone.slice(0, 3)} `;
  return `${prefix}••• ${phone.slice(-visibleDigits)}`;
}

function errorText(error: unknown): string {
  if (error instanceof ApiError && error.status === HTTP_UNPROCESSABLE) {
    return "Revisa el número: usa el formato +56912345678, con el código de país.";
  }
  if (error instanceof ApiError && error.status === HTTP_CONFLICT) {
    return "Ese número ya está conectado a otra cuenta de Kalendium.";
  }
  return "No pude hablar con WhatsApp. Intenta otra vez en un momento.";
}

function secondsLeft(expiresAt: string | null, now: number): number | null {
  if (!expiresAt || now === 0) return null;
  return Math.max(0, Math.round((Date.parse(expiresAt) - now) / SECOND_MS));
}

function clock(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  return `${minutes}:${seconds.toString().padStart(2, "0")}`;
}

function QrCode({ value }: { value: string }) {
  const svg = useMemo(() => {
    const code = qrcode(0, "M");
    code.addData(value);
    code.make();
    return code.createSvgTag({
      cellSize: QR_CELL_SIZE,
      margin: QR_MARGIN_CELLS,
      scalable: true,
    });
  }, [value]);
  return (
    <div
      role="img"
      aria-label="Código QR para abrir el chat en tu teléfono"
      className="size-[132px] shrink-0 rounded-[10px] bg-porcelain p-1.5 [&_svg]:size-full"
      // The SVG is generated locally from our own link, not from user HTML.
      // biome-ignore lint/security/noDangerouslySetInnerHtml: trusted, generated QR markup
      dangerouslySetInnerHTML={{ __html: svg }}
    />
  );
}

type Props = {
  /** Called once when the phone is linked (active). */
  onConnected?: (state: WhatsAppState) => void;
  /** Extra actions next to the main button, such as "Ahora no". */
  secondaryAction?: ReactNode;
  /** Show the three benefits above the phone field. */
  showBenefits?: boolean;
  /** Initial state when the parent already loaded it. */
  initialState?: WhatsAppState | null;
  onStateChange?: (state: WhatsAppState) => void;
  /** Offer "Cambiar número" and "Desconectar" once a phone is saved (console). */
  manage?: boolean;
};

/**
 * The WhatsApp connection workflow shared by onboarding and the console:
 * number, then a Kapso activation code sent from the user's WhatsApp, then connected.
 */
export function WhatsAppConnect({
  onConnected,
  secondaryAction,
  showBenefits = false,
  initialState = null,
  onStateChange,
  manage = false,
}: Props) {
  const [state, setState] = useState<WhatsAppState | null>(initialState);
  const [phone, setPhone] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [now, setNow] = useState(0);
  const hasAnnounced = useRef(false);
  const isDemo = useIsDemo() === true;

  const apply = useCallback(
    (next: WhatsAppState) => {
      setState(next);
      onStateChange?.(next);
      if (next.status === "active" && !hasAnnounced.current) {
        hasAnnounced.current = true;
        onConnected?.(next);
      }
    },
    [onConnected, onStateChange],
  );

  useEffect(() => {
    if (initialState) return;
    api
      .whatsapp()
      .then(apply)
      .catch(() => setError("No pude cargar tu WhatsApp."));
  }, [apply, initialState]);

  const isPending = state?.status === "pending" && !isEditing;

  useEffect(() => {
    if (!isPending) return;
    setNow(Date.now());
    const poll = window.setInterval(() => {
      api
        .whatsapp()
        .then(apply)
        .catch(() => undefined);
    }, POLL_INTERVAL_MS);
    const tick = window.setInterval(() => setNow(Date.now()), SECOND_MS);
    return () => {
      window.clearInterval(poll);
      window.clearInterval(tick);
    };
  }, [isPending, apply]);

  async function run(action: () => Promise<WhatsAppState>) {
    setIsBusy(true);
    setError(null);
    try {
      apply(await action());
      setIsEditing(false);
      setNow(Date.now());
    } catch (actionError) {
      setError(errorText(actionError));
    } finally {
      setIsBusy(false);
    }
  }

  async function startOwnNumber() {
    setIsBusy(true);
    setError(null);
    try {
      const { redirect_url } = await api.startWhatsAppOwnNumber();
      try {
        sessionStorage.setItem(WHATSAPP_RETURN_KEY, window.location.pathname);
      } catch {
        // Without storage the callback returns to the console page.
      }
      window.location.assign(redirect_url);
    } catch {
      setError("No pude abrir la conexión con Meta. Intenta otra vez.");
      setIsBusy(false);
    }
  }

  function changeNumber() {
    setPhone(state?.phone ?? "");
    setIsEditing(true);
  }

  const manageActions = manage && (
    <button
      type="button"
      disabled={isBusy}
      onClick={() => {
        hasAnnounced.current = false;
        void run(() => api.disconnectWhatsApp());
      }}
      className={GHOST_BUTTON_CLASS}
    >
      Desconectar
    </button>
  );

  function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const typed = phone.trim();
    if (typed) void run(() => api.connectWhatsApp(typed));
  }

  if (state === null) {
    return error ? (
      <p role="alert" className={ERROR_CLASS}>
        {error}
      </p>
    ) : (
      <div className="h-24 animate-pulse rounded-2xl bg-cloud" />
    );
  }

  const errorLine = error && (
    <p role="alert" className={ERROR_CLASS}>
      {error}
    </p>
  );

  if (state.status === "active" && !isEditing) {
    return (
      <div className="flex flex-col gap-4">
        <ConnectedPanel state={state} isDemo={isDemo} />
        {errorLine}
        <div className="flex flex-wrap items-center gap-2">
          {state.chat_link && state.mode === "sandbox" && !isDemo && (
            <a
              href={state.chat_link}
              target="_blank"
              rel="noopener noreferrer"
              className={PRIMARY_BUTTON_CLASS}
            >
              Abrir el chat
            </a>
          )}
          {manage && (
            <button
              type="button"
              disabled={isBusy}
              onClick={changeNumber}
              className={GHOST_BUTTON_CLASS}
            >
              Cambiar número
            </button>
          )}
          {manageActions}
          {secondaryAction}
        </div>
      </div>
    );
  }

  if (isPending && state.phone) {
    const remaining = secondsLeft(state.activation?.expires_at ?? null, now);
    const isExpired = remaining === 0;
    return (
      <div className="flex flex-col gap-4">
        {state.activation && !isExpired ? (
          <ActivationPanel
            code={state.activation.code}
            link={state.activation.link ?? state.chat_link}
            number={state.sandbox_display_number}
            phone={state.phone}
            remaining={remaining}
          />
        ) : (
          <FallbackPanel state={state} isExpired={isExpired} />
        )}
        {!isExpired && (
          <p
            aria-live="polite"
            className="flex items-center gap-2 text-[13px] text-slate"
          >
            <span
              aria-hidden
              className="size-3.5 animate-spin rounded-full border-2 border-mist border-t-violet"
            />
            Esperando tu mensaje. Esta pantalla se actualiza sola.
          </p>
        )}
        {errorLine}
        <div className="flex flex-wrap items-center gap-2">
          {(isExpired || !state.activation) && (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => void run(() => api.newWhatsAppCode())}
              className={PRIMARY_BUTTON_CLASS}
            >
              {isBusy ? "Pidiendo código..." : "Pedir un código nuevo"}
            </button>
          )}
          <button
            type="button"
            disabled={isBusy}
            onClick={changeNumber}
            className={GHOST_BUTTON_CLASS}
          >
            Cambiar número
          </button>
          {manageActions}
          {secondaryAction}
        </div>
      </div>
    );
  }

  if (isDemo && !isEditing) {
    return (
      <div className="flex flex-col gap-5">
        {showBenefits && <BenefitList compact />}
        <div className="flex flex-col gap-1 rounded-2xl bg-cloud p-4 text-[13px] leading-[1.5]">
          <span className="flex items-center gap-2 font-medium text-inkstone">
            WhatsApp de demostración
            <SimulatedBadge />
          </span>
          <span className="text-slate">
            Conecto un número ficticio, sin pedirte el tuyo ni enviar códigos.
            Después, desde el panel Modo demo de la consola, puedes simular que
            mandas una boleta por WhatsApp.
          </span>
        </div>
        {errorLine}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isBusy}
            onClick={() => void run(() => api.demoConnectWhatsApp())}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isBusy ? "Conectando..." : "Conectar WhatsApp simulado"}
          </button>
          {secondaryAction}
        </div>
      </div>
    );
  }

  const fieldId = "whatsapp-phone";
  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-5">
      {showBenefits && <BenefitList compact />}
      <div className="flex flex-col gap-1.5">
        <label htmlFor={fieldId} className={LABEL_CLASS}>
          Tu número de WhatsApp
        </label>
        <input
          id={fieldId}
          type="tel"
          autoComplete="tel"
          inputMode="tel"
          placeholder="+56912345678"
          maxLength={PHONE_MAX_LENGTH}
          disabled={isBusy}
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
          className={`${INPUT_CLASS} max-w-[320px]`}
        />
        <p className="text-[13px] text-slate leading-[1.5]">
          Te daremos un código para enviar desde ese WhatsApp. Así sabemos que
          el número es tuyo.
        </p>
      </div>
      {errorLine}
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="submit"
          disabled={isBusy || !phone.trim()}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isBusy ? "Preparando..." : "Recibir mi código"}
        </button>
        {isEditing && (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => setIsEditing(false)}
            className={GHOST_BUTTON_CLASS}
          >
            Cancelar
          </button>
        )}
        {secondaryAction}
      </div>
      {state.own_number_available && (
        <div className="flex flex-col gap-3 rounded-2xl bg-cloud p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
          <div className="flex flex-col gap-0.5 text-[13px] leading-[1.5]">
            <span className="font-medium text-inkstone">
              ¿Tienes WhatsApp Business?
            </span>
            <span className="text-slate">
              Conecta tu propio número con Meta y leo los PDF que te llegan ahí,
              como las boletas que te manda tu compañía de luz.
            </span>
          </div>
          <button
            type="button"
            disabled={isBusy}
            onClick={() => void startOwnNumber()}
            className={`${GHOST_BUTTON_CLASS} shrink-0 bg-porcelain hover:bg-mist`}
          >
            Conectar mi número
          </button>
        </div>
      )}
    </form>
  );
}

function ActivationPanel({
  code,
  link,
  number,
  phone,
  remaining,
}: {
  code: string;
  link: string | null;
  number: string;
  phone: string;
  remaining: number | null;
}) {
  return (
    <div className="flex flex-col gap-5 rounded-2xl bg-cloud p-5 sm:flex-row sm:items-center sm:justify-between">
      <ol className="flex flex-col gap-4 text-sm leading-[1.5]">
        <li className="flex gap-3">
          <span className={STEP_NUMBER_CLASS}>1</span>
          <div className="flex flex-col gap-2">
            <span className="text-inkstone">
              Desde el WhatsApp de{" "}
              <span className="font-medium tabular-nums">
                {maskPhone(phone)}
              </span>
              , abre el chat con Kalendium
              {number ? (
                <>
                  {" "}
                  (<span className="tabular-nums">{number}</span>)
                </>
              ) : null}
              .
            </span>
            {link && (
              <a
                href={link}
                target="_blank"
                rel="noopener noreferrer"
                className={`${PRIMARY_BUTTON_CLASS} w-fit`}
              >
                <Glyph name="chat" className="size-4" />
                Abrir WhatsApp
              </a>
            )}
          </div>
        </li>
        <li className="flex gap-3">
          <span className={STEP_NUMBER_CLASS}>2</span>
          <div className="flex flex-col gap-1.5">
            <span className="text-inkstone">Envía este código tal cual:</span>
            <span className="w-fit rounded-[10px] bg-porcelain px-3 py-1.5 font-display text-2xl font-semibold tracking-[0.2em] text-inkstone tabular-nums">
              {code}
            </span>
            {remaining !== null && (
              <span className="text-[13px] text-slate tabular-nums">
                Vence en {clock(remaining)}
              </span>
            )}
          </div>
        </li>
      </ol>
      {link && (
        <div className="hidden flex-col items-center gap-2 sm:flex">
          <QrCode value={link} />
          <span className="max-w-[140px] text-center text-xs text-slate leading-[1.4]">
            ¿Estás en el computador? Escanéalo con tu teléfono.
          </span>
        </div>
      )}
    </div>
  );
}

function FallbackPanel({
  state,
  isExpired,
}: {
  state: WhatsAppState;
  isExpired: boolean;
}) {
  if (isExpired) {
    return (
      <div className="flex flex-col gap-1 rounded-2xl bg-cloud p-5 text-sm leading-[1.5]">
        <span className="font-medium text-inkstone">El código venció</span>
        <span className="text-slate">
          Los códigos duran 15 minutos. Pide uno nuevo y envíalo desde tu
          WhatsApp.
        </span>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-3 rounded-2xl bg-cloud p-5 text-sm leading-[1.5]">
      <span className="text-inkstone">
        Escribe <span className="font-medium">Hola</span> a Kalendium
        {state.sandbox_display_number ? (
          <>
            {" "}
            al{" "}
            <span className="font-medium tabular-nums">
              {state.sandbox_display_number}
            </span>
          </>
        ) : null}{" "}
        desde {state.phone ? maskPhone(state.phone) : "tu WhatsApp"}. Con tu
        primer mensaje queda conectado.
      </span>
      {state.chat_link && (
        <a
          href={`${state.chat_link}?text=Hola`}
          target="_blank"
          rel="noopener noreferrer"
          className={`${GHOST_BUTTON_CLASS} w-fit bg-porcelain`}
        >
          <Glyph name="chat" className="size-4" />
          Abrir WhatsApp
        </a>
      )}
    </div>
  );
}

function ConnectedPanel({
  state,
  isDemo,
}: {
  state: WhatsAppState;
  isDemo: boolean;
}) {
  return (
    <div className="flex flex-col gap-4 rounded-2xl bg-cloud p-5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-inkstone text-white">
          <Glyph name="check" className="size-4" />
        </span>
        <div className="flex flex-col gap-0.5 text-sm leading-[1.5]">
          <span className="font-medium text-inkstone">
            WhatsApp conectado
            {state.phone ? (
              <span className="tabular-nums"> · {maskPhone(state.phone)}</span>
            ) : null}
            {isDemo && <SimulatedBadge className="ml-2 align-middle" />}
          </span>
          {isDemo ? (
            <span className="text-slate">
              Número ficticio. Simula el envío de una boleta desde el panel Modo
              demo.
            </span>
          ) : state.mode === "own_number" ? (
            <span className="text-slate">
              Tu número de WhatsApp Business. Leo los PDF que te llegan a ese
              número.
            </span>
          ) : (
            <span className="text-slate">
              Manda tus PDF al{" "}
              <span className="font-medium text-inkstone tabular-nums">
                {state.sandbox_display_number || "número de Kalendium"}
              </span>{" "}
              y los leo por ti.
            </span>
          )}
        </div>
      </div>
    </div>
  );
}
