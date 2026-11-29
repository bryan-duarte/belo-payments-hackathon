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
    `${counts.running} working`,
    `${counts.needs_you} waiting`,
    `${counts.suggestions} ${counts.suggestions === 1 ? "idea" : "ideas"}`,
  ];
  const usd = balances?.find((balance) => balance.currency === "USD");
  const others = (balances ?? []).filter((balance) => balance !== usd);
  for (const balance of usd ? [usd, ...others] : others) {
    parts.push(`${formatAmount(balance.available)} ${balance.currency}`);
  }
  if (balances && balances.length > 0) {
    parts[parts.length - 1] += " available";
  }
  return (
    <span className="text-slate text-sm tabular-nums">{parts.join(" · ")}</span>
  );
}
