import type { ChainVerification } from "@/lib/types";

const HASH_PREVIEW_LENGTH = 12;

function badgeText(verification: ChainVerification): string {
  if (!verification.is_intact) {
    return `Chain broken at record #${verification.first_broken_seq}`;
  }
  if (verification.records_checked === 0) return "Chain empty";
  return "Chain verified";
}

export function ChainBadge({
  verification,
  isChecking,
}: {
  verification: ChainVerification | null;
  isChecking: boolean;
}) {
  if (verification === null || isChecking) {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-line px-3 py-1 text-muted text-xs">
        <span
          aria-hidden
          className="size-2 animate-pulse rounded-full bg-line"
        />
        Verifying chain...
      </span>
    );
  }
  const tone = verification.is_intact
    ? "bg-ink text-white"
    : "border border-ink text-ink";
  return (
    <div className="flex flex-col gap-1">
      <output
        className={`inline-flex w-fit items-center gap-2 rounded-full px-3 py-1 font-medium text-xs ${tone}`}
      >
        <span aria-hidden>{verification.is_intact ? "✓" : "!"}</span>
        {badgeText(verification)}
      </output>
      <p className="text-muted text-xs">
        {verification.records_checked} records checked
        {verification.head_hash &&
          ` · head ${verification.head_hash.slice(0, HASH_PREVIEW_LENGTH)}`}
        {verification.pending_events > 0 &&
          ` · ${verification.pending_events} waiting to be recorded`}
        {verification.reason && ` · ${verification.reason}`}
      </p>
    </div>
  );
}
