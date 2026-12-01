"use client";

import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import { BELO_RETURN_KEY } from "@/components/onboarding/forms/BeloMcpConnect";
import { ApiError, api } from "@/lib/api";
import { useIsDemo } from "@/lib/demo";
import type { BeloConnection } from "@/lib/types";

const BELO_PAGE_PATH = "/belo";
const CONNECTED_OUTCOME = "connected";
const ERROR_OUTCOME = "error";
const HERO_TITLE_CLASS =
  "max-w-[520px] font-display text-[22px] font-semibold leading-[1.3] tracking-[-0.02em] text-inkstone";
const HERO_TEXT_CLASS = "max-w-[480px] text-[15px] leading-[1.6] text-slate";
const NOTICE_CLASS = "rounded-[10px] bg-cloud px-4 py-3 text-sm text-inkstone";
const PILL_CLASS =
  "inline-flex items-center whitespace-nowrap rounded-full px-3 py-1 text-xs font-medium";

const CONNECT_FAILURES: Record<string, string> = {
  access_denied: "Cancelaste la conexión en Belo. No se compartió nada.",
  expired_state:
    "Ese intento de conexión expiró o ya se usó. Empieza de nuevo.",
  issuer_mismatch:
    "La respuesta no vino de Belo, así que se ignoró. Empieza de nuevo.",
  exchange_failed:
    "Belo no terminó la conexión. Inténtalo de nuevo en un minuto.",
  oauth_error:
    "Belo no pudo completar el inicio de sesión. Inténtalo de nuevo.",
};
const UNKNOWN_FAILURE = "La conexión no terminó. Inténtalo de nuevo.";

const TROUBLESHOOTING = [
  {
    seen: "No pudimos encontrar tu cuenta Belo",
    fix: "Iniciaste sesión con una cuenta de Google cuyo correo no es el de tu cuenta Belo. Mejor inicia sesión con el código por correo.",
  },
  {
    seen: "No pudimos iniciar tu sesión con esa cuenta",
    fix: "Tu correo no está habilitado para la hackatón. Pregúntale al equipo de Belo.",
  },
  {
    seen: "No me llega el código por correo",
    fix: "Revisa la carpeta de spam y espera un minuto antes de pedir otro código.",
  },
  {
    seen: "Demasiados intentos (429)",
    fix: "Mucha gente comparte la misma red. Espera un minuto y vuelve a intentarlo.",
  },
  {
    seen: "Una herramienta dice que no tienes permiso",
    fix: "No marcaste ese permiso. Desconecta, vuelve a conectar y marca Operar.",
  },
];

const STATUS_LABELS: Record<BeloConnection["status"], string> = {
  connected: "Conectado",
  needs_reconnect: "Requiere reconexión",
  disconnected: "No conectado",
};

// Status tones follow the DESIGN.md console status table.
const STATUS_TAG_CLASS: Record<BeloConnection["status"], string> = {
  connected: "bg-inkstone text-white",
  needs_reconnect: "border border-violet text-violet",
  disconnected: "bg-cloud text-inkstone",
};

const STEP_ICON_PATHS = {
  person: (
    <>
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21a8 8 0 0 1 16 0" />
    </>
  ),
  check: <path d="M5 12.5l4.5 4.5L19 7" />,
  arrow: <path d="M5 12h14M13 6l6 6-6 6" />,
};

const STEPS: {
  icon: keyof typeof STEP_ICON_PATHS;
  title: string;
  text: string;
}[] = [
  {
    icon: "person",
    title: "Inicia sesión en Belo",
    text: "Con Google o con un código enviado al correo de tu cuenta Belo.",
  },
  {
    icon: "check",
    title: "Elige qué puede hacer el agente",
    text: "Lectura siempre está activa. Marca Operar antes de conectar para que el agente pueda preparar transferencias, conversiones y retiros pix.",
  },
  {
    icon: "arrow",
    title: "Autoriza y Belo te trae de vuelta",
    text: "Llegas a esta página, ya conectado.",
  },
];

// A demo account never signs in to Belo: the connection is a simulated permission screen.
const DEMO_STEPS: typeof STEPS = [
  {
    icon: "person",
    title: "Abre la pantalla de permisos",
    text: "Es una copia simulada de la de Belo. No inicias sesión ni entregas una cuenta real.",
  },
  STEPS[1],
  {
    icon: "arrow",
    title: "Autoriza y vuelves aquí",
    text: "Llegas a esta página con la cuenta Belo de demostración conectada.",
  },
];

const PERMISSION_CARDS = [
  {
    scope: "read" as const,
    title: "Con Lectura",
    items: ["Ver saldos en CLP, USD y USDT", "Ver tus movimientos"],
  },
  {
    scope: "operate" as const,
    title: "Con Operar",
    items: [
      "Preparar transferencias y conversiones",
      "Preparar retiros pix, que tú apruebas en Belo",
    ],
  },
];

// Onboarding sends people to Belo and wants them back where they were.
function takeReturnPath(): string | null {
  try {
    const stored = sessionStorage.getItem(BELO_RETURN_KEY);
    sessionStorage.removeItem(BELO_RETURN_KEY);
    return stored?.startsWith("/") ? stored : null;
  } catch {
    return null;
  }
}

function outcomeMessage(outcome: string | null, reason: string | null) {
  if (outcome === CONNECTED_OUTCOME) {
    return { text: "Tu cuenta Belo está conectada.", isError: false };
  }
  if (outcome === ERROR_OUTCOME) {
    const text = (reason && CONNECT_FAILURES[reason]) ?? UNKNOWN_FAILURE;
    return { text, isError: true };
  }
  return null;
}

function permissionsLabel(connection: BeloConnection): string {
  if (connection.can_operate === true) return "Lectura y operación";
  if (connection.can_operate === false) return "Solo lectura";
  return connection.scopes.length > 0
    ? connection.scopes.join(", ")
    : "Según lo autorizado en Belo";
}

function formatDate(isoDate: string): string {
  return new Date(isoDate).toLocaleString("es-CL");
}

const GRANTED = "Autorizado";

// Read comes with every connection; Operate is known only when Belo reports it.
function grantLabel(
  connection: BeloConnection,
  scope: "read" | "operate",
): string | null {
  if (connection.status === "disconnected") return null;
  if (scope === "read") return GRANTED;
  if (connection.can_operate === null) return null;
  return connection.can_operate ? GRANTED : "No autorizado";
}

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className="size-4 shrink-0 fill-none stroke-current stroke-[1.75]"
    >
      {children}
    </svg>
  );
}

function ConnectSteps({ isDemo }: { isDemo: boolean }) {
  const steps = isDemo ? DEMO_STEPS : STEPS;
  return (
    <section className="flex flex-col gap-5">
      <h2 className={SECTION_HEADING_CLASS}>Cómo funciona la conexión</h2>
      <ol className="grid gap-6 md:grid-cols-3">
        {steps.map((step, index) => (
          <li key={step.title} className="flex gap-3 md:flex-col">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-cloud text-inkstone">
              <Icon>{STEP_ICON_PATHS[step.icon]}</Icon>
            </span>
            <div className="flex flex-col gap-1 text-sm leading-[1.5]">
              <span className="font-medium text-inkstone">
                {index + 1}. {step.title}
              </span>
              <span className="text-slate">{step.text}</span>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}

function ConnectionDetails({ connection }: { connection: BeloConnection }) {
  return (
    <dl className="grid max-w-[480px] gap-4 text-sm sm:grid-cols-2">
      <div className="flex flex-col gap-0.5">
        <dt className="text-slate">Permisos</dt>
        <dd className="font-medium text-inkstone">
          {permissionsLabel(connection)}
        </dd>
      </div>
      {connection.connected_at && (
        <div className="flex flex-col gap-0.5">
          <dt className="text-slate">Conectado</dt>
          <dd className="font-medium text-inkstone tabular-nums">
            {formatDate(connection.connected_at)}
          </dd>
        </div>
      )}
    </dl>
  );
}

function HeroSkeleton() {
  return (
    <div className="flex flex-col gap-4" aria-busy="true">
      <div className="h-7 w-3/4 max-w-md animate-pulse rounded-lg bg-cloud" />
      <div className="h-4 w-2/3 max-w-sm animate-pulse rounded-lg bg-cloud" />
      <div className="h-10 w-36 animate-pulse rounded-full bg-cloud" />
    </div>
  );
}

export function BeloAccountView() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [connection, setConnection] = useState<BeloConnection | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [wantsOperate, setWantsOperate] = useState(false);
  const isDemo = useIsDemo() === true;
  const [outcome] = useState(() =>
    outcomeMessage(searchParams.get("status"), searchParams.get("reason")),
  );

  const load = useCallback(() => {
    api
      .beloConnection()
      .then(setConnection)
      .catch(() => setError("No pudimos cargar tu conexión con Belo."));
  }, []);

  useEffect(() => {
    load();
    if (searchParams.has("status")) {
      router.replace(takeReturnPath() ?? BELO_PAGE_PATH);
    }
  }, [load, router, searchParams]);

  async function connect() {
    setIsBusy(true);
    setError(null);
    try {
      const { authorize_url } = await api.startBeloConnect(wantsOperate);
      window.location.assign(authorize_url);
    } catch (connectError) {
      setError(
        connectError instanceof ApiError
          ? connectError.message
          : "No pudimos comunicarnos con Belo.",
      );
      setIsBusy(false);
    }
  }

  async function disconnect() {
    setIsBusy(true);
    setError(null);
    try {
      await api.disconnectBelo();
      load();
    } catch {
      setError("No pudimos desconectar. Inténtalo de nuevo.");
    } finally {
      setIsBusy(false);
    }
  }

  const status = connection?.status ?? null;
  const showsImage = status === "disconnected" || status === "needs_reconnect";

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className={PAGE_HEADING_CLASS}>Cuenta Belo</h1>
          {isDemo && <SimulatedBadge />}
        </div>
        {status && (
          <span className={`${PILL_CLASS} ${STATUS_TAG_CLASS[status]}`}>
            {STATUS_LABELS[status]}
          </span>
        )}
      </div>
      <div className="flex flex-col gap-10">
        {outcome && (
          <p
            role={outcome.isError ? "alert" : "status"}
            className={NOTICE_CLASS}
          >
            {outcome.text}
          </p>
        )}
        {connection === null ? (
          error ? (
            <p role="alert" className={ERROR_CLASS}>
              {error}
            </p>
          ) : (
            <HeroSkeleton />
          )
        ) : (
          <section
            className={`grid items-center gap-8 ${showsImage ? "md:grid-cols-[minmax(0,1fr)_minmax(0,480px)]" : ""}`}
          >
            <div className="flex flex-col gap-5">
              {connection.status === "disconnected" && (
                <>
                  <h2 className={HERO_TITLE_CLASS}>
                    Conecta Belo para que el agente vea tus saldos y prepare
                    pagos
                  </h2>
                  <p className={HERO_TEXT_CLASS}>
                    {isDemo
                      ? "En la demostración la conexión es simulada: ves los permisos que pediría Belo sin entregar una cuenta real."
                      : "Cada movimiento de dinero sigue necesitando tu aprobación en Belo, con un código enviado a tu correo."}
                  </p>
                </>
              )}
              {connection.status === "needs_reconnect" && (
                <>
                  <h2 className={HERO_TITLE_CLASS}>
                    Reconecta Belo para seguir usando tu cuenta
                  </h2>
                  <p className={HERO_TEXT_CLASS}>
                    Belo dejó de aceptar esta conexión. Vuelve a conectar para
                    seguir usando tu cuenta.
                  </p>
                </>
              )}
              {connection.status === "connected" && (
                <>
                  <h2 className={HERO_TITLE_CLASS}>
                    Tu cuenta Belo está conectada
                  </h2>
                  <p className={HERO_TEXT_CLASS}>
                    {isDemo
                      ? `El agente revisa los saldos y movimientos de una cuenta Belo de demostración${connection.can_operate ? " y prepara transferencias" : ""}. Ningún pago sale de una cuenta real.`
                      : `El agente puede revisar saldos y movimientos${connection.can_operate ? " y preparar transferencias" : ""}. Cada movimiento de dinero sigue necesitando tu aprobación en Belo.`}
                  </p>
                </>
              )}
              {connection.status !== "disconnected" && (
                <ConnectionDetails connection={connection} />
              )}
              {error && (
                <p role="alert" className={ERROR_CLASS}>
                  {error}
                </p>
              )}
              {connection.status !== "connected" && (
                <label className="flex min-h-10 w-fit cursor-pointer items-center gap-2.5 text-inkstone text-sm">
                  <input
                    type="checkbox"
                    checked={wantsOperate}
                    disabled={isBusy}
                    onChange={(event) => setWantsOperate(event.target.checked)}
                    className="size-4 shrink-0 cursor-pointer accent-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
                  />
                  Permitir también Operar (preparar transferencias y
                  conversiones)
                </label>
              )}
              <div className="flex flex-wrap items-center gap-2 pt-1">
                {connection.status !== "connected" && (
                  <button
                    type="button"
                    onClick={connect}
                    disabled={isBusy}
                    className={PRIMARY_BUTTON_CLASS}
                  >
                    {connection.status === "needs_reconnect"
                      ? "Reconectar Belo"
                      : "Conectar Belo"}
                  </button>
                )}
                {connection.status !== "disconnected" && (
                  <button
                    type="button"
                    onClick={disconnect}
                    disabled={isBusy}
                    className={GHOST_BUTTON_CLASS}
                  >
                    Desconectar
                  </button>
                )}
              </div>
              {connection.status === "connected" && (
                <p className="max-w-[480px] text-[13px] text-slate leading-[1.5]">
                  {isDemo
                    ? "Es una conexión simulada: al desconectar se borra al instante."
                    : "Después de desconectar, Belo mantiene el acceso que ya entregó por hasta 15 minutos. Pídele al equipo de Belo que lo corte de inmediato."}
                </p>
              )}
            </div>
            {showsImage && (
              <Image
                src="/images/wallet-bridge.webp"
                alt=""
                width={3312}
                height={2480}
                sizes="(min-width: 768px) 480px, 100vw"
                loading="eager"
                className="hidden aspect-[2/1] w-full object-cover md:block"
              />
            )}
          </section>
        )}
        {connection !== null && connection.status !== "connected" && (
          <ConnectSteps isDemo={isDemo} />
        )}
        <section className="flex flex-col gap-5">
          <h2 className={SECTION_HEADING_CLASS}>Qué puede hacer el agente</h2>
          <div className="grid gap-6 md:grid-cols-2">
            {PERMISSION_CARDS.map((card) => {
              const grant = connection
                ? grantLabel(connection, card.scope)
                : null;
              return (
                <div
                  key={card.scope}
                  className={`${CARD_CLASS} flex flex-col gap-4`}
                >
                  <div className="flex min-h-7 items-center justify-between gap-3">
                    <h3 className="font-display font-semibold text-base text-inkstone">
                      {card.title}
                    </h3>
                    {grant && (
                      <span
                        className={`${PILL_CLASS} ${grant === GRANTED ? "bg-inkstone text-white" : "bg-porcelain text-inkstone"}`}
                      >
                        {grant}
                      </span>
                    )}
                  </div>
                  <ul className="flex flex-col gap-2.5 text-inkstone text-sm">
                    {card.items.map((item) => (
                      <li key={item} className="flex items-start gap-2.5">
                        <span className="mt-0.5 text-slate">
                          <Icon>{STEP_ICON_PATHS.check}</Icon>
                        </span>
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>
              );
            })}
          </div>
        </section>
        {!isDemo && (
          <section className="flex flex-col gap-2">
            <h2 className={SECTION_HEADING_CLASS}>Si algo sale mal</h2>
            <div className="flex flex-col divide-y divide-mist">
              {TROUBLESHOOTING.map((item, index) => (
                <details key={item.seen} open={index === 0} className="group">
                  <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-3 py-3 font-medium text-inkstone text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet [&::-webkit-details-marker]:hidden">
                    {item.seen}
                    <span className="text-slate transition-transform group-open:rotate-90">
                      <Icon>
                        <path d="M9 6l6 6-6 6" />
                      </Icon>
                    </span>
                  </summary>
                  <p className="max-w-[640px] pb-4 text-slate text-sm leading-[1.5]">
                    {item.fix}
                  </p>
                </details>
              ))}
            </div>
          </section>
        )}
      </div>
    </div>
  );
}
