import { Switch } from "@/components/console/Switch";
import type { Currency, CurrencyLimits } from "@/lib/types";
import {
  CELL_CLASS,
  HEAD_CELL_CLASS,
  MEANING_CELL_CLASS,
  PlusIcon,
  RulesPanel,
  TABLE_CLASS,
  TABLE_INPUT_CLASS,
  TEXT_BUTTON_CLASS,
} from "./RulesPanel";
import {
  CURRENCIES,
  type LimitsDraft,
  OPTIONAL_LIMIT_FIELDS,
} from "./rulesDraft";

const LIMIT_FIELDS: {
  key: keyof CurrencyLimits;
  label: string;
  meaning: string;
}[] = [
  {
    key: "auto_approve_max",
    label: "Pay without asking up to",
    meaning:
      "Smaller payments go out on their own. Above this, the agent asks you.",
  },
  {
    key: "per_operation_max",
    label: "Never pay more than",
    meaning: "Larger payments are blocked, even if you approve.",
  },
  {
    key: "monthly_budget",
    label: "Monthly budget",
    meaning: "Over budget, the agent asks you.",
  },
  {
    key: "daily_max",
    label: "Daily limit (optional)",
    meaning: "Over this, the agent asks you. Leave empty for no daily limit.",
  },
];

export function CurrencyLimitsTable({
  limits,
  paymentsAllowed,
  onPaymentsAllowedChange,
  onLimitChange,
  onAddCurrency,
  onRemoveCurrency,
}: {
  limits: LimitsDraft;
  paymentsAllowed: boolean;
  onPaymentsAllowedChange: (allowed: boolean) => void;
  onLimitChange: (
    currency: Currency,
    field: keyof CurrencyLimits,
    amount: string,
  ) => void;
  onAddCurrency: (currency: Currency) => void;
  onRemoveCurrency: (currency: Currency) => void;
}) {
  const configured = CURRENCIES.filter((currency) => limits[currency]);
  const unconfigured = CURRENCIES.filter((currency) => !limits[currency]);

  return (
    <RulesPanel
      title="Limits per currency"
      action={
        <span className="flex items-center gap-1 text-slate text-sm">
          Request payments
          <Switch
            checked={paymentsAllowed}
            onChange={onPaymentsAllowedChange}
            label="Let the agent request payments"
          />
        </span>
      }
    >
      <table className={TABLE_CLASS}>
        <thead>
          <tr>
            <th scope="col" className={HEAD_CELL_CLASS}>
              Limit
            </th>
            {configured.map((currency) => (
              <th
                key={currency}
                scope="col"
                className={`${HEAD_CELL_CLASS} w-40 text-right`}
              >
                <span className="inline-flex items-center gap-1">
                  {currency}
                  <button
                    type="button"
                    onClick={() => onRemoveCurrency(currency)}
                    aria-label={`Remove ${currency} limits`}
                    className="inline-flex size-8 items-center justify-center rounded-full text-smoke transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
                  >
                    <svg
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.75"
                      aria-hidden="true"
                    >
                      <path d="M6 6l12 12M18 6 6 18" />
                    </svg>
                  </button>
                </span>
              </th>
            ))}
            <th scope="col" className={`${HEAD_CELL_CLASS} min-w-56`}>
              What it means
            </th>
          </tr>
        </thead>
        <tbody>
          {configured.length === 0 && (
            <tr>
              <td colSpan={2} className={`${CELL_CLASS} text-slate`}>
                No currency has limits yet, so every payment is blocked. Add a
                currency below to start.
              </td>
            </tr>
          )}
          {configured.length > 0 &&
            LIMIT_FIELDS.map((field) => (
              <tr key={field.key}>
                <th
                  scope="row"
                  className={`${CELL_CLASS} min-w-44 text-left font-normal text-inkstone`}
                >
                  {field.label}
                </th>
                {configured.map((currency) => (
                  <td key={currency} className={`${CELL_CLASS} py-1.5`}>
                    <input
                      inputMode="decimal"
                      aria-label={`${field.label}, ${currency}`}
                      value={limits[currency]?.[field.key] ?? ""}
                      placeholder={
                        OPTIONAL_LIMIT_FIELDS.includes(field.key)
                          ? "No limit"
                          : undefined
                      }
                      onChange={(event) =>
                        onLimitChange(currency, field.key, event.target.value)
                      }
                      className={TABLE_INPUT_CLASS}
                    />
                  </td>
                ))}
                <td className={MEANING_CELL_CLASS}>{field.meaning}</td>
              </tr>
            ))}
        </tbody>
      </table>
      <div className="flex flex-wrap items-center gap-1 border-mist border-t px-2 py-2">
        <span className="px-2 text-[13px] text-slate">
          Payments in a currency without limits are always blocked.
        </span>
        {unconfigured.map((currency) => (
          <button
            key={currency}
            type="button"
            onClick={() => onAddCurrency(currency)}
            aria-label={`Add ${currency} limits`}
            className={TEXT_BUTTON_CLASS}
          >
            <PlusIcon />
            {currency}
          </button>
        ))}
      </div>
    </RulesPanel>
  );
}
