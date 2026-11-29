import { formatAmount } from "@/lib/format";
import type { AccountBalance, InboxCounts } from "@/lib/types";

/** The one-line summary next to the Inbox heading: work in flight and money available. */
export function InboxMetrics({
  counts,
  balances,
}: {
  counts: InboxCounts | null;
  balances: AccountBalance[] | null;
}) {
  if (!counts) {
    return (
      <span
        aria-hidden
        className="inline-block h-4 w-64 animate-pulse rounded bg-cloud"
      />
    );
  }
  const parts = [
    `${counts.running} trabajando`,
    `${counts.needs_you} esperando`,
    `${counts.suggestions} ${counts.suggestions === 1 ? "idea" : "ideas"}`,
  ];
  const clp = balances?.find((balance) => balance.currency === "CLP");
  const others = (balances ?? []).filter((balance) => balance !== clp);
  for (const balance of clp ? [clp, ...others] : others) {
    parts.push(
      `${formatAmount(balance.available, balance.currency)} ${balance.currency}`,
    );
  }
  if (balances && balances.length > 0) {
    parts[parts.length - 1] += " disponibles";
  }
  return (
    <span className="text-slate text-sm tabular-nums">{parts.join(" · ")}</span>
  );
}
