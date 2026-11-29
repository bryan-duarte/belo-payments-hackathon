import { ApiError } from "@/lib/api";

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
