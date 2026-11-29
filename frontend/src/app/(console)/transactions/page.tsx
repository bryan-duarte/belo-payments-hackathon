"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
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
import { LedgerSummary } from "@/components/ledger/LedgerSummary";
import {
  TransactionSkeleton,
  TransactionTable,
} from "@/components/ledger/TransactionTable";
import { api } from "@/lib/api";
import type {
  TransactionDirection,
  TransactionSearch,
  TransactionSource,
} from "@/lib/ledgerTypes";

const FILTER_CHIP_CLASS =
  "inline-flex min-h-10 items-center gap-2 rounded-full px-4 text-sm text-slate transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet aria-pressed:bg-violet-soft aria-pressed:font-medium aria-pressed:text-inkstone";
const SEARCH_DELAY_MS = 300;
const PAGE_SIZE = 1000;

const SOURCE_FILTERS: { id: TransactionSource | "all"; label: string }[] = [
  { id: "all", label: "Todos" },
  { id: "statement", label: "Cartolas" },
  { id: "belo", label: "Belo" },
];
const DIRECTION_FILTERS: { id: TransactionDirection | "all"; label: string }[] =
  [
    { id: "all", label: "Cargos y abonos" },
    { id: "debit", label: "Cargos" },
    { id: "credit", label: "Abonos" },
  ];

function EmptyLedger() {
  return (
    <div className={`${CARD_CLASS} flex flex-col items-start gap-4`}>
      <div className="flex max-w-[60ch] flex-col gap-1">
        <h2 className={SECTION_HEADING_CLASS}>Aún no hay movimientos</h2>
        <p className="text-slate text-sm">
          Los movimientos llegan cuando entregas tus cartolas (por Gmail, al
          subirlas o por WhatsApp) y cuando conectas tu cuenta Belo.
        </p>
      </div>
      <Link href="/onboarding" className={PRIMARY_BUTTON_CLASS}>
        Entregar cartolas
      </Link>
    </div>
  );
}

export default function TransactionsPage() {
  const [search, setSearch] = useState<TransactionSearch | null>(null);
  const [overall, setOverall] = useState<TransactionSearch | null>(null);
  const [bankNames, setBankNames] = useState<Record<string, string>>({});
  const [loadError, setLoadError] = useState<string | null>(null);
  const [source, setSource] = useState<TransactionSource | "all">("all");
  const [direction, setDirection] = useState<TransactionDirection | "all">(
    "all",
  );
  const [text, setText] = useState("");
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    api
      .banks()
      .then((banks) =>
        setBankNames(
          Object.fromEntries(
            banks.map((bank) => [bank.slug, bank.display_name]),
          ),
        ),
      )
      .catch(() => setBankNames({}));
    api
      .transactions({ limit: 1 })
      .then(setOverall)
      .catch(() => setOverall(null));
  }, []);

  useEffect(() => {
    setIsLoading(true);
    const timer = window.setTimeout(() => {
      api
        .transactions({
          text: text.trim() || undefined,
          source: source === "all" ? undefined : source,
          direction: direction === "all" ? undefined : direction,
          limit: PAGE_SIZE,
        })
        .then((found) => {
          setSearch(found);
          setLoadError(null);
        })
        .catch(() => setLoadError("No pudimos cargar tus movimientos."))
        .finally(() => setIsLoading(false));
    }, SEARCH_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [text, source, direction]);

  const sourceCounts = useMemo(() => {
    const counts: Record<string, number> = { all: overall?.matched_count ?? 0 };
    for (const item of overall?.sources ?? []) counts[item.source] = item.count;
    return counts;
  }, [overall]);

  const isFiltered = source !== "all" || direction !== "all" || text !== "";
  const hasNothing = overall !== null && overall.matched_count === 0;

  function clearFilters() {
    setSource("all");
    setDirection("all");
    setText("");
  }

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <h1 className={PAGE_HEADING_CLASS}>Movimientos</h1>
          <Link href="/statements" className={GHOST_BUTTON_CLASS}>
            Ver cartolas
          </Link>
        </div>
        <p className={`${PAGE_SUBHEADING_CLASS} max-w-[68ch]`}>
          Todo tu historial en un solo lugar: lo que leímos de tus cartolas y
          los movimientos de tu cuenta Belo. Cada movimiento muestra de dónde
          viene, y tus agentes usan este mismo historial para responderte.
        </p>
      </header>
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {hasNothing ? (
        <EmptyLedger />
      ) : (
        <div className="flex flex-col gap-6">
          {search && <LedgerSummary search={search} />}
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-2">
              {SOURCE_FILTERS.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  aria-pressed={source === option.id}
                  onClick={() => setSource(option.id)}
                  className={FILTER_CHIP_CLASS}
                >
                  {option.label}
                  <span className="text-smoke tabular-nums">
                    {sourceCounts[option.id] ?? 0}
                  </span>
                </button>
              ))}
              <label className="w-full sm:ml-auto sm:w-64">
                <span className="sr-only">Buscar movimientos</span>
                <input
                  type="search"
                  placeholder="Buscar, por ejemplo Uber"
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                  className={INPUT_CLASS}
                />
              </label>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {DIRECTION_FILTERS.map((option) => (
                <button
                  key={option.id}
                  type="button"
                  aria-pressed={direction === option.id}
                  onClick={() => setDirection(option.id)}
                  className={FILTER_CHIP_CLASS}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>
          {search === null ||
          (isLoading && search.transactions.length === 0) ? (
            !loadError && <TransactionSkeleton />
          ) : search.matched_count === 0 ? (
            <div className={`${CARD_CLASS} flex flex-col items-start gap-4`}>
              <p className="text-slate text-sm">
                Ningún movimiento coincide con esta vista.
              </p>
              {isFiltered && (
                <button
                  type="button"
                  onClick={clearFilters}
                  className={GHOST_BUTTON_CLASS}
                >
                  Ver todos los movimientos
                </button>
              )}
            </div>
          ) : (
            <TransactionTable
              rows={search.transactions}
              bankNames={bankNames}
              footer={
                <span>
                  Mostrando {search.transactions.length} de{" "}
                  {search.matched_count} movimientos
                </span>
              }
            />
          )}
        </div>
      )}
    </div>
  );
}
