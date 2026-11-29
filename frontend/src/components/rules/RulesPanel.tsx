import type { ReactNode } from "react";
import { PANEL_CLASS } from "@/components/console/styles";

export const TABLE_CLASS =
  "w-full border-collapse text-sm tabular-nums [&_tbody_tr:last-child_td]:border-b-0";
export const HEAD_CELL_CLASS =
  "border-mist border-b px-4 py-2 text-left font-medium text-[13px] text-smoke";
export const CELL_CLASS = "border-mist border-b px-4 py-2.5 align-middle";
export const MEANING_CELL_CLASS = `${CELL_CLASS} text-[13px] text-slate`;
export const TABLE_INPUT_CLASS =
  "h-9 w-full min-w-24 rounded-[10px] border border-ash bg-porcelain px-3 text-right text-sm text-inkstone tabular-nums placeholder:text-smoke focus-visible:border-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet";
export const TEXT_BUTTON_CLASS =
  "inline-flex min-h-10 items-center gap-1.5 rounded-full px-3 text-sm text-slate transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export function RulesPanel({
  title,
  action,
  children,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section className={`${PANEL_CLASS} min-w-0 overflow-hidden`}>
      <div className="flex min-h-14 flex-wrap items-center gap-2 border-mist border-b px-4 py-2">
        <h2 className="flex-1 font-bold text-inkstone text-lg">{title}</h2>
        {action}
      </div>
      <div className="overflow-x-auto">{children}</div>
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
