"use client";

import { useCallback, useEffect, useState } from "react";
import { BalanceStrip } from "@/components/accounts/BalanceStrip";
import { PendingOperation } from "@/components/approvals/PendingOperation";
import { ERROR_CLASS, PAGE_HEADING_CLASS } from "@/components/console/styles";
import { api } from "@/lib/api";
import type { AccountBalance, OperationRecord } from "@/lib/types";

export default function ApprovalsPage() {
  const [pending, setPending] = useState<OperationRecord[] | null>(null);
  const [balances, setBalances] = useState<AccountBalance[] | null>(null);
  const [lastOutcome, setLastOutcome] = useState<OperationRecord | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    Promise.all([api.operations("pending_approval"), api.accounts()])
      .then(([pendingOperations, accountBalances]) => {
        setPending(pendingOperations);
        setBalances(accountBalances);
      })
      .catch(() => setLoadError("Could not load pending approvals."));
  }, []);

  useEffect(() => refresh(), [refresh]);

  function handleDecided(outcome: OperationRecord) {
    setLastOutcome(outcome);
    refresh();
  }

  return (
    <div className="flex flex-col gap-8">
      <h1 className={PAGE_HEADING_CLASS}>
        Approvals{pending && pending.length > 0 ? ` (${pending.length})` : ""}
      </h1>
      <BalanceStrip balances={balances} />
      {lastOutcome && (
        <output className="rounded-lg border border-line px-4 py-3 text-sm">
          {lastOutcome.decisions.at(-1)?.explanation}
        </output>
      )}
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {pending === null && !loadError && (
        <div
          className="h-48 animate-pulse rounded-lg bg-sunken"
          aria-busy="true"
        />
      )}
      {pending?.length === 0 && (
        <p className="text-muted text-sm">
          Nothing waits for you. Payments over your auto-approve limit or
          monthly budget show up here.
        </p>
      )}
      <div className="flex flex-col gap-4">
        {pending?.map((operation) => (
          <PendingOperation
            key={operation.id}
            operation={operation}
            onDecided={handleDecided}
            onFailed={refresh}
          />
        ))}
      </div>
    </div>
  );
}
