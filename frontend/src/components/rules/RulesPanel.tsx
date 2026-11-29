import type { ReactNode } from "react";
import { SECTION_HEADING_CLASS } from "@/components/console/styles";

export const TABLE_CLASS =
  "w-full border-collapse text-sm tabular-nums [&_tbody_tr:last-child>*]:border-b-0";
export const HEAD_CELL_BASE_CLASS =
  "border-mist border-b py-2 text-left font-medium text-[13px] text-smoke";
export const HEAD_CELL_CLASS = `${HEAD_CELL_BASE_CLASS} pr-4 last:pr-0`;
export const CELL_BASE_CLASS = "border-mist border-b py-3 align-middle";
export const CELL_CLASS = `${CELL_BASE_CLASS} pr-4 last:pr-0`;
export const FIELD_CLASS =
  "h-10 rounded-[10px] border border-mist bg-porcelain px-3 text-inkstone text-sm transition-colors placeholder:text-smoke hover:border-ash focus-visible:border-violet focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-soft";
export const AMOUNT_INPUT_CLASS = `${FIELD_CLASS} w-36 text-right tabular-nums`;

export function RulesSection({
  title,
  description,
  action,
  children,
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className="flex min-w-0 flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="flex max-w-xl flex-col gap-1">
          <h2 className={SECTION_HEADING_CLASS}>{title}</h2>
          {description && (
            <p className="text-[13px] text-slate leading-5">{description}</p>
          )}
        </div>
        {action}
      </div>
      <div className="relative min-w-0 overflow-x-auto">{children}</div>
    </section>
  );
}

export function PlusIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      aria-hidden="true"
    >
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}
