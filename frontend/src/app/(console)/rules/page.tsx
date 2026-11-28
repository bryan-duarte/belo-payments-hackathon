"use client";

import { type FormEvent, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import type {
  AgentPolicy,
  CounterpartyLimit,
  Currency,
  CurrencyLimits,
  OperationKind,
} from "@/lib/types";

const CURRENCIES: Currency[] = [
  "ARS",
  "USD",
  "USDC",
  "BRL",
  "MXN",
  "COP",
  "CLP",
];
const PAYMENT_OPERATION: OperationKind = "payment";
const DECIMAL_AMOUNT = /^\d+(\.\d{1,6})?$/;
const EMPTY_LIMITS: CurrencyLimits = {
  per_operation_max: "0",
  auto_approve_max: "0",
  monthly_budget: "0",
  daily_max: "",
};
const LIMIT_FIELDS: { key: keyof CurrencyLimits; label: string }[] = [
  { key: "auto_approve_max", label: "Pay without asking up to" },
  { key: "per_operation_max", label: "Never pay more than" },
  { key: "monthly_budget", label: "Monthly budget" },
  { key: "daily_max", label: "Daily limit (optional)" },
];
const OPTIONAL_LIMIT_FIELDS: (keyof CurrencyLimits)[] = ["daily_max"];
const RATIO_STEP = "0.05";

type LimitsDraft = Partial<Record<Currency, CurrencyLimits>>;

function hasInvalidAmount(
  limits: LimitsDraft,
  counterpartyLimits: CounterpartyLimit[],
): boolean {
  const invalidCurrencyLimit = Object.values(limits).some((currencyLimits) =>
    Object.entries(currencyLimits ?? {}).some(([field, amount]) => {
      const isOptional = OPTIONAL_LIMIT_FIELDS.includes(
        field as keyof CurrencyLimits,
      );
      if (isOptional && !amount) return false;
      return !DECIMAL_AMOUNT.test(amount ?? "");
    }),
  );
  const invalidCounterpartyLimit = counterpartyLimits.some(
    (limit) =>
      !limit.counterparty.trim() || !DECIMAL_AMOUNT.test(limit.max_amount),
  );
  return invalidCurrencyLimit || invalidCounterpartyLimit;
}

function withoutEmptyOptionals(limits: LimitsDraft): LimitsDraft {
  return Object.fromEntries(
    Object.entries(limits).map(([currency, currencyLimits]) => [
      currency,
      { ...currencyLimits, daily_max: currencyLimits?.daily_max || null },
    ]),
  );
}

function asPercent(ratio: string): string {
  return `${Math.round(Number(ratio) * 100)}%`;
}

function blockedList(text: string): string[] {
  return text
    .split("\n")
    .map((counterparty) => counterparty.trim())
    .filter(Boolean);
}

export default function RulesPage() {
  const [policy, setPolicy] = useState<AgentPolicy | null>(null);
  const [limits, setLimits] = useState<LimitsDraft>({});
  const [paymentsAllowed, setPaymentsAllowed] = useState(true);
  const [blockedText, setBlockedText] = useState("");
  const [counterpartyLimits, setCounterpartyLimits] = useState<
    CounterpartyLimit[]
  >([]);
  const [reviewThreshold, setReviewThreshold] = useState("0.6");
  const [minConfidence, setMinConfidence] = useState("0.7");
  const [error, setError] = useState<string | null>(null);
  const [savedVersion, setSavedVersion] = useState<number | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    api
      .policy()
      .then((activePolicy) => {
        setPolicy(activePolicy);
        setLimits(activePolicy.limits);
        setPaymentsAllowed(
          activePolicy.allowed_operations.includes(PAYMENT_OPERATION),
        );
        setBlockedText(activePolicy.blocked_counterparties.join("\n"));
        setCounterpartyLimits(activePolicy.counterparty_limits);
        setReviewThreshold(activePolicy.risk.review_threshold);
        setMinConfidence(activePolicy.risk.min_agent_confidence);
      })
      .catch(() => setError("Could not load your rules."));
  }, []);

  function updateLimit(
    currency: Currency,
    field: keyof CurrencyLimits,
    amount: string,
  ) {
    setLimits((current) => ({
      ...current,
      [currency]: { ...(current[currency] ?? EMPTY_LIMITS), [field]: amount },
    }));
  }

  function addCurrency(currency: Currency) {
    setLimits((current) => ({ ...current, [currency]: EMPTY_LIMITS }));
  }

  function removeCurrency(currency: Currency) {
    setLimits((current) => {
      const { [currency]: _removed, ...remaining } = current;
      return remaining;
    });
  }

  function updateCounterpartyLimit(
    index: number,
    change: Partial<CounterpartyLimit>,
  ) {
    setCounterpartyLimits((current) =>
      current.map((limit, position) =>
        position === index ? { ...limit, ...change } : limit,
      ),
    );
  }

  function addCounterpartyLimit() {
    setCounterpartyLimits((current) => [
      ...current,
      { counterparty: "", currency: "USD", max_amount: "0" },
    ]);
  }

  function removeCounterpartyLimit(index: number) {
    setCounterpartyLimits((current) =>
      current.filter((_limit, position) => position !== index),
    );
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (hasInvalidAmount(limits, counterpartyLimits)) {
      setError("Use plain amounts like 50 or 49.99.");
      return;
    }
    setIsSaving(true);
    setError(null);
    try {
      const updated = await api.updatePolicy({
        allowed_operations: paymentsAllowed ? [PAYMENT_OPERATION] : [],
        limits: withoutEmptyOptionals(limits),
        blocked_counterparties: blockedList(blockedText),
        counterparty_limits: counterpartyLimits,
        risk: {
          review_threshold: reviewThreshold,
          min_agent_confidence: minConfidence,
        },
      });
      setPolicy(updated);
      setLimits(updated.limits);
      setCounterpartyLimits(updated.counterparty_limits);
      setSavedVersion(updated.version);
    } catch (saveError) {
      setError(
        saveError instanceof ApiError ? saveError.message : "Could not save.",
      );
    } finally {
      setIsSaving(false);
    }
  }

  if (policy === null) {
    return (
      <div className="flex flex-col gap-8">
        <h1 className={PAGE_HEADING_CLASS}>Rules</h1>
        {error ? (
          <p role="alert" className={ERROR_CLASS}>
            {error}
          </p>
        ) : (
          <div
            className="h-64 animate-pulse rounded-lg bg-sunken"
            aria-busy="true"
          />
        )}
      </div>
    );
  }

  const configuredCurrencies = CURRENCIES.filter(
    (currency) => limits[currency],
  );
  const unconfiguredCurrencies = CURRENCIES.filter(
    (currency) => !limits[currency],
  );

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h1 className={PAGE_HEADING_CLASS}>Rules</h1>
        <span className="text-muted text-sm">Version {policy.version}</span>
      </div>
      <section className={`${CARD_CLASS} flex flex-col gap-3`}>
        <h2 className="font-medium">What the agent may do</h2>
        <label className="flex min-h-10 items-center gap-3 text-sm">
          <input
            type="checkbox"
            checked={paymentsAllowed}
            onChange={(event) => setPaymentsAllowed(event.target.checked)}
            className="size-4 accent-ink"
          />
          Request payments
        </label>
      </section>
      <section className={`${CARD_CLASS} flex flex-col gap-4`}>
        <h2 className="font-medium">Limits per currency</h2>
        <p className="text-muted text-sm">
          Payments in a currency without limits are always blocked.
        </p>
        {configuredCurrencies.map((currency) => (
          <fieldset
            key={currency}
            className="flex flex-col gap-3 border-line border-t pt-4"
          >
            <div className="flex items-center justify-between">
              <legend className="font-medium text-sm">{currency}</legend>
              <button
                type="button"
                onClick={() => removeCurrency(currency)}
                className="text-muted text-sm hover:text-belo"
              >
                Remove
              </button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              {LIMIT_FIELDS.map((field) => (
                <label
                  key={field.key}
                  className="flex flex-col gap-1.5 text-sm"
                >
                  {field.label}
                  <input
                    inputMode="decimal"
                    value={limits[currency]?.[field.key] ?? ""}
                    placeholder={
                      OPTIONAL_LIMIT_FIELDS.includes(field.key)
                        ? "No limit"
                        : undefined
                    }
                    onChange={(event) =>
                      updateLimit(currency, field.key, event.target.value)
                    }
                    className={`${INPUT_CLASS} font-mono`}
                  />
                </label>
              ))}
            </div>
          </fieldset>
        ))}
        {unconfiguredCurrencies.length > 0 && (
          <div className="flex flex-wrap gap-2 border-line border-t pt-4">
            {unconfiguredCurrencies.map((currency) => (
              <button
                key={currency}
                type="button"
                onClick={() => addCurrency(currency)}
                className={GHOST_BUTTON_CLASS}
              >
                Add {currency}
              </button>
            ))}
          </div>
        )}
      </section>
      <section className={`${CARD_CLASS} flex flex-col gap-4`}>
        <h2 className="font-medium">Limits per counterparty</h2>
        <p className="text-muted text-sm">
          A payment above the limit waits for your approval.
        </p>
        {counterpartyLimits.map((limit, index) => (
          <div
            // biome-ignore lint/suspicious/noArrayIndexKey: rows have no id until saved
            key={index}
            className="grid gap-3 border-line border-t pt-4 sm:grid-cols-[1fr_7rem_9rem_auto] sm:items-end"
          >
            <label className="flex flex-col gap-1.5 text-sm">
              Counterparty
              <input
                value={limit.counterparty}
                onChange={(event) =>
                  updateCounterpartyLimit(index, {
                    counterparty: event.target.value,
                  })
                }
                className={INPUT_CLASS}
              />
            </label>
            <label className="flex flex-col gap-1.5 text-sm">
              Currency
              <select
                value={limit.currency}
                onChange={(event) =>
                  updateCounterpartyLimit(index, {
                    currency: event.target.value as Currency,
                  })
                }
                className={INPUT_CLASS}
              >
                {CURRENCIES.map((currency) => (
                  <option key={currency} value={currency}>
                    {currency}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex flex-col gap-1.5 text-sm">
              Up to
              <input
                inputMode="decimal"
                value={limit.max_amount}
                onChange={(event) =>
                  updateCounterpartyLimit(index, {
                    max_amount: event.target.value,
                  })
                }
                className={`${INPUT_CLASS} font-mono`}
              />
            </label>
            <button
              type="button"
              onClick={() => removeCounterpartyLimit(index)}
              className="min-h-10 text-muted text-sm hover:text-belo"
            >
              Remove
            </button>
          </div>
        ))}
        <div className="border-line border-t pt-4">
          <button
            type="button"
            onClick={addCounterpartyLimit}
            className={GHOST_BUTTON_CLASS}
          >
            Add counterparty limit
          </button>
        </div>
      </section>
      <section className={`${CARD_CLASS} flex flex-col gap-4`}>
        <h2 className="font-medium">When to ask you first</h2>
        <p className="text-muted text-sm">
          Each payment gets a risk score from 0 to 1: new counterparty (+0.35),
          amount at 3x your 30-day average (+0.30, or +0.15 at 2x), 3 or more
          payments in 24 hours (+0.20) and between midnight and 6 AM (+0.15).
        </p>
        <label className="flex flex-col gap-1.5 text-sm">
          <span className="flex justify-between">
            Ask me when the risk score reaches
            <span className="font-mono">
              {Number(reviewThreshold).toFixed(2)}
            </span>
          </span>
          <input
            type="range"
            min="0"
            max="1"
            step={RATIO_STEP}
            value={reviewThreshold}
            onChange={(event) => setReviewThreshold(event.target.value)}
            className="accent-ink"
          />
        </label>
        <label className="flex flex-col gap-1.5 text-sm">
          <span className="flex justify-between">
            Ask me when the agent is less sure than
            <span className="font-mono">{asPercent(minConfidence)}</span>
          </span>
          <input
            type="range"
            min="0"
            max="1"
            step={RATIO_STEP}
            value={minConfidence}
            onChange={(event) => setMinConfidence(event.target.value)}
            className="accent-ink"
          />
        </label>
      </section>
      <section className={`${CARD_CLASS} flex flex-col gap-3`}>
        <label htmlFor="blocked" className="font-medium">
          Never pay these counterparties
        </label>
        <p className="text-muted text-sm">One name per line.</p>
        <textarea
          id="blocked"
          rows={4}
          value={blockedText}
          onChange={(event) => setBlockedText(event.target.value)}
          className={INPUT_CLASS}
        />
      </section>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      {savedVersion !== null && !error && (
        <output className="text-sm">Saved as version {savedVersion}.</output>
      )}
      <div className="flex justify-end">
        <button
          type="submit"
          disabled={isSaving}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSaving ? "Saving..." : "Save rules"}
        </button>
      </div>
    </form>
  );
}
