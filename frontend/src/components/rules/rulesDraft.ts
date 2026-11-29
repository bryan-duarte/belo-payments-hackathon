import type {
  AgentPolicy,
  AgentPolicyUpdate,
  CounterpartyLimit,
  Currency,
  CurrencyLimits,
  OperationKind,
} from "@/lib/types";

export const CURRENCIES: Currency[] = [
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
export const EMPTY_LIMITS: CurrencyLimits = {
  per_operation_max: "0",
  auto_approve_max: "0",
  monthly_budget: "0",
  daily_max: "",
};
export const OPTIONAL_LIMIT_FIELDS: (keyof CurrencyLimits)[] = ["daily_max"];

export type LimitsDraft = Partial<Record<Currency, CurrencyLimits>>;

export type RulesDraft = {
  paymentsAllowed: boolean;
  limits: LimitsDraft;
  counterpartyLimits: CounterpartyLimit[];
  blocked: string[];
  reviewThreshold: string;
  minConfidence: string;
};

export function draftFromPolicy(policy: AgentPolicy): RulesDraft {
  return {
    paymentsAllowed: policy.allowed_operations.includes(PAYMENT_OPERATION),
    limits: policy.limits,
    counterpartyLimits: policy.counterparty_limits,
    blocked: policy.blocked_counterparties,
    reviewThreshold: policy.risk.review_threshold,
    minConfidence: policy.risk.min_agent_confidence,
  };
}

export function hasInvalidAmount(draft: RulesDraft): boolean {
  const invalidCurrencyLimit = Object.values(draft.limits).some(
    (currencyLimits) =>
      Object.entries(currencyLimits ?? {}).some(([field, amount]) => {
        const isOptional = OPTIONAL_LIMIT_FIELDS.includes(
          field as keyof CurrencyLimits,
        );
        if (isOptional && !amount) return false;
        return !DECIMAL_AMOUNT.test(amount ?? "");
      }),
  );
  const invalidCounterpartyLimit = draft.counterpartyLimits.some(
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

export function toPolicyUpdate(draft: RulesDraft): AgentPolicyUpdate {
  return {
    allowed_operations: draft.paymentsAllowed ? [PAYMENT_OPERATION] : [],
    limits: withoutEmptyOptionals(draft.limits),
    blocked_counterparties: draft.blocked
      .map((counterparty) => counterparty.trim())
      .filter(Boolean),
    counterparty_limits: draft.counterpartyLimits,
    risk: {
      review_threshold: draft.reviewThreshold,
      min_agent_confidence: draft.minConfidence,
    },
  };
}

export function isSameDraft(left: RulesDraft, right: RulesDraft): boolean {
  return (
    JSON.stringify(toPolicyUpdate(left)) ===
    JSON.stringify(toPolicyUpdate(right))
  );
}
