import type { ChainVerification } from "@/lib/types";

const HASH_PREVIEW_LENGTH = 12;
const STATUS_CLASS = "inline-flex items-center gap-2 text-sm whitespace-nowrap";

function statusText(verification: ChainVerification): string {
  if (!verification.is_intact) {
    return `Cadena rota en el registro #${verification.first_broken_seq}`;
  }
  if (verification.records_checked === 0) return "Cadena vacía";
  return "Cadena verificada";
}

function ShieldIcon({ isIntact }: { isIntact: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className="size-4 shrink-0 fill-none stroke-current stroke-2"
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

// One calm line for the page header: the verdict and how many records it covers.
export function ChainBadge({
  verification,
  isChecking,
}: {
  verification: ChainVerification | null;
  isChecking: boolean;
}) {
  if (verification === null || isChecking) {
    return (
      <span className={`${STATUS_CLASS} text-slate`}>
        <span
          aria-hidden
          className="size-2 animate-pulse rounded-full bg-ash"
        />
        Verificando la cadena...
      </span>
    );
  }
  return (
    <output className={`${STATUS_CLASS} text-inkstone`}>
      <ShieldIcon isIntact={verification.is_intact} />
      <span className="font-medium">{statusText(verification)}</span>
      <span className="text-smoke tabular-nums">
        {verification.records_checked.toLocaleString("es-CL")} registros
      </span>
    </output>
  );
}

// The technical detail behind the verdict, shown quietly under the table.
export function ChainDetails({
  verification,
}: {
  verification: ChainVerification | null;
}) {
  if (verification === null) return null;
  return (
    <span>
      {verification.is_intact
        ? "Cada huella coincide con el registro anterior"
        : `La cadena se rompe en el registro #${verification.first_broken_seq}`}
      {verification.head_hash && (
        <>
          . Cabeza{" "}
          <span className="font-mono text-xs">
            {verification.head_hash.slice(0, HASH_PREVIEW_LENGTH)}
          </span>
        </>
      )}
      {verification.pending_events > 0 &&
        `. ${verification.pending_events} por registrar`}
      {verification.reason && `. ${verification.reason}`}
    </span>
  );
}
