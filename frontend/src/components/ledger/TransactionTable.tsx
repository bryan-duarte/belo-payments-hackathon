"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import {
  formatDay,
  originDetail,
  SOURCE_LABEL,
  signedAmount,
} from "@/components/ledger/ledger";
import type { LedgerTransaction } from "@/lib/ledgerTypes";
import { withFrom } from "@/lib/navigation";

// The outer cells drop their side padding so the first and last columns
// share the left and right edges of the page header and filters.
const EDGE_CELLS = "first:pl-0 last:pr-0";
const HEAD_CELL_CLASS = `px-3 pb-3 text-left font-medium text-[13px] text-smoke ${EDGE_CELLS}`;
const CELL_CLASS = `px-3 py-3 align-top ${EDGE_CELLS}`;
const TABLE_CLASS = "w-full min-w-[640px] table-fixed text-sm";
const SOURCE_PILL_CLASS =
  "inline-flex h-6 items-center rounded-full bg-cloud px-2.5 font-medium text-[12px] text-graphite";
const LINK_CLASS =
  "text-[13px] text-slate underline-offset-2 hover:text-inkstone hover:underline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet";
const SKELETON_ROWS = [0, 1, 2, 3, 4, 5];

function Columns({ showOrigin }: { showOrigin: boolean }) {
  return (
    <colgroup>
      <col className="w-[112px]" />
      <col />
      {showOrigin && <col className="w-[200px]" />}
      <col className="w-[136px]" />
    </colgroup>
  );
}

function Head({ showOrigin }: { showOrigin: boolean }) {
  return (
    <thead className="border-mist border-b">
      <tr>
        <th scope="col" className={HEAD_CELL_CLASS}>
          Fecha
        </th>
        <th scope="col" className={HEAD_CELL_CLASS}>
          Descripción
        </th>
        {showOrigin && (
          <th scope="col" className={HEAD_CELL_CLASS}>
            Origen
          </th>
        )}
        <th scope="col" className={`${HEAD_CELL_CLASS} text-right`}>
          Monto
        </th>
      </tr>
    </thead>
  );
}

function Row({
  row,
  bankNames,
  showOrigin,
}: {
  row: LedgerTransaction;
  bankNames: Record<string, string>;
  showOrigin: boolean;
}) {
  const isCredit = row.direction === "credit";
  return (
    <tr className="border-mist border-b">
      <td
        className={`${CELL_CLASS} whitespace-nowrap text-graphite tabular-nums`}
      >
        <time dateTime={row.posted_at}>{formatDay(row.posted_at)}</time>
      </td>
      <td className={CELL_CLASS}>
        <p className="break-words text-inkstone" title={row.description}>
          {row.description}
        </p>
        {row.installment && (
          <p className="mt-0.5 text-[13px] text-smoke">
            Cuota {row.installment}
          </p>
        )}
      </td>
      {showOrigin && (
        <td className={CELL_CLASS}>
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <span className={SOURCE_PILL_CLASS}>
              {SOURCE_LABEL[row.source]}
            </span>
            {row.statement_id ? (
              <Link
                href={withFrom(
                  `/statements?id=${row.statement_id}`,
                  "/transactions",
                )}
                className={LINK_CLASS}
                title="Ver el extracto de este movimiento"
              >
                {originDetail(row, bankNames)}
              </Link>
            ) : (
              <span className="text-[13px] text-slate">
                {originDetail(row, bankNames)}
              </span>
            )}
          </div>
        </td>
      )}
      <td
        className={`${CELL_CLASS} whitespace-nowrap text-right font-medium tabular-nums ${isCredit ? "text-graphite" : "text-inkstone"}`}
      >
        {signedAmount(row)}
        <span className="ml-1 font-normal text-[12px] text-smoke">
          {row.amount.currency}
        </span>
        <span className="sr-only">{isCredit ? " abono" : " cargo"}</span>
      </td>
    </tr>
  );
}

export function TransactionSkeleton({
  showOrigin = true,
}: {
  showOrigin?: boolean;
}) {
  return (
    <div className="overflow-x-auto">
      <table className={TABLE_CLASS} aria-busy="true">
        <Columns showOrigin={showOrigin} />
        <Head showOrigin={showOrigin} />
        <tbody>
          {SKELETON_ROWS.map((row) => (
            <tr key={row} className="border-mist border-b">
              <td className={CELL_CLASS}>
                <span className="block h-4 w-20 animate-pulse rounded bg-cloud" />
              </td>
              <td className={CELL_CLASS}>
                <span className="block h-4 w-3/4 animate-pulse rounded bg-cloud" />
              </td>
              {showOrigin && (
                <td className={CELL_CLASS}>
                  <span className="block h-4 w-24 animate-pulse rounded bg-cloud" />
                </td>
              )}
              <td className={CELL_CLASS}>
                <span className="ml-auto block h-4 w-20 animate-pulse rounded bg-cloud" />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function TransactionTable({
  rows,
  bankNames,
  showOrigin = true,
  footer,
}: {
  rows: LedgerTransaction[];
  bankNames: Record<string, string>;
  showOrigin?: boolean;
  footer?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4">
      <div className="overflow-x-auto">
        <table className={TABLE_CLASS}>
          <caption className="sr-only">Movimientos</caption>
          <Columns showOrigin={showOrigin} />
          <Head showOrigin={showOrigin} />
          <tbody>
            {rows.map((row) => (
              <Row
                key={row.id}
                row={row}
                bankNames={bankNames}
                showOrigin={showOrigin}
              />
            ))}
          </tbody>
        </table>
      </div>
      {footer && (
        <div className="flex flex-wrap items-center justify-between gap-2 text-[13px] text-smoke">
          {footer}
        </div>
      )}
    </div>
  );
}
