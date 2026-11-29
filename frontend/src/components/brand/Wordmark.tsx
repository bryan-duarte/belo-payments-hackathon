import { KalendiumMark, type MarkTone } from "./KalendiumMark";

export const PRODUCT_NAME = "Kalendium";

// The Dot Matrix mark plus the lowercase name. Use tone="dark" on dark surfaces such as the footer.
export function Wordmark({
  tone = "light",
  className = "",
}: {
  tone?: MarkTone;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-2 font-display font-medium text-[19px] leading-none tracking-[-0.01em] ${className}`}
    >
      <KalendiumMark tone={tone} className="size-6 shrink-0" />
      <span aria-hidden>{PRODUCT_NAME.toLowerCase()}</span>
      <span className="sr-only">{PRODUCT_NAME}</span>
    </span>
  );
}
