import type { ReactNode } from "react";

/** The open form: a clean white card with one quiet hairline, no accent edge. */
export const ACTIVE_CARD_CLASS =
  "flex flex-col gap-5 rounded-2xl border border-mist bg-porcelain p-6";

/** A label and its control, stacked. */
export const FIELD_CLASS = "flex flex-col gap-1.5";

export const LABEL_CLASS = "text-[13px] font-medium text-graphite";

/** The row of actions at the end of a form card. */
export const ACTIONS_CLASS = "flex flex-wrap items-center gap-2 pt-1";

const ICON_PATHS = {
  mail: (
    <>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3 7 9 6 9-6" />
    </>
  ),
  bank: (
    <>
      <path d="M3 10h18L12 4 3 10z" />
      <path d="M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18" />
    </>
  ),
  lock: (
    <>
      <rect x="5" y="11" width="14" height="9" rx="2" />
      <path d="M8 11V8a4 4 0 0 1 8 0v3" />
    </>
  ),
  file: (
    <>
      <path d="M7 3h7l5 5v13H7z" />
      <path d="M14 3v5h5M10 13h6M10 17h6" />
    </>
  ),
  phone: (
    <>
      <rect x="7" y="3" width="10" height="18" rx="2" />
      <path d="M11 18h2" />
    </>
  ),
  check: <path d="m5 12 5 5 9-10" />,
} as const;

export type IconName = keyof typeof ICON_PATHS;

export function Icon({
  name,
  className = "size-4",
}: {
  name: IconName;
  className?: string;
}) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      {ICON_PATHS[name]}
    </svg>
  );
}

export function FormCardHeader({
  icon,
  title,
  subtitle,
  badge,
}: {
  icon: IconName;
  title: string;
  subtitle?: ReactNode;
  badge?: ReactNode;
}) {
  return (
    <div className="flex items-start gap-3">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-[10px] bg-cloud text-inkstone">
        <Icon name={icon} className="size-[18px]" />
      </span>
      <div className="flex min-h-9 min-w-0 flex-1 flex-col justify-center gap-0.5">
        <h3 className="flex flex-wrap items-center gap-2 font-display font-semibold text-base text-inkstone leading-6">
          {title}
          {badge}
        </h3>
        {subtitle && (
          <p className="text-[13px] text-slate leading-[1.5]">{subtitle}</p>
        )}
      </div>
    </div>
  );
}
