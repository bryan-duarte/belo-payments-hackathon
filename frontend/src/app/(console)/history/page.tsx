"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import { ChainBadge, ChainDetails } from "@/components/history/ChainBadge";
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
  "inline-flex min-h-10 items-center gap-2 rounded-full px-4 text-sm text-slate transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet aria-pressed:bg-violet-soft aria-pressed:font-medium aria-pressed:text-inkstone";
const CSV_FILE_NAME = "historial.csv";

function downloadCsv(records: AuditRecord[]) {
  const blob = new Blob([ledgerCsv(records)], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = CSV_FILE_NAME;
  link.click();
  URL.revokeObjectURL(url);
}

function EmptyLedger() {
  return (
    <div className={`${CARD_CLASS} flex flex-col items-start gap-4`}>
      <div className="flex max-w-[60ch] flex-col gap-1">
        <h2 className={SECTION_HEADING_CLASS}>Aún no hay nada registrado</h2>
        <p className="text-slate text-sm">
          Cada ejecución, decisión de pago y cambio de reglas se copia aquí.
          Inicia una ejecución desde la bandeja para ver el primer registro.
        </p>
      </div>
      <Link href="/inbox" className={PRIMARY_BUTTON_CLASS}>
        Ir a la bandeja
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
      .catch(() => setLoadError("No pudimos cargar el historial del agente."))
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
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <h1 className={PAGE_HEADING_CLASS}>Historial</h1>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <ChainBadge verification={verification} isChecking={isChecking} />
            <button
              type="button"
              onClick={refresh}
              disabled={isChecking}
              className={`${GHOST_BUTTON_CLASS} shrink-0 whitespace-nowrap`}
            >
              Verificar de nuevo
            </button>
          </div>
        </div>
        <p className={`${PAGE_SUBHEADING_CLASS} max-w-[68ch]`}>
          Un registro de cada ejecución, decisión de pago y cambio de reglas,
          guardado en una base de datos de auditoría separada. Solo se pueden
          agregar registros, y cada uno lleva la huella del anterior.
        </p>
      </header>
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      <div className="flex flex-col gap-4">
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
            <label className="w-full sm:ml-auto sm:w-56">
              <span className="sr-only">Buscar registros</span>
              <input
                type="search"
                placeholder="Buscar"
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
              Exportar CSV
            </button>
          </div>
        )}
        {records === null ? (
          !loadError && <LedgerSkeleton />
        ) : records.length === 0 ? (
          <EmptyLedger />
        ) : visibleRecords.length === 0 ? (
          <div className={`${CARD_CLASS} flex flex-col items-start gap-4`}>
            <p className="text-slate text-sm">
              Ningún registro coincide con esta vista.
            </p>
            <button
              type="button"
              onClick={clearFilters}
              className={GHOST_BUTTON_CLASS}
            >
              Ver todos los registros
            </button>
          </div>
        ) : (
          <LedgerTable
            records={visibleRecords}
            footer={
              <>
                <span>
                  Mostrando {visibleRecords.length} de {records.length}{" "}
                  registros
                </span>
                <ChainDetails verification={verification} />
              </>
            }
          />
        )}
      </div>
    </div>
  );
}
