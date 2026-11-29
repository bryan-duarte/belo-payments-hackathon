import type { CounterpartyLimit, Currency } from "@/lib/types";
import {
  CELL_CLASS,
  HEAD_CELL_CLASS,
  PlusIcon,
  RulesPanel,
  TABLE_CLASS,
  TABLE_INPUT_CLASS,
  TEXT_BUTTON_CLASS,
} from "./RulesPanel";
import { CURRENCIES } from "./rulesDraft";

const NAME_INPUT_CLASS = `${TABLE_INPUT_CLASS} min-w-32 text-left`;
const PILL_CLASS =
  "inline-flex h-6 items-center whitespace-nowrap rounded-full px-2.5 font-medium text-xs";
const LIMIT_PILL_CLASS = `${PILL_CLASS} bg-inkstone text-porcelain`;
const BLOCKED_PILL_CLASS = `${PILL_CLASS} border border-mist bg-cloud text-inkstone`;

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
      className={TEXT_BUTTON_CLASS}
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
    <RulesPanel
      title="Limits per counterparty"
      action={
        <div className="flex flex-wrap gap-1">
          <button
            type="button"
            onClick={onAddLimit}
            className={TEXT_BUTTON_CLASS}
          >
            <PlusIcon />
            Add limit
          </button>
          <button
            type="button"
            onClick={onAddBlocked}
            className={TEXT_BUTTON_CLASS}
          >
            <PlusIcon />
            Block a name
          </button>
        </div>
      }
    >
      <table className={TABLE_CLASS}>
        <thead>
          <tr>
            <th scope="col" className={HEAD_CELL_CLASS}>
              Name
            </th>
            <th scope="col" className={HEAD_CELL_CLASS}>
              List
            </th>
            <th scope="col" className={`${HEAD_CELL_CLASS} text-right`}>
              Up to
            </th>
            <th scope="col" className={HEAD_CELL_CLASS}>
              <span className="sr-only">Actions</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {isEmpty && (
            <tr>
              <td colSpan={4} className={`${CELL_CLASS} text-slate`}>
                No names yet. Add a limit to have payments above it wait for
                your approval, or block a name to never pay it.
              </td>
            </tr>
          )}
          {counterpartyLimits.map((limit, index) => (
            <tr
              // biome-ignore lint/suspicious/noArrayIndexKey: rows have no id until saved
              key={`limit-${index}`}
            >
              <td className={`${CELL_CLASS} py-1.5`}>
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
              <td className={`${CELL_CLASS} py-1.5`}>
                <div className="flex justify-end gap-1.5">
                  <input
                    inputMode="decimal"
                    aria-label={`Up to, ${limit.counterparty || "this counterparty"}`}
                    value={limit.max_amount}
                    onChange={(event) =>
                      onLimitChange(index, { max_amount: event.target.value })
                    }
                    className={`${TABLE_INPUT_CLASS} w-28`}
                  />
                  <select
                    aria-label="Currency"
                    value={limit.currency}
                    onChange={(event) =>
                      onLimitChange(index, {
                        currency: event.target.value as Currency,
                      })
                    }
                    className="h-9 rounded-[10px] border border-ash bg-porcelain px-2 text-inkstone text-sm focus-visible:border-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet"
                  >
                    {CURRENCIES.map((currency) => (
                      <option key={currency} value={currency}>
                        {currency}
                      </option>
                    ))}
                  </select>
                </div>
              </td>
              <td className={`${CELL_CLASS} py-1 text-right`}>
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
              <td className={`${CELL_CLASS} py-1.5`}>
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
              <td className={`${CELL_CLASS} text-right text-smoke`}>Never</td>
              <td className={`${CELL_CLASS} py-1 text-right`}>
                <RemoveButton
                  name={name}
                  onClick={() => onRemoveBlocked(index)}
                />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="border-mist border-t px-4 py-2.5 text-[13px] text-slate">
        A payment above its limit waits for your approval. Blocked names are
        never paid.
      </p>
    </RulesPanel>
  );
}
