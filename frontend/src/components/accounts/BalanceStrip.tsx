import { formatAmount } from "@/lib/format";
import type { AccountBalance } from "@/lib/types";

export function BalanceStrip({
  balances,
}: {
  balances: AccountBalance[] | null;
}) {
  if (balances === null) {
    return (
      <div
        className="h-14 animate-pulse rounded-lg bg-sunken"
        aria-busy="true"
      />
    );
  }
  return (
    <dl className="flex flex-wrap gap-x-8 gap-y-2 rounded-lg border border-line px-4 py-3">
      {balances.map((balance) => (
        <div key={balance.account_id} className="flex flex-col">
          <dt className="text-muted text-xs">{balance.currency}</dt>
          <dd className="font-medium font-mono text-sm">
            {formatAmount(balance.available)}
          </dd>
        </div>
      ))}
    </dl>
  );
}
