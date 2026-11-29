import { GHOST_BUTTON_CLASS } from "@/components/console/styles";
import type { CounterpartyLimit, Currency } from "@/lib/types";
import {
  AMOUNT_INPUT_CLASS,
  CELL_CLASS,
  FIELD_CLASS,
  HEAD_CELL_CLASS,
  PlusIcon,
  RulesSection,
  TABLE_CLASS,
} from "./RulesPanel";
import { CURRENCIES } from "./rulesDraft";

const NAME_INPUT_CLASS = `${FIELD_CLASS} w-full min-w-40 max-w-72`;
const PILL_CLASS =
  "inline-flex h-6 items-center whitespace-nowrap rounded-full px-2.5 font-medium text-xs";
const LIMIT_PILL_CLASS = `${PILL_CLASS} bg-cloud text-inkstone`;
const BLOCKED_PILL_CLASS = `${PILL_CLASS} bg-inkstone text-porcelain`;
const REMOVE_BUTTON_CLASS =
  "-mr-3 inline-flex min-h-10 items-center rounded-full px-3 text-slate text-sm transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet";

function RemoveButton({
  name,
  onClick,
}: {
  name: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={name ? `Remove ${name}` : "Remove this row"}
      className={REMOVE_BUTTON_CLASS}
    >
      Remove
    </button>
  );
}

export function CounterpartyTable({
  counterpartyLimits,
  blocked,
  onLimitChange,
  onAddLimit,
  onRemoveLimit,
  onBlockedChange,
  onAddBlocked,
  onRemoveBlocked,
}: {
  counterpartyLimits: CounterpartyLimit[];
  blocked: string[];
  onLimitChange: (index: number, change: Partial<CounterpartyLimit>) => void;
  onAddLimit: () => void;
  onRemoveLimit: (index: number) => void;
  onBlockedChange: (index: number, name: string) => void;
  onAddBlocked: () => void;
  onRemoveBlocked: (index: number) => void;
}) {
  const isEmpty = counterpartyLimits.length === 0 && blocked.length === 0;

  return (
    <RulesSection
      title="Limits per counterparty"
      description="A payment above its limit waits for your approval. Blocked names are never paid."
      action={
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onAddLimit}
            className={GHOST_BUTTON_CLASS}
          >
            <PlusIcon />
            Add limit
          </button>
          <button
            type="button"
            onClick={onAddBlocked}
            className={GHOST_BUTTON_CLASS}
          >
            <PlusIcon />
            Block a name
          </button>
        </div>
      }
    >
      {isEmpty ? (
        <p className="border-mist border-y py-6 text-slate text-sm">
          No names yet. Add a limit to have payments above it wait for your
          approval, or block a name to never pay it.
        </p>
      ) : (
        <table className={TABLE_CLASS}>
          <thead>
            <tr>
              <th scope="col" className={HEAD_CELL_CLASS}>
                Name
              </th>
              <th scope="col" className={`${HEAD_CELL_CLASS} w-32`}>
                List
              </th>
              <th scope="col" className={`${HEAD_CELL_CLASS} w-64 text-right`}>
                Up to
              </th>
              <th scope="col" className={`${HEAD_CELL_CLASS} w-24`}>
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {counterpartyLimits.map((limit, index) => (
              <tr
                // biome-ignore lint/suspicious/noArrayIndexKey: rows have no id until saved
                key={`limit-${index}`}
              >
                <td className={CELL_CLASS}>
                  <input
                    aria-label="Counterparty"
                    value={limit.counterparty}
                    onChange={(event) =>
                      onLimitChange(index, { counterparty: event.target.value })
                    }
                    className={NAME_INPUT_CLASS}
                  />
                </td>
                <td className={CELL_CLASS}>
                  <span className={LIMIT_PILL_CLASS}>Allowed</span>
                </td>
                <td className={CELL_CLASS}>
                  <div className="flex justify-end gap-2">
                    <input
                      inputMode="decimal"
                      aria-label={`Up to, ${limit.counterparty || "this counterparty"}`}
                      value={limit.max_amount}
                      onChange={(event) =>
                        onLimitChange(index, { max_amount: event.target.value })
                      }
                      className={AMOUNT_INPUT_CLASS}
                    />
                    <select
                      aria-label="Currency"
                      value={limit.currency}
                      onChange={(event) =>
                        onLimitChange(index, {
                          currency: event.target.value as Currency,
                        })
                      }
                      className={`${FIELD_CLASS} w-24`}
                    >
                      {CURRENCIES.map((currency) => (
                        <option key={currency} value={currency}>
                          {currency}
                        </option>
                      ))}
                    </select>
                  </div>
                </td>
                <td className={`${CELL_CLASS} text-right`}>
                  <RemoveButton
                    name={limit.counterparty}
                    onClick={() => onRemoveLimit(index)}
                  />
                </td>
              </tr>
            ))}
            {blocked.map((name, index) => (
              <tr
                // biome-ignore lint/suspicious/noArrayIndexKey: names can repeat while typing
                key={`blocked-${index}`}
              >
                <td className={CELL_CLASS}>
                  <input
                    aria-label="Blocked counterparty"
                    value={name}
                    onChange={(event) =>
                      onBlockedChange(index, event.target.value)
                    }
                    className={NAME_INPUT_CLASS}
                  />
                </td>
                <td className={CELL_CLASS}>
                  <span className={BLOCKED_PILL_CLASS}>Blocked</span>
                </td>
                <td className={`${CELL_CLASS} text-right text-slate`}>Never</td>
                <td className={`${CELL_CLASS} text-right`}>
                  <RemoveButton
                    name={name}
                    onClick={() => onRemoveBlocked(index)}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </RulesSection>
  );
}
