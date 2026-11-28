"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
} from "@/components/console/styles";
import { ChainBadge } from "@/components/history/ChainBadge";
import { api } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import type { AuditRecord, ChainVerification } from "@/lib/types";

const HASH_PREVIEW_LENGTH = 10;
const SKELETON_ROWS = [0, 1, 2];

const EVENT_LABELS: Record<string, string> = {
  "run.started": "Run started",
  "run.completed": "Run completed",
  "run.failed": "Run failed",
  "operation.pending_approval": "Waiting for approval",
  "operation.executed": "Payment made",
  "operation.blocked": "Payment blocked",
  "operation.rejected": "Payment rejected",
  "suggestion.created": "Suggestion",
  "policy.updated": "Rules updated",
};

function RecordRow({ record }: { record: AuditRecord }) {
  const label = EVENT_LABELS[record.event_type] ?? record.event_type;
  return (
    <li>
      <details className="group px-4 py-3">
        <summary className="flex cursor-pointer list-none items-start justify-between gap-4 focus-visible:outline-2 focus-visible:outline-ink">
          <div className="flex min-w-0 flex-col gap-0.5">
            <span className="font-medium text-sm">{label}</span>
            <span className="text-muted text-xs">{record.summary}</span>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-0.5 text-muted text-xs">
            <span>#{record.seq}</span>
            <span>{formatTimestamp(record.occurred_at)}</span>
          </div>
        </summary>
        <div className="mt-3 flex flex-col gap-2 text-xs">
          <p className="font-mono text-muted">
            prev {record.prev_hash.slice(0, HASH_PREVIEW_LENGTH)} → hash{" "}
            {record.hash.slice(0, HASH_PREVIEW_LENGTH)}
          </p>
          <pre className="max-h-80 overflow-auto rounded-lg bg-sunken p-3">
            {JSON.stringify(
              { payload: record.payload, evidence: record.evidence },
              null,
              2,
            )}
          </pre>
        </div>
      </details>
    </li>
  );
}

function RecordList({ records }: { records: AuditRecord[] | null }) {
  if (records === null) {
    return (
      <ul className="flex flex-col gap-2" aria-busy="true">
        {SKELETON_ROWS.map((row) => (
          <li key={row} className="h-16 animate-pulse rounded-lg bg-sunken" />
        ))}
      </ul>
    );
  }
  if (records.length === 0) {
    return (
      <p className="text-muted text-sm">
        Nothing recorded yet. Every run, payment decision and rules change is
        copied here.
      </p>
    );
  }
  return (
    <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
      {records.map((record) => (
        <RecordRow key={record.seq} record={record} />
      ))}
    </ul>
  );
}

export default function HistoryPage() {
  const [records, setRecords] = useState<AuditRecord[] | null>(null);
  const [verification, setVerification] = useState<ChainVerification | null>(
    null,
  );
  const [isChecking, setIsChecking] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const refresh = useCallback(() => {
    setIsChecking(true);
    setLoadError(null);
    Promise.all([api.auditRecords(), api.verifyAudit()])
      .then(([auditRecords, chainVerification]) => {
        setRecords(auditRecords);
        setVerification(chainVerification);
      })
      .catch(() => setLoadError("Could not load the agent history."))
      .finally(() => setIsChecking(false));
  }, []);

  useEffect(() => refresh(), [refresh]);

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-3">
        <h1 className={PAGE_HEADING_CLASS}>History</h1>
        <p className="text-muted text-sm">
          A tamper-evident copy of everything the agent did, kept in a separate
          audit database. Records can only be added, and each one carries the
          hash of the one before it.
        </p>
        <div className="flex flex-wrap items-center gap-4">
          <ChainBadge verification={verification} isChecking={isChecking} />
          <button
            type="button"
            onClick={refresh}
            disabled={isChecking}
            className={GHOST_BUTTON_CLASS}
          >
            Verify again
          </button>
        </div>
      </div>
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      <RecordList records={records} />
    </div>
  );
}
