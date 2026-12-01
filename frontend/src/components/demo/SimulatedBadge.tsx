/** Marks a connection that a demo account only simulates. */
export function SimulatedBadge({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full bg-violet-soft px-2 py-0.5 font-medium text-[11px] text-violet leading-4 ${className}`}
    >
      <span aria-hidden className="size-1.5 rounded-full bg-violet" />
      Simulado
    </span>
  );
}
