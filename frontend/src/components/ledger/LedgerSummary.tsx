import { formatDay } from "@/components/ledger/ledger";
import { formatAmount } from "@/lib/format";
import type {
  TransactionDirection,
  TransactionSearch,
} from "@/lib/ledgerTypes";

function totalsText(
  search: TransactionSearch,
  direction: TransactionDirection,
): string[] {
  return search.totals
    .filter((total) => total.direction === direction)
    .map(
      (total) =>
        `$ ${formatAmount(total.amount, total.currency)} ${total.currency}`,
    );
}

function Stat({ label, values }: { label: string; values: string[] }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <dt className="text-[13px] text-smoke">{label}</dt>
      {values.length === 0 ? (
        <dd className="font-display font-semibold text-ash text-lg">-</dd>
      ) : (
        values.map((value) => (
          <dd
            key={value}
            className="font-display font-semibold text-inkstone text-lg tabular-nums leading-6"
          >
            {value}
          </dd>
        ))
      )}
    </div>
  );
}

export function LedgerSummary({ search }: { search: TransactionSearch }) {
  const range =
    search.first_date && search.last_date
      ? `${formatDay(search.first_date)} al ${formatDay(search.last_date)}`
      : null;
  return (
    <dl className="grid grid-cols-2 gap-x-6 gap-y-5 rounded-2xl bg-cloud p-5 sm:grid-cols-4 sm:p-6">
      <Stat
        label="Movimientos"
        values={[search.matched_count.toLocaleString("es-CL")]}
      />
      <Stat label="Cargos" values={totalsText(search, "debit")} />
      <Stat label="Abonos" values={totalsText(search, "credit")} />
      <div className="flex min-w-0 flex-col gap-1">
        <dt className="text-[13px] text-smoke">Período</dt>
        <dd className="text-graphite text-sm leading-6">{range ?? "-"}</dd>
      </div>
    </dl>
  );
}
