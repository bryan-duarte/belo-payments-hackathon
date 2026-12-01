import { Switch } from "@/components/console/Switch";
import type { Currency, CurrencyLimits } from "@/lib/types";
import {
  AMOUNT_INPUT_CLASS,
  CELL_BASE_CLASS,
  CELL_CLASS,
  FIELD_CLASS,
  HEAD_CELL_BASE_CLASS,
  HEAD_CELL_CLASS,
  RulesSection,
  TABLE_CLASS,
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
    label: "Sin revisión extra hasta",
    meaning:
      "Hasta este monto, la solicitud queda lista para que la apruebes. Sobre este monto, se marca para revisar.",
  },
  {
    key: "per_operation_max",
    label: "Nunca transferir más de",
    meaning: "Las solicitudes mayores se bloquean, aunque las apruebes.",
  },
  {
    key: "monthly_budget",
    label: "Presupuesto mensual",
    meaning: "Si se supera el presupuesto, el agente te pregunta.",
  },
  {
    key: "daily_max",
    label: "Límite diario (opcional)",
    meaning:
      "Sobre este monto, el agente te pregunta. Déjalo vacío para no tener límite diario.",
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
    <RulesSection
      title="Límites por moneda"
      description="Los pagos en una moneda sin límites siempre se bloquean."
      action={
        <div className="flex items-center gap-2">
          <span className="text-inkstone text-sm">Solicitar pagos</span>
          <Switch
            checked={paymentsAllowed}
            onChange={onPaymentsAllowedChange}
            label="Permitir que el agente solicite pagos"
          />
        </div>
      }
    >
      <table className={TABLE_CLASS}>
        <thead>
          <tr>
            <th scope="col" className={HEAD_CELL_CLASS}>
              Límite
            </th>
            {configured.map((currency) => (
              <th
                key={currency}
                scope="col"
                className={`${HEAD_CELL_BASE_CLASS} w-40 pl-4 text-right`}
              >
                <span className="inline-flex items-center gap-0.5">
                  {currency}
                  <button
                    type="button"
                    onClick={() => onRemoveCurrency(currency)}
                    aria-label={`Quitar los límites en ${currency}`}
                    className="-mr-2 inline-flex size-8 items-center justify-center rounded-full text-smoke transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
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
          </tr>
        </thead>
        <tbody>
          {configured.length === 0 && (
            <tr>
              <td className={`${CELL_CLASS} text-slate`}>
                Ninguna moneda tiene límites todavía, así que todos los pagos se
                bloquean. Agrega una moneda para empezar.
              </td>
            </tr>
          )}
          {configured.length > 0 &&
            LIMIT_FIELDS.map((field) => (
              <tr key={field.key}>
                <th
                  scope="row"
                  className={`${CELL_CLASS} min-w-56 text-left font-normal`}
                >
                  <span className="block font-medium text-inkstone">
                    {field.label}
                  </span>
                  <span className="mt-0.5 block text-[13px] text-slate leading-5">
                    {field.meaning}
                  </span>
                </th>
                {configured.map((currency) => (
                  <td
                    key={currency}
                    className={`${CELL_BASE_CLASS} pl-4 text-right`}
                  >
                    <input
                      inputMode="decimal"
                      aria-label={`${field.label}, ${currency}`}
                      value={limits[currency]?.[field.key] ?? ""}
                      placeholder={
                        OPTIONAL_LIMIT_FIELDS.includes(field.key)
                          ? "Sin límite"
                          : undefined
                      }
                      onChange={(event) =>
                        onLimitChange(currency, field.key, event.target.value)
                      }
                      className={AMOUNT_INPUT_CLASS}
                    />
                  </td>
                ))}
              </tr>
            ))}
        </tbody>
      </table>
      {unconfigured.length > 0 && (
        <label className="mt-2 inline-flex">
          <span className="sr-only">Agregar límites para otra moneda</span>
          <select
            value=""
            onChange={(event) => {
              if (event.target.value) {
                onAddCurrency(event.target.value as Currency);
              }
            }}
            className={`${FIELD_CLASS} cursor-pointer pr-8`}
          >
            <option value="" disabled>
              Agregar una moneda
            </option>
            {unconfigured.map((currency) => (
              <option key={currency} value={currency}>
                {currency}
              </option>
            ))}
          </select>
        </label>
      )}
    </RulesSection>
  );
}
