"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { type SubmitEvent, useCallback, useEffect, useState } from "react";
import { BackTrail } from "@/components/console/BackTrail";
import { PasswordHints } from "@/components/console/PasswordHints";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PANEL_CLASS,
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
  DEFAULT_MAX_UPLOAD_BANKS,
  DEFAULT_MAX_UPLOAD_FILES,
  MultiBankUploader,
} from "@/components/ledger/MultiBankUploader";
import {
  TransactionSkeleton,
  TransactionTable,
} from "@/components/ledger/TransactionTable";
import { api } from "@/lib/api";
import type {
  BankFiles,
  BankProfile,
  SenderPasswordHint,
  StatementDetail,
  StatementStatus,
  StatementUploadReceipt,
  StatementView,
} from "@/lib/ledgerTypes";
import { useBackTarget } from "@/lib/navigation";
import type { UploadOptions } from "@/lib/onboardingTypes";

const PASSWORD_MAX_LENGTH = 128;

const ROW_LINK_CLASS =
  "grid w-full grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 py-4 text-left transition-colors hover:[&_.row-title]:text-violet focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet sm:grid-cols-[minmax(0,1fr)_160px_120px_150px]";
const STATUS_PILL_CLASS =
  "inline-flex h-6 items-center rounded-full bg-cloud px-2.5 font-medium text-[12px] text-graphite";

function statementTitle(statement: StatementView): string {
  return statement.period_end
    ? `Extracto de ${formatMonth(statement.period_end)}`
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

const POLL_INTERVAL_MS = 3000;
const WORKING_STATUSES: StatementStatus[] = ["found", "downloaded", "parsed"];

type LockedBank = {
  slug: string;
  name: string;
  hints: SenderPasswordHint[];
  count: number;
};

function lockedBanks(
  statements: StatementView[],
  banks: BankProfile[],
): LockedBank[] {
  const counts = new Map<string, number>();
  for (const statement of statements) {
    if (statement.status !== "needs_password") continue;
    counts.set(statement.bank_slug, (counts.get(statement.bank_slug) ?? 0) + 1);
  }
  return [...counts.entries()].map(([slug, count]) => {
    const bank = banks.find((profile) => profile.slug === slug);
    return {
      slug,
      name: bank?.display_name ?? slug,
      hints: bankHints(bank),
      count,
    };
  });
}

function bankHints(bank: BankProfile | undefined): SenderPasswordHint[] {
  if (!bank) return [];
  if (bank.password_hints && bank.password_hints.length > 0) {
    return bank.password_hints;
  }
  if (!bank.password_hint) return [];
  return [
    {
      sender: "",
      sender_name: null,
      rule: bank.password_hint,
      expected_format: null,
    },
  ];
}

function LockedBankRow({
  bank,
  onUnlocked,
}: {
  bank: LockedBank;
  onUnlocked: () => void;
}) {
  const [password, setPassword] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inputId = `unlock-${bank.slug}`;

  async function unlock(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!password.trim()) return;
    setIsSending(true);
    setError(null);
    try {
      await api.unlockBank(bank.slug, password);
      setPassword("");
      onUnlocked();
    } catch {
      setError(`Esa clave no abrió los PDF de ${bank.name}. Prueba otra vez.`);
    } finally {
      setIsSending(false);
    }
  }

  return (
    <li className="flex flex-col gap-3 rounded-xl bg-cloud px-4 py-3">
      <form
        onSubmit={unlock}
        className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between"
      >
        <div className="flex min-w-0 flex-col gap-0.5">
          <span className="font-medium text-inkstone text-sm">{bank.name}</span>
          <span className="text-[13px] text-slate">
            {bank.count === 1
              ? "1 extracto espera la clave"
              : `${bank.count} extractos esperan la clave`}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor={inputId} className="sr-only">
            Clave de {bank.name}
          </label>
          <input
            id={inputId}
            type="password"
            autoComplete="off"
            maxLength={PASSWORD_MAX_LENGTH}
            value={password}
            disabled={isSending}
            placeholder="Clave del PDF"
            onChange={(event) => setPassword(event.target.value)}
            className={`${INPUT_CLASS} min-w-0 flex-1 sm:w-48 sm:flex-none`}
          />
          <button
            type="submit"
            disabled={isSending || !password.trim()}
            className={`${PRIMARY_BUTTON_CLASS} shrink-0`}
          >
            {isSending ? "Abriendo..." : "Abrir"}
          </button>
        </div>
      </form>
      <PasswordHints bankName={bank.name} hints={bank.hints} compact />
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </li>
  );
}

function UploadPanel({
  banks,
  statements,
  onUploaded,
  onClose,
}: {
  banks: BankProfile[];
  statements: StatementView[];
  onUploaded: () => void;
  onClose: () => void;
}) {
  const [options, setOptions] = useState<UploadOptions | null>(null);
  const [receipt, setReceipt] = useState<StatementUploadReceipt | null>(null);
  const [uploadRound, setUploadRound] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    api
      .uploadOptions()
      .then(setOptions)
      .catch(() => setLoadError("No pudimos cargar la lista de bancos."));
  }, []);

  const uploadedSlugs = new Set(
    statements
      .filter((statement) => statement.source === "upload")
      .map((statement) => statement.bank_slug),
  );
  const uploadedBanks = banks
    .filter((bank) => uploadedSlugs.has(bank.slug))
    .map((bank) => bank.display_name);

  async function upload(rows: BankFiles[]) {
    const sent = await api.uploadStatementFiles(rows);
    setReceipt(sent);
    setUploadRound((round) => round + 1);
    onUploaded();
  }

  return (
    <section
      aria-labelledby="upload-heading"
      className={`${PANEL_CLASS} flex flex-col gap-5 p-6`}
    >
      <div className="flex flex-col gap-1">
        <h2 id="upload-heading" className={SECTION_HEADING_CLASS}>
          Subir extractos
        </h2>
        <p className="text-[13px] text-slate leading-[1.5]">
          Una fila por banco. Hasta{" "}
          {options?.max_files ?? DEFAULT_MAX_UPLOAD_FILES} PDF de hasta{" "}
          {options?.max_banks ?? DEFAULT_MAX_UPLOAD_BANKS} bancos en una subida.
          Tus extractos subidos pueden ser de hasta{" "}
          {options?.max_banks ?? DEFAULT_MAX_UPLOAD_BANKS} bancos distintos.
        </p>
      </div>
      {receipt && (
        <output className="block rounded-xl bg-cloud px-4 py-3 text-inkstone text-sm">
          Recibimos {receipt.statements.length} PDF. Los estamos leyendo y tu
          memoria financiera se actualiza al terminar.
          {receipt.rejected.length > 0 &&
            ` No pude leer: ${receipt.rejected.join(", ")}.`}
        </output>
      )}
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {options ? (
        <MultiBankUploader
          key={uploadRound}
          initialBanks={uploadedBanks}
          knownBanks={banks.map((bank) => bank.display_name)}
          countries={options.countries}
          maxBanks={options.max_banks}
          maxFiles={options.max_files}
          submitLabel="Subir extractos"
          onSubmit={upload}
          onCancel={onClose}
          cancelLabel="Cerrar"
        />
      ) : (
        !loadError && <div className="h-28 animate-pulse rounded-xl bg-cloud" />
      )}
    </section>
  );
}

function StatementList() {
  const [statements, setStatements] = useState<StatementView[] | null>(null);
  const [banks, setBanks] = useState<BankProfile[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);

  const load = useCallback(() => {
    Promise.all([api.statements(), api.banks()])
      .then(([found, profiles]) => {
        setStatements(found);
        setBanks(profiles);
        setLoadError(null);
      })
      .catch(() => setLoadError("No pudimos cargar tus extractos."));
  }, []);

  useEffect(load, [load]);

  const isWorking = (statements ?? []).some((statement) =>
    WORKING_STATUSES.includes(statement.status),
  );
  useEffect(() => {
    if (!isWorking) return;
    const timer = window.setInterval(load, POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [isWorking, load]);

  const bankNames = Object.fromEntries(
    banks.map((bank) => [bank.slug, bank.display_name]),
  );
  const locked = lockedBanks(statements ?? [], banks);

  return (
    <div className="flex flex-col gap-8">
      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <h1 className={PAGE_HEADING_CLASS}>Extractos</h1>
          <div className="flex flex-wrap items-center gap-2">
            <Link href="/transactions" className={GHOST_BUTTON_CLASS}>
              Ver todos los movimientos
            </Link>
            <button
              type="button"
              aria-expanded={isUploading}
              onClick={() => setIsUploading((open) => !open)}
              className={PRIMARY_BUTTON_CLASS}
            >
              Subir extractos
            </button>
          </div>
        </div>
        <p className={`${PAGE_SUBHEADING_CLASS} max-w-[68ch]`}>
          Los extractos que encontramos en tu Gmail. Son la base de tu memoria
          financiera: abre cualquiera para ver el PDF original y cada movimiento
          que leímos de él.
        </p>
      </header>
      {isUploading && statements !== null && (
        <UploadPanel
          banks={banks}
          statements={statements}
          onUploaded={load}
          onClose={() => setIsUploading(false)}
        />
      )}
      {locked.length > 0 && (
        <section
          aria-labelledby="locked-heading"
          className="flex flex-col gap-3"
        >
          <div className="flex flex-col gap-1">
            <h2 id="locked-heading" className={SECTION_HEADING_CLASS}>
              Extractos con clave
            </h2>
            <p className="text-[13px] text-slate">
              Escribe la clave del PDF de cada banco para leer sus movimientos.
              La guardamos cifrada para tus próximos extractos.
            </p>
          </div>
          <ul className="flex flex-col gap-2">
            {locked.map((bank) => (
              <LockedBankRow key={bank.slug} bank={bank} onUnlocked={load} />
            ))}
          </ul>
        </section>
      )}
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {statements === null
        ? !loadError && (
            <div className="flex flex-col gap-3">
              {[0, 1, 2, 3].map((row) => (
                <div
                  key={row}
                  className="h-14 animate-pulse rounded-xl bg-cloud"
                />
              ))}
            </div>
          )
        : statements.length === 0
          ? !isUploading && (
              <div className={`${CARD_CLASS} flex flex-col items-start gap-4`}>
                <div className="flex max-w-[60ch] flex-col gap-1">
                  <h2 className={SECTION_HEADING_CLASS}>
                    Aún no hay extractos
                  </h2>
                  <p className="text-slate text-sm">
                    Sube los PDF de tus bancos aquí, o entrégalos por Gmail en
                    la configuración inicial.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setIsUploading(true)}
                  className={PRIMARY_BUTTON_CLASS}
                >
                  Subir extractos
                </button>
              </div>
            )
          : groupByBank(statements).map(([slug, group]) => (
              <section key={slug} className="flex flex-col gap-2">
                <h2 className={SECTION_HEADING_CLASS}>
                  {bankName(slug, bankNames)}
                  <span className="ml-2 font-normal font-sans text-smoke text-sm">
                    {group.length === 1
                      ? "1 extracto"
                      : `${group.length} extractos`}
                  </span>
                </h2>
                <ul className="flex flex-col border-mist border-t">
                  {group.map((statement) => (
                    <StatementRow key={statement.id} statement={statement} />
                  ))}
                </ul>
              </section>
            ))}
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
  const origin = useBackTarget();
  const parentHref = origin?.href ?? "/statements";
  const parentLabel =
    origin?.section === "transactions" ? "Movimientos" : "Extractos";
  const [detail, setDetail] = useState<StatementDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [pdfNote, setPdfNote] = useState<string | null>(null);
  const [isOpening, setIsOpening] = useState(false);

  useEffect(() => {
    setDetail(null);
    api
      .statement(statementId)
      .then(setDetail)
      .catch(() => setLoadError("No encontramos este extracto."));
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
        <BackTrail
          parentHref={parentHref}
          parentLabel={parentLabel}
          current={null}
        />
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
        <BackTrail
          parentHref={parentHref}
          parentLabel={parentLabel}
          current={statement ? statementTitle(statement) : null}
        />
        <div className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3">
          <div className="flex min-w-0 flex-col gap-1">
            <h1 className={PAGE_HEADING_CLASS}>
              {statement ? statementTitle(statement) : "Extracto"}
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
                  ? "Todos los movimientos de este extracto ya estaban en otro extracto."
                  : `Este extracto está ${STATUS_LABEL[statement.status].toLowerCase()}, así que aún no tiene movimientos.`}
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
