// Mirrors backend/contracts/onboarding.py and backend/contracts/gmail.py.

import type { SenderPasswordHint } from "@/lib/ledgerTypes";

export type OnboardingStep =
  | "welcome"
  | "connect_gmail"
  | "banks"
  | "discover"
  | "passwords"
  | "analyze"
  | "plan"
  | "whatsapp"
  | "done";

export type OnboardingStatus = "in_progress" | "completed";

export type GmailConnectForm = { kind: "gmail_connect" };
export type BankChoice = { label: string; value: string };
export type BankCountry = {
  code: string;
  name: string;
  banks: BankChoice[];
  digital: BankChoice[];
};
export type BankSelectForm = {
  kind: "bank_select";
  options: string[];
  allow_other: boolean;
  allow_upload: boolean;
  // Absent on forms stored before the country step existed.
  countries?: BankCountry[];
  default_countries?: string[];
  max_banks?: number;
};
export type PasswordForm = {
  kind: "password";
  bank_slug: string;
  bank_name: string;
  hint: string | null;
  expected_format: string | null;
  allow_skip: boolean;
  hints?: SenderPasswordHint[];
};
export type UploadForm = {
  kind: "upload";
  bank_options: string[];
  countries?: BankCountry[];
  max_banks?: number;
  max_files?: number;
};
export type UploadOptions = {
  countries: BankCountry[];
  default_countries: string[];
  max_banks: number;
  max_files: number;
};
export type WhatsAppForm = {
  kind: "whatsapp_phone";
  sandbox_number: string;
  optional: boolean;
};
export type RetryForm = { kind: "retry" };

export type FormSpec =
  | GmailConnectForm
  | BankSelectForm
  | PasswordForm
  | UploadForm
  | WhatsAppForm
  | RetryForm;

export type FormAnswer =
  | { kind: "gmail_connect"; connected: boolean }
  | { kind: "bank_select"; banks: string[] }
  | { kind: "password"; password: string | null; skip: boolean }
  | { kind: "whatsapp_phone"; phone: string | null; skip: boolean }
  | { kind: "retry" };

export type OnboardingMessage = {
  seq: number;
  role: "agent" | "user" | "system";
  kind: "text" | "form" | "progress" | "summary";
  text: string | null;
  form_id: string | null;
  form: FormSpec | null;
  answered: boolean;
  data: Record<string, unknown> | null;
  created_at: string;
};

export type OnboardingView = {
  step: OnboardingStep;
  status: OnboardingStatus;
  messages: OnboardingMessage[];
};

export type GmailConnectionStatus =
  | "initiated"
  | "active"
  | "failed"
  | "expired"
  | "disconnected";

export type GmailConnectionState = {
  status: GmailConnectionStatus;
  email_address: string | null;
  connected_at: string | null;
};

export type GmailConnectStart = { redirect_url: string };
