"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PendingOperation } from "@/components/approvals/PendingOperation";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
} from "@/components/console/styles";
import { api } from "@/lib/api";
import { formatAmount, formatMoney } from "@/lib/format";
import type { AccountBalance, OperationRecord } from "@/lib/types";

const KBD_CLASS =
  "inline-flex h-5 items-center rounded-md border border-ash bg-porcelain px-1.5 text-[11px] text-slate";

function isTyping(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLElement &&
    (target.isContentEditable ||
      ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName))
  );
}

function balancesLine(balances: AccountBalance[] | null): string | null {
  if (!balances || balances.length === 0) return null;
  return balances
    .map((balance) => `${formatAmount(balance.available)} ${balance.currency}`)
    .join(" · ")
    .concat(" available");
}

function DecisionSkeleton() {
  return (
    <div aria-hidden className="flex max-w-[720px] flex-col gap-4">
      <div className="h-1 rounded-full bg-cloud" />
      <div className="flex flex-col gap-6 rounded-2xl bg-cloud p-6">
        <div className="h-6 w-1/3 animate-pulse rounded-full bg-porcelain" />
        <div className="h-4 w-1/2 animate-pulse rounded bg-porcelain" />
        <div className="h-11 w-2/3 animate-pulse rounded bg-porcelain" />
        <div className="h-12 animate-pulse rounded-xl bg-porcelain" />
        <div className="h-24 animate-pulse rounded bg-porcelain" />
        <div className="h-10 w-1/2 animate-pulse rounded-full bg-porcelain" />
      </div>
    </div>
  );
}

function EmptyState() {
  return (
    <section className="flex flex-col items-center gap-3 px-6 py-12 text-center">
      <Image
        src="/images/empty-pebble.webp"
        alt=""
        width={1024}
        height={1024}
        sizes="176px"
        className="size-44"
      />
      <h2 className="font-semibold text-inkstone text-xl">
        Nothing waits for you
      </h2>
      <p className="max-w-sm text-slate text-sm leading-relaxed">
        Payments over your pay-without-asking limit or monthly budget land here
        for you to approve or reject. Change those limits in your rules.
      </p>
      <Link href="/rules" className={`${GHOST_BUTTON_CLASS} mt-2`}>
        Review your rules
      </Link>
    </section>
  );
}

export default function ApprovalsPage() {
  const [pending, setPending] = useState<OperationRecord[] | null>(null);
  const [balances, setBalances] = useState<AccountBalance[] | null>(null);
  const [lastOutcome, setLastOutcome] = useState<OperationRecord | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [index, setIndex] = useState(0);

  const refresh = useCallback(() => {
    Promise.all([api.operations("pending_approval"), api.accounts()])
      .then(([pendingOperations, accountBalances]) => {
        setPending(pendingOperations);
        setBalances(accountBalances);
        setLoadError(null);
      })
      .catch(() => setLoadError("Could not load pending approvals."));
  }, []);

  useEffect(() => refresh(), [refresh]);

  const total = pending?.length ?? 0;
  const position = Math.min(index, Math.max(total - 1, 0));
  const current = pending?.[position] ?? null;
  const next = pending?.[position + 1] ?? null;

  const move = useCallback(
    (step: number) => {
      setIndex((value) =>
        Math.max(0, Math.min(Math.min(value, total - 1) + step, total - 1)),
      );
    },
    [total],
  );

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      if (isTyping(event.target)) return;
      if (event.key === "j") move(1);
      if (event.key === "k") move(-1);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [move]);

  function handleDecided(outcome: OperationRecord) {
    setLastOutcome(outcome);
    refresh();
  }

  const balanceCaption = balancesLine(balances);

  return (
    <div className="flex w-full flex-col gap-8">
      <header className="flex flex-col gap-1">
        <h1 className={PAGE_HEADING_CLASS}>Approvals</h1>
        <p className={PAGE_SUBHEADING_CLASS}>
          {pending === null
            ? "Loading..."
            : `${total} ${total === 1 ? "payment waits" : "payments wait"} for you`}
          {balanceCaption ? ` · ${balanceCaption}` : ""}
        </p>
      </header>
      {lastOutcome && (
        <output className="max-w-[720px] rounded-xl bg-cloud px-4 py-3 text-inkstone text-sm">
          {lastOutcome.decisions.at(-1)?.explanation}
        </output>
      )}
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {pending === null && !loadError && <DecisionSkeleton />}
      {pending?.length === 0 && <EmptyState />}
      {current && (
        <section
          aria-label="Decision"
          className="flex max-w-[720px] flex-col gap-4"
        >
          <div className="flex gap-1.5" aria-hidden>
            {pending?.map((operation, step) => (
              <span
                key={operation.id}
                className={`h-1 flex-1 rounded-full ${step <= position ? "bg-inkstone" : "bg-mist"}`}
              />
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 text-slate text-sm">
            <span aria-live="polite">
              Decision {position + 1} of {total}
            </span>
            {next && (
              <span className="tabular-nums">
                Next: {next.request.counterparty},{" "}
                {formatMoney(next.request.amount)}
              </span>
            )}
          </div>
          <PendingOperation
            key={current.id}
            operation={current}
            onDecided={handleDecided}
            onFailed={refresh}
          />
          {total > 1 && (
            <nav
              aria-label="Move between decisions"
              className="flex flex-wrap items-center gap-2"
            >
              <button
                type="button"
                onClick={() => move(-1)}
                disabled={position === 0}
                className={GHOST_BUTTON_CLASS}
              >
                Previous
              </button>
              <button
                type="button"
                onClick={() => move(1)}
                disabled={position >= total - 1}
                className={GHOST_BUTTON_CLASS}
              >
                Next
              </button>
              <span className="ml-auto hidden items-center gap-4 text-slate text-xs sm:flex">
                <span className="flex items-center gap-1.5">
                  <kbd className={KBD_CLASS}>K</kbd>
                  Previous
                </span>
                <span className="flex items-center gap-1.5">
                  <kbd className={KBD_CLASS}>J</kbd>
                  Next
                </span>
              </span>
            </nav>
          )}
        </section>
      )}
    </div>
  );
}
