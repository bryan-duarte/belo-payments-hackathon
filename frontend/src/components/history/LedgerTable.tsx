"use client";

import Link from "next/link";
import { Fragment, type ReactNode, useState } from "react";
import {
  eventInfo,
  inboxHref,
  recordAmount,
  TONE_CLASS,
} from "@/components/history/ledger";
import { formatTimestamp } from "@/lib/format";
import type { AuditRecord } from "@/lib/types";

const HASH_PREVIEW_LENGTH = 8;
const SKELETON_ROWS = [0, 1, 2, 3, 4];
const COLUMN_COUNT = 6;
const HEAD_CELL_CLASS =
  "px-4 py-3 text-left font-medium text-smoke text-[13px]";
const CELL_CLASS = "px-4 py-3 align-top";
const PROOF_BUTTON_CLASS =
  "inline-flex min-h-8 items-center gap-1.5 rounded-full px-2 font-mono text-smoke text-xs transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet aria-expanded:bg-cloud aria-expanded:text-inkstone";

function LedgerHead() {
  return (
    <thead className="border-mist border-b bg-cloud">
      <tr>
        <th scope="col" className={HEAD_CELL_CLASS}>
          #
        </th>
        <th scope="col" className={HEAD_CELL_CLASS}>
          When
        </th>
        <th scope="col" className={HEAD_CELL_CLASS}>
          Event
        </th>
        <th scope="col" className={HEAD_CELL_CLASS}>
          What happened
        </th>
        <th scope="col" className={`${HEAD_CELL_CLASS} text-right`}>
          Amount
        </th>
        <th scope="col" className={HEAD_CELL_CLASS}>
          Fingerprint
        </th>
      </tr>
    </thead>
  );
}

function ProofDetail({ id, record }: { id: string; record: AuditRecord }) {
  return (
    <tr id={id} className="border-mist border-b bg-cloud">
      <td colSpan={COLUMN_COUNT} className="px-4 py-3">
        <div className="flex flex-col gap-2 text-xs">
          <p className="break-all font-mono text-slate">
            Previous {record.prev_hash}
            <br />
            This record {record.hash}
          </p>
          <pre className="max-h-80 overflow-auto rounded-xl border border-mist bg-porcelain p-3 text-inkstone">
            {JSON.stringify(
              { payload: record.payload, evidence: record.evidence },
              null,
              2,
            )}
          </pre>
        </div>
      </td>
    </tr>
  );
}

function LedgerRow({ record }: { record: AuditRecord }) {
  const [isProofOpen, setIsProofOpen] = useState(false);
  const event = eventInfo(record.event_type);
  const amount = recordAmount(record);
  const href = inboxHref(record);
  const proofId = `proof-${record.seq}`;
  return (
    <Fragment>
      <tr className="border-mist border-b transition-colors hover:bg-cloud">
        <td className={`${CELL_CLASS} text-smoke tabular-nums`}>
          #{record.seq}
        </td>
        <td className={`${CELL_CLASS} whitespace-nowrap tabular-nums`}>
          {formatTimestamp(record.occurred_at)}
        </td>
        <td className={CELL_CLASS}>
          <span
            className={`inline-flex whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium text-xs ${TONE_CLASS[event.tone]}`}
          >
            {event.label}
          </span>
        </td>
        <td className={`${CELL_CLASS} min-w-64 text-inkstone`}>
          <p className="line-clamp-2" title={record.summary}>
            {record.summary}
          </p>
          {href && (
            <Link
              href={href}
              className="whitespace-nowrap text-slate text-xs underline underline-offset-2 hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet"
            >
              Open in inbox
            </Link>
          )}
        </td>
        <td
          className={`${CELL_CLASS} whitespace-nowrap text-right font-bold tabular-nums`}
        >
          {amount ?? <span className="font-normal text-smoke">-</span>}
        </td>
        <td className={CELL_CLASS}>
          <button
            type="button"
            aria-expanded={isProofOpen}
            aria-controls={proofId}
            aria-label={`Show the chain proof for record ${record.seq}`}
            onClick={() => setIsProofOpen((open) => !open)}
            className={PROOF_BUTTON_CLASS}
          >
            {record.hash.slice(0, HASH_PREVIEW_LENGTH)}
          </button>
        </td>
      </tr>
      {isProofOpen && <ProofDetail id={proofId} record={record} />}
    </Fragment>
  );
}

export function LedgerSkeleton() {
  return (
    <div className="overflow-x-auto rounded-2xl border border-mist">
      <table className="w-full min-w-[760px] text-sm" aria-busy="true">
        <LedgerHead />
        <tbody>
          {SKELETON_ROWS.map((row) => (
            <tr key={row} className="border-mist border-b last:border-b-0">
              {[8, 24, 20, 64, 16, 14].map((width) => (
                <td key={width} className={CELL_CLASS}>
                  <span
                    className="block h-4 animate-pulse rounded bg-cloud"
                    style={{ width: `${width * 4}px` }}
                  />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function LedgerTable({
  records,
  footer,
}: {
  records: AuditRecord[];
  footer: ReactNode;
}) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-mist">
      <table className="w-full min-w-[760px] text-sm">
        <LedgerHead />
        <tbody>
          {records.map((record) => (
            <LedgerRow key={record.seq} record={record} />
          ))}
        </tbody>
      </table>
      <div className="flex flex-wrap justify-between gap-2 px-4 py-3 text-slate text-xs">
        {footer}
      </div>
    </div>
  );
}
