"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ChainBadge } from "@/components/history/ChainBadge";
import { LedgerSkeleton, LedgerTable } from "@/components/history/LedgerTable";
import {
  FILTERS,
  type LedgerFilter,
  ledgerCsv,
  matchesFilter,
} from "@/components/history/ledger";
import { api } from "@/lib/api";
import type { AuditRecord, ChainVerification } from "@/lib/types";

const FILTER_CHIP_CLASS =
  "inline-flex min-h-10 items-center gap-1.5 rounded-full border border-mist px-4 text-sm text-inkstone transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet aria-pressed:border-violet aria-pressed:bg-violet-soft";
const CSV_FILE_NAME = "history.csv";

function downloadCsv(records: AuditRecord[]) {
  const blob = new Blob([ledgerCsv(records)], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = CSV_FILE_NAME;
  link.click();
  URL.revokeObjectURL(url);
}

function chainNote(verification: ChainVerification | null): string {
  if (verification === null) return "";
  if (!verification.is_intact) {
    return `The chain breaks at record #${verification.first_broken_seq}`;
  }
  return "Every fingerprint matches the record before it";
}

function EmptyLedger() {
  return (
    <div className="flex flex-col items-start gap-3 rounded-2xl border border-mist p-6">
      <h2 className="font-bold text-inkstone">Nothing recorded yet</h2>
      <p className={PAGE_SUBHEADING_CLASS}>
        Every run, payment decision and rules change is copied here. Start a run
        from the inbox to see the first record.
      </p>
      <Link href="/inbox" className={PRIMARY_BUTTON_CLASS}>
        Go to inbox
      </Link>
    </div>
  );
}

export default function HistoryPage() {
  const [records, setRecords] = useState<AuditRecord[] | null>(null);
  const [verification, setVerification] = useState<ChainVerification | null>(
    null,
  );
  const [isChecking, setIsChecking] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [filter, setFilter] = useState<LedgerFilter>("all");
  const [query, setQuery] = useState("");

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

  const allRecords = records ?? [];
  const needle = query.trim().toLowerCase();
  const visibleRecords = allRecords.filter(
    (record) =>
      matchesFilter(record, filter) &&
      (needle === "" || record.summary.toLowerCase().includes(needle)),
  );

  function clearFilters() {
    setFilter("all");
    setQuery("");
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex max-w-xl flex-col gap-2">
          <h1 className={PAGE_HEADING_CLASS}>History</h1>
          <p className={PAGE_SUBHEADING_CLASS}>
            A ledger of every run, payment decision and rules change, kept in a
            separate audit database. Records can only be added, and each one
            carries the fingerprint of the one before it.
          </p>
        </div>
        <div className="flex flex-col gap-2 sm:items-end">
          <ChainBadge verification={verification} isChecking={isChecking} />
          <button
            type="button"
            onClick={refresh}
            disabled={isChecking}
            className="w-fit text-slate text-xs underline underline-offset-2 hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40"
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
      {records !== null && records.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {FILTERS.map((option) => (
            <button
              key={option.id}
              type="button"
              aria-pressed={filter === option.id}
              onClick={() => setFilter(option.id)}
              className={FILTER_CHIP_CLASS}
            >
              {option.label}
              <span className="text-smoke tabular-nums">
                {
                  allRecords.filter((record) =>
                    matchesFilter(record, option.id),
                  ).length
                }
              </span>
            </button>
          ))}
          <label className="ml-auto w-full sm:w-52">
            <span className="sr-only">Search records</span>
            <input
              type="search"
              placeholder="Search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              className={INPUT_CLASS}
            />
          </label>
          <button
            type="button"
            onClick={() => downloadCsv(visibleRecords)}
            disabled={visibleRecords.length === 0}
            className={GHOST_BUTTON_CLASS}
          >
            Export CSV
          </button>
        </div>
      )}
      {records === null ? (
        !loadError && <LedgerSkeleton />
      ) : records.length === 0 ? (
        <EmptyLedger />
      ) : visibleRecords.length === 0 ? (
        <div className="flex flex-col items-start gap-3 rounded-2xl border border-mist p-6">
          <p className={PAGE_SUBHEADING_CLASS}>No records match this view.</p>
          <button
            type="button"
            onClick={clearFilters}
            className={GHOST_BUTTON_CLASS}
          >
            Show all records
          </button>
        </div>
      ) : (
        <LedgerTable
          records={visibleRecords}
          footer={
            <>
              <span>
                Showing {visibleRecords.length} of {records.length} records
              </span>
              <span>{chainNote(verification)}</span>
            </>
          }
        />
      )}
    </div>
  );
}
