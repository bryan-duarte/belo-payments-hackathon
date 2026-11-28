"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import type { BeloConnection } from "@/lib/types";

const BELO_PAGE_PATH = "/belo";
const CONNECTED_OUTCOME = "connected";
const ERROR_OUTCOME = "error";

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

const STATUS_TAG_CLASS: Record<BeloConnection["status"], string> = {
  connected: "bg-ink text-white",
  needs_reconnect: "border border-ink text-ink",
  disconnected: "bg-sunken text-ink",
};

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

  return (
    <div className="flex flex-col gap-8">
      <h1 className={PAGE_HEADING_CLASS}>Belo account</h1>
      {outcome && (
        <p
          role={outcome.isError ? "alert" : "status"}
          className={outcome.isError ? ERROR_CLASS : "text-sm"}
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
          <div
            className="h-40 animate-pulse rounded-lg bg-sunken"
            aria-busy="true"
          />
        )
      ) : (
        <section className={`${CARD_CLASS} flex flex-col gap-5`}>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-medium">Connection</h2>
            <span
              className={`rounded-full px-3 py-1 text-xs ${STATUS_TAG_CLASS[connection.status]}`}
            >
              {STATUS_LABELS[connection.status]}
            </span>
          </div>
          {connection.status === "disconnected" && (
            <p className="text-muted text-sm">
              Connect your Belo account so the agent can check balances and
              movements and, if you allow it, prepare transfers. Every money
              movement still needs your approval in Belo with a code sent to
              your email.
            </p>
          )}
          {connection.status === "needs_reconnect" && (
            <p className="text-sm">
              Belo stopped accepting this connection. Connect again to keep
              using your account.
            </p>
          )}
          {connection.status !== "disconnected" && (
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-muted">Permissions</dt>
                <dd>{permissionsLabel(connection)}</dd>
              </div>
              {connection.connected_at && (
                <div>
                  <dt className="text-muted">Connected</dt>
                  <dd>{formatDate(connection.connected_at)}</dd>
                </div>
              )}
            </dl>
          )}
          {error && (
            <p role="alert" className={ERROR_CLASS}>
              {error}
            </p>
          )}
          <div className="flex flex-wrap gap-3">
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
            <p className="text-muted text-sm">
              After you disconnect, Belo keeps any access it already gave for up
              to 15 minutes. Ask the Belo team to cut it off at once.
            </p>
          )}
        </section>
      )}
      <section className={`${CARD_CLASS} flex flex-col gap-3`}>
        <h2 className="font-medium">How connecting works</h2>
        <ol className="flex list-decimal flex-col gap-1.5 pl-5 text-sm">
          <li>
            Sign in on Belo with Google or with a code sent to your Belo email.
          </li>
          <li>
            Choose what the agent may do. Read is ticked. Tick Operate if the
            agent should prepare transfers, conversions and pix withdrawals.
          </li>
          <li>Allow, and Belo sends you back here.</li>
        </ol>
      </section>
      <section className={`${CARD_CLASS} flex flex-col gap-3`}>
        <h2 className="font-medium">If something goes wrong</h2>
        <dl className="flex flex-col gap-3 text-sm">
          {TROUBLESHOOTING.map((item) => (
            <div key={item.seen}>
              <dt className="font-medium">{item.seen}</dt>
              <dd className="text-muted">{item.fix}</dd>
            </div>
          ))}
        </dl>
      </section>
    </div>
  );
}
