import { ApiError } from "@/lib/api";

// Neutral button for use on a Cloud card, where the Cloud ghost pill would disappear.
export const ON_CARD_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-full bg-porcelain px-5 text-sm font-medium text-inkstone transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export const TAG_CLASS =
  "inline-flex items-center whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium";

// Status pill tones follow the DESIGN.md console status table.
export const DONE_TONE = "bg-inkstone text-white";
export const PENDING_TONE = "border border-graphite text-inkstone";
export const STOPPED_TONE = "bg-cloud text-inkstone";
export const NEUTRAL_TONE = "border border-mist text-slate";

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}
