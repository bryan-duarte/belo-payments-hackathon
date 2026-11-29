// Shared console classes. Values follow the "Console adaptation" section of the root DESIGN.md.
// Surfaces separate by tint and whitespace first; borders only where they carry meaning (inputs, table edges).

export const PAGE_HEADING_CLASS =
  "font-display text-[26px] font-semibold leading-[1.2] tracking-[-0.02em] text-inkstone";

export const PAGE_SUBHEADING_CLASS = "mt-1 text-sm text-slate";

export const SECTION_HEADING_CLASS =
  "font-display text-base font-semibold leading-6 tracking-[-0.01em] text-inkstone";

export const PRIMARY_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-full bg-violet px-5 text-sm font-medium text-white transition-colors hover:bg-violet-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export const GHOST_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-full bg-cloud px-5 text-sm font-medium text-inkstone transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export const INPUT_CLASS =
  "w-full min-h-10 rounded-[10px] border border-mist bg-porcelain px-3 py-2 text-sm text-inkstone placeholder:text-smoke transition-colors hover:border-ash focus-visible:border-violet focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-soft disabled:bg-cloud";

export const CARD_CLASS = "rounded-2xl bg-cloud p-6";

export const PANEL_CLASS = "rounded-2xl border border-mist bg-porcelain";

export const ERROR_CLASS =
  "rounded-[10px] bg-cloud px-3 py-2 text-sm text-inkstone";

export const PILL_TOGGLE_CLASS =
  "inline-flex min-h-9 items-center rounded-full bg-cloud px-4 text-sm text-graphite transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40 aria-pressed:bg-inkstone aria-pressed:text-white";
