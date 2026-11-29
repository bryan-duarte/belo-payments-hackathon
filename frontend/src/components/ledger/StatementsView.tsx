"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { BackButton } from "@/components/console/BackButton";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import {
  bankName,
  cardText,
  formatDay,
  formatMonth,
  INTAKE_LABEL,
  moneyText,
  STATUS_LABEL,
} from "@/components/ledger/ledger";
import {
  TransactionSkeleton,
  TransactionTable,
} from "@/components/ledger/TransactionTable";
import { api } from "@/lib/api";
import type { StatementDetail, StatementView } from "@/lib/ledgerTypes";

const ROW_LINK_CLASS =
  "grid w-full grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 py-4 text-left transition-colors hover:[&_.row-title]:text-violet focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet sm:grid-cols-[minmax(0,1fr)_160px_120px_150px]";
const STATUS_PILL_CLASS =
  "inline-flex h-6 items-center rounded-full bg-cloud px-2.5 font-medium text-[12px] text-graphite";

function statementTitle(statement: StatementView): string {
  return statement.period_end
    ? `Cartola de ${formatMonth(statement.period_end)}`
    : statement.filename;
}

function groupByBank(statements: StatementView[]): [string, StatementView[]][] {
  const groups = new Map<string, StatementView[]>();
  for (const statement of statements) {
    const group = groups.get(statement.bank_slug) ?? [];
    group.push(statement);
    groups.set(statement.bank_slug, group);
  }
  for (const group of groups.values()) {
    group.sort((a, b) =>
      (b.period_end ?? "").localeCompare(a.period_end ?? ""),
    );
  }
  return [...groups.entries()];
}

function StatementRow({ statement }: { statement: StatementView }) {
  const card = cardText(statement.card_last4);
  return (
    <li className="border-mist border-b last:border-b-0">
      <Link href={`/statements?id=${statement.id}`} className={ROW_LINK_CLASS}>
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className="row-title truncate font-medium text-inkstone transition-colors">
            {statementTitle(statement)}
          </span>
          <span className="truncate text-[13px] text-slate">
            {[card, INTAKE_LABEL[statement.source], statement.filename]
              .filter(Boolean)
              .join(" · ")}
          </span>
        </span>
        <span className="text-right text-[13px] text-slate sm:text-left">
          {statement.due_date
            ? `Paga el ${formatDay(statement.due_date)}`
            : "-"}
        </span>
        <span className="text-[13px] text-slate tabular-nums">
          {statement.transaction_count} movimientos
        </span>
        <span className="flex items-center justify-end gap-2">
          {statement.status !== "extracted" && (
            <span className={STATUS_PILL_CLASS}>
              {STATUS_LABEL[statement.status]}
            </span>
          )}
          <span className="font-medium text-inkstone tabular-nums">
            {statement.total_due ? moneyText(statement.total_due) : ""}
          </span>
        </span>
      </Link>
    </li>
  );
}

function StatementList() {
  const [statements, setStatements] = useState<StatementView[] | null>(null);
  const [bankNames, setBankNames] = useState<Record<string, string>>({});
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.statements(), api.banks()])
      .then(([found, banks]) => {
        setStatements(found);
        setBankNames(
          Object.fromEntries(
            banks.map((bank) => [bank.slug, bank.display_name]),
          ),
        );
      })
      .catch(() => setLoadError("No pudimos cargar tus cartolas."));
  }, []);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <h1 className={PAGE_HEADING_CLASS}>Cartolas</h1>
          <Link href="/transactions" className={GHOST_BUTTON_CLASS}>
            Ver todos los movimientos
          </Link>
        </div>
        <p className={`${PAGE_SUBHEADING_CLASS} max-w-[68ch]`}>
          Las cartolas que nos entregaste, por Gmail, subidas por ti o por
          WhatsApp. Son la base de tu memoria financiera: abre cualquiera para
          ver el PDF original y cada movimiento que leímos de ella.
        </p>
      </header>
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {statements === null ? (
        !loadError && (
          <div className="flex flex-col gap-3">
            {[0, 1, 2, 3].map((row) => (
              <div
                key={row}
                className="h-14 animate-pulse rounded-xl bg-cloud"
              />
            ))}
          </div>
        )
      ) : statements.length === 0 ? (
        <div className={`${CARD_CLASS} flex flex-col items-start gap-4`}>
          <div className="flex max-w-[60ch] flex-col gap-1">
            <h2 className={SECTION_HEADING_CLASS}>Aún no hay cartolas</h2>
            <p className="text-slate text-sm">
              Entrega tus cartolas en la configuración inicial, por Gmail o
              subiendo los PDF.
            </p>
          </div>
          <Link href="/onboarding" className={PRIMARY_BUTTON_CLASS}>
            Entregar cartolas
          </Link>
        </div>
      ) : (
        groupByBank(statements).map(([slug, group]) => (
          <section key={slug} className="flex flex-col gap-2">
            <h2 className={SECTION_HEADING_CLASS}>
              {bankName(slug, bankNames)}
              <span className="ml-2 font-normal font-sans text-smoke text-sm">
                {group.length} cartolas
              </span>
            </h2>
            <ul className="flex flex-col border-mist border-t">
              {group.map((statement) => (
                <StatementRow key={statement.id} statement={statement} />
              ))}
            </ul>
          </section>
        ))
      )}
    </div>
  );
}

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-1">
      <dt className="text-[13px] text-smoke">{label}</dt>
      <dd className="text-inkstone text-sm tabular-nums">{value}</dd>
    </div>
  );
}

function StatementDetailView({ statementId }: { statementId: string }) {
  const [detail, setDetail] = useState<StatementDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pdfNote, setPdfNote] = useState<string | null>(null);
  const [isOpening, setIsOpening] = useState(false);

  useEffect(() => {
    setDetail(null);
    api
      .statement(statementId)
      .then(setDetail)
      .catch(() => setLoadError("No encontramos esta cartola."));
  }, [statementId]);

  const openPdf = useCallback(() => {
    // Open the tab inside the click so the browser does not block it, then load the PDF into it.
    const tab = window.open("", "_blank");
    setIsOpening(true);
    setPdfNote(null);
    api
      .statementPdf(statementId)
      .then((pdf) => {
        if (tab) tab.location.href = pdf.url;
        else window.location.assign(pdf.url);
        if (pdf.isLocked) {
          setPdfNote(
            "Este PDF sigue protegido: pide la clave de tu banco para abrirlo.",
          );
        }
      })
      .catch(() => {
        tab?.close();
        setPdfNote("No pudimos abrir el PDF.");
      })
      .finally(() => setIsOpening(false));
  }, [statementId]);

  if (loadError) {
    return (
      <div className="flex flex-col items-start gap-4">
        <BackButton href="/statements" label="Cartolas" />
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      </div>
    );
  }
  const statement = detail?.statement;
  const debits = (detail?.transactions ?? []).filter(
    (row) => row.direction === "debit",
  ).length;
  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-3">
        <BackButton href="/statements" label="Cartolas" />
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <div className="flex min-w-0 flex-col gap-1">
            <h1 className={PAGE_HEADING_CLASS}>
              {statement ? statementTitle(statement) : "Cartola"}
            </h1>
            {detail && statement && (
              <p className={PAGE_SUBHEADING_CLASS}>
                {[
                  detail.bank_name,
                  cardText(statement.card_last4),
                  INTAKE_LABEL[statement.source],
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={openPdf}
            disabled={!detail?.has_pdf || isOpening}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isOpening ? "Abriendo…" : "Abrir PDF"}
          </button>
        </div>
        {pdfNote && <p className="text-slate text-sm">{pdfNote}</p>}
      </header>
      {detail && statement ? (
        <>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-5 rounded-2xl bg-cloud p-5 sm:grid-cols-4 sm:p-6">
            <Fact
              label="Período"
              value={
                detail.period_start && statement.period_end
                  ? `${formatDay(detail.period_start)} al ${formatDay(statement.period_end)}`
                  : statement.period_end
                    ? `Hasta el ${formatDay(statement.period_end)}`
                    : "-"
              }
            />
            <Fact
              label="Fecha de pago"
              value={statement.due_date ? formatDay(statement.due_date) : "-"}
            />
            <Fact
              label="Monto total"
              value={statement.total_due ? moneyText(statement.total_due) : "-"}
            />
            <Fact
              label="Pago mínimo"
              value={
                statement.minimum_due ? moneyText(statement.minimum_due) : "-"
              }
            />
          </dl>
          <section className="flex flex-col gap-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className={SECTION_HEADING_CLASS}>Movimientos leídos</h2>
              <p className="text-[13px] text-smoke">
                {detail.transactions.length} movimientos · {debits} cargos ·
                archivo {statement.filename}
              </p>
            </div>
            {detail.transactions.length === 0 ? (
              <p className={`${CARD_CLASS} text-slate text-sm`}>
                {statement.status === "extracted"
                  ? "Todos los movimientos de esta cartola ya estaban en otra cartola."
                  : `Esta cartola está ${STATUS_LABEL[statement.status].toLowerCase()}, así que aún no tiene movimientos.`}
              </p>
            ) : (
              <TransactionTable
                rows={detail.transactions}
                bankNames={{}}
                showOrigin={false}
              />
            )}
          </section>
        </>
      ) : (
        <TransactionSkeleton showOrigin={false} />
      )}
    </div>
  );
}

export function StatementsView() {
  const statementId = useSearchParams().get("id");
  return statementId ? (
    <StatementDetailView statementId={statementId} />
  ) : (
    <StatementList />
  );
}
