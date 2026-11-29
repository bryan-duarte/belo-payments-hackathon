import { DayRow } from "./DayRow";

// Brand eyebrow: two days gone by and today in violet, then the label.
export function Eyebrow({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <p className={`eyebrow flex items-center gap-2.5 ${className}`}>
      <DayRow count={3} current={2} className="h-2 w-auto text-inkstone" />
      {children}
    </p>
  );
}
