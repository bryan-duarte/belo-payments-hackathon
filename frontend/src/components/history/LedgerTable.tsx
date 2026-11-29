"use client";

import Link from "next/link";
import { Fragment, type ReactNode, useState } from "react";
import {
  eventInfo,
  inboxHref,
  recordAmount,
  TONE_DOT_CLASS,
} from "@/components/history/ledger";
import type { AuditRecord } from "@/lib/types";

// Agent summaries may carry markdown emphasis; the ledger shows plain text.
function plainSummary(summary: string): string {
  return summary.replace(/\*\*/g, "");
}

const HASH_PREVIEW_LENGTH = 8;
const SKELETON_ROWS = [0, 1, 2, 3, 4];
const COLUMN_COUNT = 6;
// The outer cells drop their side padding so the first and last columns
// share the left and right edges of the page header and filters.
const EDGE_CELLS = "first:pl-0 last:pr-0";
const HEAD_CELL_CLASS = `px-3 pb-3 text-left font-medium text-[13px] text-smoke ${EDGE_CELLS}`;
const CELL_CLASS = `px-3 py-3.5 align-top ${EDGE_CELLS}`;
const TABLE_WRAPPER_CLASS = "overflow-x-auto";
const TABLE_CLASS = "w-full min-w-[720px] table-fixed text-sm";
const PROOF_BUTTON_CLASS =
  "rounded-sm font-mono text-smoke text-xs underline-offset-2 transition-colors hover:text-inkstone hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet aria-expanded:text-inkstone aria-expanded:underline";

const dateFormatter = new Intl.DateTimeFormat("en-US", { dateStyle: "medium" });
const clockFormatter = new Intl.DateTimeFormat("en-US", { timeStyle: "short" });

function LedgerColumns() {
  return (
    <colgroup>
      <col className="w-[60px]" />
      <col className="w-[124px]" />
      <col className="w-[164px]" />
      <col />
      <col className="w-[120px]" />
      <col className="w-[96px]" />
    </colgroup>
  );
}

function LedgerHead() {
  return (
    <thead className="border-mist border-b">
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
        <th scope="col" className={`${HEAD_CELL_CLASS} text-right`}>
          Fingerprint
        </th>
      </tr>
    </thead>
  );
}

function ProofDetail({ id, record }: { id: string; record: AuditRecord }) {
  return (
    <tr id={id} className="border-mist border-b">
      <td colSpan={COLUMN_COUNT} className="pb-4">
        <div className="flex flex-col gap-3 rounded-xl bg-cloud p-4 text-xs">
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 font-mono">
            <dt className="text-smoke">Previous</dt>
            <dd className="break-all text-slate">{record.prev_hash}</dd>
            <dt className="text-smoke">This record</dt>
            <dd className="break-all text-slate">{record.hash}</dd>
          </dl>
          <pre className="max-h-80 overflow-auto rounded-xl bg-porcelain p-4 text-inkstone leading-5">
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
  const occurredAt = new Date(record.occurred_at);
  return (
    <Fragment>
      <tr className={isProofOpen ? undefined : "border-mist border-b"}>
        <td className={`${CELL_CLASS} text-smoke tabular-nums`}>
          {record.seq}
        </td>
        <td className={`${CELL_CLASS} whitespace-nowrap tabular-nums`}>
          <time dateTime={record.occurred_at} className="flex flex-col">
            <span className="text-inkstone">
              {dateFormatter.format(occurredAt)}
            </span>
            <span className="text-[13px] text-smoke">
              {clockFormatter.format(occurredAt)}
            </span>
          </time>
        </td>
        <td className={CELL_CLASS}>
          <span className="inline-flex items-center gap-2 text-graphite">
            <span
              aria-hidden
              className={`size-2 shrink-0 rounded-full ${TONE_DOT_CLASS[event.tone]}`}
            />
            <span className="truncate">{event.label}</span>
          </span>
        </td>
        <td className={`${CELL_CLASS} text-inkstone`}>
          <p
            className="line-clamp-2 break-words"
            title={plainSummary(record.summary)}
          >
            {plainSummary(record.summary)}
          </p>
          {href && (
            <Link
              href={href}
              className="mt-1 inline-block text-[13px] text-slate underline-offset-2 hover:text-inkstone hover:underline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet"
            >
              Open in inbox
            </Link>
          )}
        </td>
        <td
          className={`${CELL_CLASS} whitespace-nowrap text-right font-medium text-inkstone tabular-nums`}
        >
          {amount ?? <span className="font-normal text-ash">-</span>}
        </td>
        <td className={`${CELL_CLASS} text-right`}>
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

const SKELETON_WIDTHS = ["w-8", "w-20", "w-24", "w-3/4", "w-14", "w-16"];

export function LedgerSkeleton() {
  return (
    <div className={TABLE_WRAPPER_CLASS}>
      <table className={TABLE_CLASS} aria-busy="true">
        <LedgerColumns />
        <LedgerHead />
        <tbody>
          {SKELETON_ROWS.map((row) => (
            <tr key={row} className="border-mist border-b">
              {SKELETON_WIDTHS.map((width, index) => (
                <td key={width} className={CELL_CLASS}>
                  <span
                    className={`block h-4 animate-pulse rounded bg-cloud ${width} ${index >= 4 ? "ml-auto" : ""}`}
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
    <div className="flex flex-col gap-4">
      <div className={TABLE_WRAPPER_CLASS}>
        <table className={TABLE_CLASS}>
          <LedgerColumns />
          <LedgerHead />
          <tbody>
            {records.map((record) => (
              <LedgerRow key={record.seq} record={record} />
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex flex-wrap justify-between gap-x-6 gap-y-1 text-[13px] text-slate">
        {footer}
      </div>
    </div>
  );
}
