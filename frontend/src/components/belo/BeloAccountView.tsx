"use client";

import Image from "next/image";
import { useRouter, useSearchParams } from "next/navigation";
import { type ReactNode, useCallback, useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import type { BeloConnection } from "@/lib/types";

const BELO_PAGE_PATH = "/belo";
const CONNECTED_OUTCOME = "connected";
const ERROR_OUTCOME = "error";
const HERO_TITLE_CLASS =
  "text-[26px] font-bold leading-[1.2] tracking-[-0.01em] text-inkstone";
const PILL_CLASS =
  "inline-flex items-center whitespace-nowrap rounded-full px-3 py-1 text-xs font-medium";

const CONNECT_FAILURES: Record<string, string> = {
  access_denied: "You cancelled the connection on Belo. Nothing was shared.",
  expired_state:
    "That connection attempt expired or was already used. Start again.",
  issuer_mismatch:
    "The answer did not come from Belo, so it was ignored. Start again.",
  exchange_failed: "Belo did not finish the connection. Try again in a minute.",
  oauth_error: "Belo could not complete the login. Try again.",
};
const UNKNOWN_FAILURE = "The connection did not finish. Try again.";

const TROUBLESHOOTING = [
  {
    seen: "We could not find your Belo account",
    fix: "You signed in with a Google account whose email is not your Belo email. Sign in with the email code instead.",
  },
  {
    seen: "We could not sign you in with that account",
    fix: "Your email is not enabled for the hackathon. Ask the Belo team.",
  },
  {
    seen: "The email code does not arrive",
    fix: "Check spam and wait a minute before asking for another code.",
  },
  {
    seen: "Too many attempts (429)",
    fix: "Many people share the same network. Wait a minute and retry.",
  },
  {
    seen: "A tool says you have no permission",
    fix: "You did not tick that permission. Disconnect, then connect again and tick Operate.",
  },
];

const STATUS_LABELS: Record<BeloConnection["status"], string> = {
  connected: "Connected",
  needs_reconnect: "Needs reconnect",
  disconnected: "Not connected",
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
    title: "Sign in on Belo",
    text: "With Google or with a code sent to your Belo email.",
  },
  {
    icon: "check",
    title: "Choose what the agent may do",
    text: "Read is ticked. Tick Operate so the agent can prepare transfers, conversions and pix withdrawals.",
  },
  {
    icon: "arrow",
    title: "Allow, and Belo sends you back here",
    text: "You land on this page, connected.",
  },
];

const PERMISSION_CARDS = [
  {
    scope: "read" as const,
    title: "With Read",
    items: ["See USD, ARS and USDT balances", "See your movements"],
  },
  {
    scope: "operate" as const,
    title: "With Operate",
    items: [
      "Prepare transfers and conversions",
      "Prepare pix withdrawals, you approve in Belo",
    ],
  },
];

function outcomeMessage(outcome: string | null, reason: string | null) {
  if (outcome === CONNECTED_OUTCOME) {
    return { text: "Your Belo account is connected.", isError: false };
  }
  if (outcome === ERROR_OUTCOME) {
    const text = (reason && CONNECT_FAILURES[reason]) ?? UNKNOWN_FAILURE;
    return { text, isError: true };
  }
  return null;
}

function permissionsLabel(connection: BeloConnection): string {
  if (connection.can_operate === true) return "Read and operate";
  if (connection.can_operate === false) return "Read only";
  return connection.scopes.length > 0
    ? connection.scopes.join(", ")
    : "As granted on Belo";
}

function formatDate(isoDate: string): string {
  return new Date(isoDate).toLocaleString();
}

// Read comes with every connection; Operate is known only when Belo reports it.
function grantLabel(
  connection: BeloConnection,
  scope: "read" | "operate",
): string | null {
  if (connection.status === "disconnected") return null;
  if (scope === "read") return "Granted";
  if (connection.can_operate === null) return null;
  return connection.can_operate ? "Granted" : "Not granted";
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

function ConnectSteps() {
  return (
    <div className="flex flex-col gap-4 border-mist border-t pt-6">
      <h3 className="eyebrow">How connecting works</h3>
      <ol className="grid gap-4 md:grid-cols-3">
        {STEPS.map((step) => (
          <li key={step.title} className="flex gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-cloud text-inkstone">
              <Icon>{STEP_ICON_PATHS[step.icon]}</Icon>
            </span>
            <div className="flex flex-col gap-0.5 text-sm">
              <span className="font-bold text-inkstone">{step.title}</span>
              <span className="text-slate">{step.text}</span>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

function ConnectionDetails({ connection }: { connection: BeloConnection }) {
  return (
    <dl className="grid gap-3 text-sm sm:grid-cols-2">
      <div className="flex flex-col gap-0.5">
        <dt className="text-slate">Permissions</dt>
        <dd className="font-medium text-inkstone">
          {permissionsLabel(connection)}
        </dd>
      </div>
      {connection.connected_at && (
        <div className="flex flex-col gap-0.5">
          <dt className="text-slate">Connected</dt>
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
    <div
      className="flex flex-col gap-4 rounded-2xl border border-mist p-6 sm:p-8"
      aria-busy="true"
    >
      <div className="h-8 w-3/4 max-w-md animate-pulse rounded bg-cloud" />
      <div className="h-4 w-2/3 max-w-sm animate-pulse rounded bg-cloud" />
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
  const [outcome] = useState(() =>
    outcomeMessage(searchParams.get("status"), searchParams.get("reason")),
  );

  const load = useCallback(() => {
    api
      .beloConnection()
      .then(setConnection)
      .catch(() => setError("Could not load your Belo connection."));
  }, []);

  useEffect(() => {
    load();
    if (searchParams.has("status")) {
      router.replace(BELO_PAGE_PATH);
    }
  }, [load, router, searchParams]);

  async function connect() {
    setIsBusy(true);
    setError(null);
    try {
      const { authorize_url } = await api.startBeloConnect();
      window.location.assign(authorize_url);
    } catch (connectError) {
      setError(
        connectError instanceof ApiError
          ? connectError.message
          : "Could not reach Belo.",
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
      setError("Could not disconnect. Try again.");
    } finally {
      setIsBusy(false);
    }
  }

  const status = connection?.status ?? null;
  const showsImage = status === "disconnected" || status === "needs_reconnect";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className={PAGE_HEADING_CLASS}>Belo account</h1>
        {status && (
          <span className={`${PILL_CLASS} ${STATUS_TAG_CLASS[status]}`}>
            {STATUS_LABELS[status]}
          </span>
        )}
      </div>
      {outcome && (
        <p
          role={outcome.isError ? "alert" : "status"}
          className={
            outcome.isError
              ? ERROR_CLASS
              : "rounded-[10px] border border-mist px-3 py-2 text-inkstone text-sm"
          }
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
        <section className="flex flex-col gap-6 rounded-2xl border border-mist bg-porcelain p-6 sm:p-8">
          <div
            className={`grid items-center gap-6 ${showsImage ? "lg:grid-cols-[1fr_minmax(0,420px)]" : ""}`}
          >
            <div className="flex flex-col gap-4">
              {connection.status === "disconnected" && (
                <>
                  <h2 className={HERO_TITLE_CLASS}>
                    Connect Belo so the agent can see your balances and prepare
                    payments
                  </h2>
                  <p className={`${PAGE_SUBHEADING_CLASS} max-w-lg`}>
                    Every money movement still needs your approval in Belo, with
                    a code sent to your email.
                  </p>
                </>
              )}
              {connection.status === "needs_reconnect" && (
                <>
                  <h2 className={HERO_TITLE_CLASS}>
                    Reconnect Belo to keep using your account
                  </h2>
                  <p className={`${PAGE_SUBHEADING_CLASS} max-w-lg`}>
                    Belo stopped accepting this connection. Connect again to
                    keep using your account.
                  </p>
                </>
              )}
              {connection.status === "connected" && (
                <>
                  <h2 className={HERO_TITLE_CLASS}>
                    Your Belo account is connected
                  </h2>
                  <p className={`${PAGE_SUBHEADING_CLASS} max-w-lg`}>
                    The agent can check balances and movements
                    {connection.can_operate ? " and prepare transfers" : ""}.
                    Every money movement still needs your approval in Belo.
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
              <div className="flex flex-wrap items-center gap-3">
                {connection.status !== "connected" && (
                  <button
                    type="button"
                    onClick={connect}
                    disabled={isBusy}
                    className={PRIMARY_BUTTON_CLASS}
                  >
                    {connection.status === "needs_reconnect"
                      ? "Reconnect Belo"
                      : "Connect Belo"}
                  </button>
                )}
                {connection.status !== "disconnected" && (
                  <button
                    type="button"
                    onClick={disconnect}
                    disabled={isBusy}
                    className={GHOST_BUTTON_CLASS}
                  >
                    Disconnect
                  </button>
                )}
              </div>
              {connection.status === "connected" && (
                <p className="max-w-lg text-smoke text-xs">
                  After you disconnect, Belo keeps any access it already gave
                  for up to 15 minutes. Ask the Belo team to cut it off at once.
                </p>
              )}
            </div>
            {showsImage && (
              <Image
                src="/images/wallet-bridge.webp"
                alt=""
                width={1184}
                height={880}
                sizes="(min-width: 1024px) 420px, 100vw"
                className="hidden h-auto w-full rounded-xl sm:block"
              />
            )}
          </div>
          {connection.status !== "connected" && <ConnectSteps />}
        </section>
      )}
      <div className="grid gap-4 md:grid-cols-2">
        {PERMISSION_CARDS.map((card) => {
          const grant = connection ? grantLabel(connection, card.scope) : null;
          return (
            <section
              key={card.scope}
              className="flex flex-col gap-3 rounded-2xl border border-mist bg-porcelain p-5"
            >
              <div className="flex items-center justify-between gap-3">
                <h2 className="font-bold text-inkstone">{card.title}</h2>
                {grant && (
                  <span
                    className={`${PILL_CLASS} ${grant === "Granted" ? "bg-inkstone text-white" : "bg-cloud text-inkstone"}`}
                  >
                    {grant}
                  </span>
                )}
              </div>
              <ul className="flex flex-col gap-2 text-inkstone text-sm">
                {card.items.map((item) => (
                  <li key={item} className="flex items-start gap-2">
                    <span className="mt-0.5 text-slate">
                      <Icon>{STEP_ICON_PATHS.check}</Icon>
                    </span>
                    {item}
                  </li>
                ))}
              </ul>
            </section>
          );
        })}
      </div>
      <section className="flex flex-col gap-3">
        <h2 className="font-bold text-inkstone">If something goes wrong</h2>
        <div className="flex flex-col gap-2">
          {TROUBLESHOOTING.map((item, index) => (
            <details
              key={item.seen}
              open={index === 0}
              className="group rounded-xl bg-cloud"
            >
              <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-xl px-4 py-3 font-medium text-inkstone text-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet [&::-webkit-details-marker]:hidden">
                {item.seen}
                <span className="text-slate transition-transform group-open:rotate-90">
                  <Icon>
                    <path d="M9 6l6 6-6 6" />
                  </Icon>
                </span>
              </summary>
              <p className="px-4 pb-4 text-slate text-sm">{item.fix}</p>
            </details>
          ))}
        </div>
      </section>
    </div>
  );
}
