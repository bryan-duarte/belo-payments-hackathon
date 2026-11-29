import type { SenderPasswordHint } from "@/lib/ledgerTypes";

type Props = {
  bankName: string;
  hints: SenderPasswordHint[];
  compact?: boolean;
};

function senderLabel(hint: SenderPasswordHint, bankName: string): string {
  return hint.sender_name ?? (hint.sender || bankName);
}

/**
 * What the bank's own emails say about the PDF password, quoted as the bank wrote it.
 * It never shows or guesses the password itself.
 */
export function PasswordHints({ bankName, hints, compact = false }: Props) {
  const shown = hints.filter((hint) => hint.rule || hint.expected_format);
  if (shown.length === 0) return null;
  const several = shown.length > 1;

  return (
    <div
      className={`flex flex-col gap-3 ${compact ? "border-mist border-t pt-3" : "rounded-xl bg-cloud px-4 py-3"}`}
    >
      <p className="eyebrow">
        {several
          ? `Lo que dicen los correos de ${bankName}`
          : `Lo que dice el correo de ${bankName}`}
      </p>
      <ul className="flex flex-col gap-3">
        {shown.map((hint) => (
          <li key={hint.sender || hint.rule} className="flex flex-col gap-1">
            {several && (
              <span className="text-[13px] font-medium text-inkstone">
                {senderLabel(hint, bankName)}
              </span>
            )}
            {hint.rule && (
              <p className="text-[15px] leading-snug text-inkstone break-words">
                “{hint.rule}”
              </p>
            )}
            {hint.expected_format && (
              <p className="text-[13px] text-slate break-words">
                Formato: {hint.expected_format}
              </p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
