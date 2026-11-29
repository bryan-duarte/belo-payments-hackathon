import type { ChainVerification } from "@/lib/types";

const HASH_PREVIEW_LENGTH = 12;
const PILL_CLASS =
  "inline-flex w-fit items-center gap-1.5 rounded-full px-3 py-1 font-medium text-xs";

function badgeText(verification: ChainVerification): string {
  if (!verification.is_intact) {
    return `Chain broken at record #${verification.first_broken_seq}`;
  }
  if (verification.records_checked === 0) return "Chain empty";
  return "Chain verified";
}

function ShieldIcon({ isIntact }: { isIntact: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className="size-3.5 fill-none stroke-current stroke-2"
    >
      <path d="M12 3l8 3v6c0 4.5-3.4 8.3-8 9-4.6-.7-8-4.5-8-9V6z" />
      {isIntact ? (
        <path d="M8.5 12l2.5 2.5 4.5-5" />
      ) : (
        <path d="M12 8v5M12 16v.5" />
      )}
    </svg>
  );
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
      <div className="flex flex-col gap-1 sm:items-end">
        <span className={`${PILL_CLASS} border border-mist text-slate`}>
          <span
            aria-hidden
            className="size-2 animate-pulse rounded-full bg-ash"
          />
          Verifying chain...
        </span>
        <span aria-hidden className="h-4" />
      </div>
    );
  }
  const tone = verification.is_intact
    ? "bg-inkstone text-white"
    : "bg-cloud text-inkstone";
  return (
    <div className="flex flex-col gap-1 sm:items-end">
      <output className={`${PILL_CLASS} ${tone}`}>
        <ShieldIcon isIntact={verification.is_intact} />
        {badgeText(verification)}
      </output>
      <p className="text-smoke text-xs sm:text-right">
        {verification.records_checked} records checked
        {verification.head_hash && (
          <>
            , head{" "}
            <span className="font-mono">
              {verification.head_hash.slice(0, HASH_PREVIEW_LENGTH)}
            </span>
          </>
        )}
        {verification.pending_events > 0 &&
          `, ${verification.pending_events} waiting to be recorded`}
        {verification.reason && `. ${verification.reason}`}
      </p>
    </div>
  );
}
