"use client";

import { type FormEvent, useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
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
    <div className="flex flex-col gap-10" aria-busy="true">
      <span className="sr-only">Cargando tus reglas</span>
      {[4, 2, 3].map((rows) => (
        <div key={rows} className="flex flex-col gap-4">
          <div className="h-5 w-48 animate-pulse rounded bg-cloud" />
          <div className="flex flex-col">
            {[0, 1, 2, 3].slice(0, rows).map((row) => (
              <div
                key={row}
                className="flex items-center gap-4 border-mist border-b py-3"
              >
                <div className="h-4 w-56 animate-pulse rounded bg-cloud" />
                <div className="ml-auto h-10 w-36 animate-pulse rounded-[10px] bg-cloud" />
              </div>
            ))}
          </div>
        </div>
      ))}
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
      .catch(() => setError("No pudimos cargar tus reglas."));
  }, []);

  if (policy === null || draft === null) {
    return (
      <div className="flex flex-col gap-8">
        <h1 className={PAGE_HEADING_CLASS}>Reglas</h1>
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
      setError(
        "Usa montos simples, como 50 o 49.99 (con punto para los decimales).",
      );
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
        saveError instanceof ApiError
          ? saveError.message
          : "No pudimos guardar.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-4">
      <div className="sticky top-0 z-10 -mt-4 flex flex-col gap-3 bg-porcelain pt-4 pb-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-col gap-1">
            <h1 className={PAGE_HEADING_CLASS}>Reglas</h1>
            <p className={PAGE_SUBHEADING_CLASS}>
              Versión {policy.version}
              {isDirty && " · Cambios sin guardar"}
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={discard}
              disabled={!isDirty || isSaving}
              className={GHOST_BUTTON_CLASS}
            >
              Descartar
            </button>
            <button
              type="submit"
              disabled={isSaving}
              className={PRIMARY_BUTTON_CLASS}
            >
              {isSaving ? "Guardando..." : "Guardar reglas"}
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
            Guardado como versión {savedVersion}.
          </output>
        )}
      </div>
      <div className="flex flex-col gap-12">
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
        <CounterpartyTable
          counterpartyLimits={current.counterpartyLimits}
          blocked={current.blocked}
          onLimitChange={updateCounterpartyLimit}
          onAddLimit={() =>
            update({
              counterpartyLimits: [
                ...current.counterpartyLimits,
                { counterparty: "", currency: "CLP", max_amount: "0" },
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
