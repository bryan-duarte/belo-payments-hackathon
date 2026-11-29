import { ApiError } from "@/lib/api";
import type { MemoryCreate, MemoryKind, MemorySource } from "@/lib/types";

export const KIND_LABELS: Record<MemoryKind, string> = {
  preference: "Preference",
  fact: "Fact",
  feedback: "Feedback",
};
export const SOURCE_LABELS: Record<MemorySource, string> = {
  run: "Learned from a run",
  approval: "Learned from an approval",
  rejection: "Learned from a rejection",
  manual: "Added by you",
};
const TEXT_MIN_CHARS = 3;
export const TEXT_MAX_CHARS = 280;
export const EMPTY_DRAFT: MemoryCreate = {
  kind: "preference",
  text: "",
  counterparty: null,
};
export const LINK_BUTTON_CLASS =
  "inline-flex min-h-10 items-center rounded-full px-2.5 text-sm text-slate transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

export function draftError(draft: MemoryCreate): string | null {
  const length = draft.text.trim().length;
  if (length < TEXT_MIN_CHARS) return "Write at least a few words.";
  if (length > TEXT_MAX_CHARS) {
    return `Keep it under ${TEXT_MAX_CHARS} characters.`;
  }
  return null;
}

export function cleanDraft(draft: MemoryCreate): MemoryCreate {
  const counterparty = draft.counterparty?.trim() || null;
  return { kind: draft.kind, text: draft.text.trim(), counterparty };
}

export function formatDate(isoDate: string): string {
  return new Date(isoDate).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });
}
