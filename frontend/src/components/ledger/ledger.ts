import { formatAmount } from "@/lib/format";
import type {
  LedgerTransaction,
  StatementIntake,
  StatementStatus,
  TransactionSource,
} from "@/lib/ledgerTypes";
import type { Money } from "@/lib/types";

export const SOURCE_LABEL: Record<TransactionSource, string> = {
  statement: "Cartola",
  belo: "Belo",
};

export const INTAKE_LABEL: Record<StatementIntake, string> = {
  gmail: "Desde Gmail",
  upload: "Subida por ti",
  whatsapp: "Desde WhatsApp",
};

export const STATUS_LABEL: Record<StatementStatus, string> = {
  found: "Encontrada",
  downloaded: "Descargada",
  needs_password: "Falta la clave",
  parsed: "Leyendo",
  extracted: "Leída",
  flagged: "Retenida",
  failed: "Con error",
};

const MONTHS = [
  "ene",
  "feb",
  "mar",
  "abr",
  "may",
  "jun",
  "jul",
  "ago",
  "sept",
  "oct",
  "nov",
  "dic",
];

// Dates arrive as "YYYY-MM-DD" with no time zone; read them as calendar days, not instants.
function dateParts(isoDate: string): [number, number, number] {
  const [year, month, day] = isoDate.slice(0, 10).split("-").map(Number);
  return [year, month, day];
}

export function formatDay(isoDate: string): string {
  const [year, month, day] = dateParts(isoDate);
  return `${day} ${MONTHS[month - 1]} ${year}`;
}

export function formatMonth(isoDate: string): string {
  const [year, month] = dateParts(isoDate);
  const name = MONTHS[month - 1];
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} ${year}`;
}

export function signedAmount(row: LedgerTransaction): string {
  const sign = row.direction === "credit" ? "+" : "-";
  return `${sign}$ ${formatAmount(row.amount.amount, row.amount.currency)}`;
}

export function moneyText(money: Money): string {
  return `$ ${formatAmount(money.amount, money.currency)} ${money.currency}`;
}

export function cardText(cardLast4: string | null): string | null {
  return cardLast4 ? `Tarjeta ·· ${cardLast4}` : null;
}

export function bankName(slug: string, names: Record<string, string>): string {
  return names[slug] ?? slug.toUpperCase();
}

// Where a row came from, in words: "BCI · Tarjeta ·· 4349" or "Cuenta Belo".
export function originDetail(
  row: LedgerTransaction,
  names: Record<string, string>,
): string {
  if (row.source === "belo") return "Cuenta Belo";
  const card = cardText(row.card_last4);
  const bank = bankName(row.bank_slug, names);
  return card ? `${bank} · ${card}` : bank;
}
