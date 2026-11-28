import { formatAmount } from "@/lib/format";
import type { AccountBalance, InboxCounts } from "@/lib/types";

function Metric({
  label,
  value,
  caption,
}: {
  label: string;
  value: string;
  caption: string;
}) {
  return (
    <div className="flex min-w-0 flex-col gap-1 px-5 py-4">
      <dt className="font-medium text-muted text-xs uppercase tracking-wide">
        {label}
      </dt>
      <dd className="font-serif text-[32px] leading-none tabular-nums">
        {value}
      </dd>
      <dd className="text-muted text-xs">{caption}</dd>
    </div>
  );
}

export function InboxMetrics({
  counts,
  balances,
}: {
  counts: InboxCounts | null;
  balances: AccountBalance[] | null;
}) {
  const usd = balances?.find((balance) => balance.currency === "USD");
  const others = (balances ?? []).filter((balance) => balance !== usd);
  return (
    <dl className="grid grid-cols-2 divide-line border-line border-b lg:grid-cols-4 lg:divide-x">
      <Metric
        label="Waiting for you"
        value={counts ? String(counts.needs_you) : "–"}
        caption="Payments the rules sent to you"
      />
      <Metric
        label="Agents working"
        value={counts ? String(counts.running) : "–"}
        caption="You can stop or steer them"
      />
      <Metric
        label="Suggestions"
        value={counts ? String(counts.suggestions) : "–"}
        caption="Ideas the agent found for you"
      />
      <Metric
        label="USD available"
        value={usd ? formatAmount(usd.available) : "–"}
        caption={
          others.length > 0
            ? others
                .map(
                  (balance) =>
                    `${balance.currency} ${formatAmount(balance.available)}`,
                )
                .join(" · ")
            : "Simulated Belo bank"
        }
      />
    </dl>
  );
}
