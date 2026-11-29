import { DotMatrix } from "./DotMatrix";

// A short row of days. Days before `current` are ink, `current` is the violet day,
// days after it are empty. Used for eyebrows and step progress.
export function DayRow({
  count,
  current,
  className = "h-2 w-auto",
}: {
  count: number;
  current: number;
  className?: string;
}) {
  const row = Array.from({ length: count }, (_, index) =>
    index < current ? "k" : index === current ? "a" : ".",
  ).join("");
  return <DotMatrix pattern={[row]} className={`shrink-0 ${className}`} />;
}
