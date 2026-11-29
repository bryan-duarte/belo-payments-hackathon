"use client";

import { type FormEvent, useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PANEL_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { CounterpartyTable } from "@/components/rules/CounterpartyTable";
import { CurrencyLimitsTable } from "@/components/rules/CurrencyLimitsTable";
import { RiskTable } from "@/components/rules/RiskTable";
import {
  draftFromPolicy,
  EMPTY_LIMITS,
  hasInvalidAmount,
  isSameDraft,
  type RulesDraft,
  toPolicyUpdate,
} from "@/components/rules/rulesDraft";
import { ApiError, api } from "@/lib/api";
import type {
  AgentPolicy,
  CounterpartyLimit,
  Currency,
  CurrencyLimits,
} from "@/lib/types";

function replaceAt<T>(items: T[], index: number, item: T): T[] {
  return items.map((current, position) =>
    position === index ? item : current,
  );
}

function withoutIndex<T>(items: T[], index: number): T[] {
  return items.filter((_item, position) => position !== index);
}

function RulesSkeleton() {
  return (
    <div className="flex flex-col gap-5" aria-busy="true">
      <span className="sr-only">Loading your rules</span>
      <div className={`${PANEL_CLASS} flex flex-col`}>
        <div className="h-14 border-mist border-b" />
        {[0, 1, 2, 3].map((row) => (
          <div
            key={row}
            className="flex items-center gap-4 border-mist border-b px-4 py-3 last:border-b-0"
          >
            <div className="h-4 w-40 animate-pulse rounded bg-cloud" />
            <div className="ml-auto h-9 w-28 animate-pulse rounded-[10px] bg-cloud" />
            <div className="h-9 w-28 animate-pulse rounded-[10px] bg-cloud" />
            <div className="hidden h-4 w-56 animate-pulse rounded bg-cloud md:block" />
          </div>
        ))}
      </div>
      <div className="grid gap-5 lg:grid-cols-[1.25fr_1fr]">
        <div className={`${PANEL_CLASS} h-56 animate-pulse bg-cloud`} />
        <div className={`${PANEL_CLASS} h-56 animate-pulse bg-cloud`} />
      </div>
    </div>
  );
}

export default function RulesPage() {
  const [policy, setPolicy] = useState<AgentPolicy | null>(null);
  const [draft, setDraft] = useState<RulesDraft | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedVersion, setSavedVersion] = useState<number | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    api
      .policy()
      .then((activePolicy) => {
        setPolicy(activePolicy);
        setDraft(draftFromPolicy(activePolicy));
      })
      .catch(() => setError("Could not load your rules."));
  }, []);

  if (policy === null || draft === null) {
    return (
      <div className="flex flex-col gap-6">
        <h1 className={PAGE_HEADING_CLASS}>Rules</h1>
        {error ? (
          <p role="alert" className={ERROR_CLASS}>
            {error}
          </p>
        ) : (
          <RulesSkeleton />
        )}
      </div>
    );
  }

  const current = draft;
  const isDirty = !isSameDraft(current, draftFromPolicy(policy));

  function update(change: Partial<RulesDraft>) {
    setDraft({ ...current, ...change });
    setSavedVersion(null);
  }

  function updateLimit(
    currency: Currency,
    field: keyof CurrencyLimits,
    amount: string,
  ) {
    update({
      limits: {
        ...current.limits,
        [currency]: {
          ...(current.limits[currency] ?? EMPTY_LIMITS),
          [field]: amount,
        },
      },
    });
  }

  function removeCurrency(currency: Currency) {
    const { [currency]: _removed, ...remaining } = current.limits;
    update({ limits: remaining });
  }

  function updateCounterpartyLimit(
    index: number,
    change: Partial<CounterpartyLimit>,
  ) {
    const limit = current.counterpartyLimits[index];
    update({
      counterpartyLimits: replaceAt(current.counterpartyLimits, index, {
        ...limit,
        ...change,
      }),
    });
  }

  function discard() {
    if (policy === null) return;
    setDraft(draftFromPolicy(policy));
    setError(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (hasInvalidAmount(current)) {
      setError("Use plain amounts like 50 or 49.99.");
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      const updated = await api.updatePolicy(toPolicyUpdate(current));
      setPolicy(updated);
      setDraft(draftFromPolicy(updated));
      setSavedVersion(updated.version);
    } catch (saveError) {
      setError(
        saveError instanceof ApiError ? saveError.message : "Could not save.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h1 className={PAGE_HEADING_CLASS}>Rules</h1>
          <p className={PAGE_SUBHEADING_CLASS}>
            Version {policy.version}
            {isDirty && " · Unsaved changes"}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={discard}
            disabled={!isDirty || isSaving}
            className={GHOST_BUTTON_CLASS}
          >
            Discard
          </button>
          <button
            type="submit"
            disabled={isSaving}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isSaving ? "Saving..." : "Save rules"}
          </button>
        </div>
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      {savedVersion !== null && !error && (
        <output className="text-inkstone text-sm">
          Saved as version {savedVersion}.
        </output>
      )}
      <CurrencyLimitsTable
        limits={current.limits}
        paymentsAllowed={current.paymentsAllowed}
        onPaymentsAllowedChange={(paymentsAllowed) =>
          update({ paymentsAllowed })
        }
        onLimitChange={updateLimit}
        onAddCurrency={(currency) =>
          update({ limits: { ...current.limits, [currency]: EMPTY_LIMITS } })
        }
        onRemoveCurrency={removeCurrency}
      />
      <div className="grid items-start gap-5 lg:grid-cols-[1.25fr_1fr]">
        <CounterpartyTable
          counterpartyLimits={current.counterpartyLimits}
          blocked={current.blocked}
          onLimitChange={updateCounterpartyLimit}
          onAddLimit={() =>
            update({
              counterpartyLimits: [
                ...current.counterpartyLimits,
                { counterparty: "", currency: "USD", max_amount: "0" },
              ],
            })
          }
          onRemoveLimit={(index) =>
            update({
              counterpartyLimits: withoutIndex(
                current.counterpartyLimits,
                index,
              ),
            })
          }
          onBlockedChange={(index, name) =>
            update({ blocked: replaceAt(current.blocked, index, name) })
          }
          onAddBlocked={() => update({ blocked: [...current.blocked, ""] })}
          onRemoveBlocked={(index) =>
            update({ blocked: withoutIndex(current.blocked, index) })
          }
        />
        <RiskTable
          reviewThreshold={current.reviewThreshold}
          minConfidence={current.minConfidence}
          onReviewThresholdChange={(reviewThreshold) =>
            update({ reviewThreshold })
          }
          onMinConfidenceChange={(minConfidence) => update({ minConfidence })}
        />
      </div>
    </form>
  );
}
