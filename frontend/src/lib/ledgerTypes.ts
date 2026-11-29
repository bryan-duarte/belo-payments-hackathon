import type { Currency, Money } from "@/lib/types";

export type TransactionSource = "statement" | "belo";
export type TransactionDirection = "debit" | "credit";
export type StatementStatus =
  | "found"
  | "downloaded"
  | "needs_password"
  | "parsed"
  | "extracted"
  | "flagged"
  | "failed";
export type StatementIntake = "gmail" | "upload" | "whatsapp";

export type StatementView = {
  id: string;
  bank_slug: string;
  status: StatementStatus;
  source: StatementIntake;
  filename: string;
  period_end: string | null;
  due_date: string | null;
  total_due: Money | null;
  minimum_due: Money | null;
  card_last4: string | null;
  transaction_count: number;
  error: string | null;
};

export type StatementUploadReceipt = {
  statements: StatementView[];
  rejected: string[];
};

/** The PDFs of one bank in a multi-bank upload. */
export type BankFiles = { bank: string; files: File[] };

/** What one sender of a bank says about the PDF password. Never the password itself. */
export type SenderPasswordHint = {
  sender: string;
  sender_name: string | null;
  rule: string | null;
  expected_format: string | null;
};

export type BankProfile = {
  slug: string;
  display_name: string;
  has_password: boolean;
  password_hint: string | null;
  password_hints?: SenderPasswordHint[];
};

export type LedgerTransaction = {
  id: string;
  source: TransactionSource;
  source_ref: string | null;
  statement_id: string | null;
  bank_slug: string;
  account_ref: string | null;
  card_last4: string | null;
  posted_at: string;
  description: string;
  amount: Money;
  direction: TransactionDirection;
  installment: string | null;
  category: string | null;
};

export type TransactionTotal = {
  currency: Currency;
  direction: TransactionDirection;
  amount: string;
  count: number;
};

export type TransactionSearch = {
  transactions: LedgerTransaction[];
  matched_count: number;
  first_date: string | null;
  last_date: string | null;
  totals: TransactionTotal[];
  top_descriptions: {
    description: string;
    currency: Currency;
    amount: string;
    count: number;
  }[];
  sources: { source: TransactionSource; count: number }[];
};

export type TransactionFilters = {
  text?: string;
  source?: TransactionSource;
  direction?: TransactionDirection;
  statement_id?: string;
  limit?: number;
};

export type StatementDetail = {
  statement: StatementView;
  bank_name: string;
  period_start: string | null;
  received_at: string | null;
  has_pdf: boolean;
  transactions: LedgerTransaction[];
};

export type StatementPdf = { url: string; isLocked: boolean };
