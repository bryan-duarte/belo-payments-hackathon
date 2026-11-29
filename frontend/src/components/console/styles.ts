// Shared console classes. Values follow the "Console adaptation" section of the root DESIGN.md.

export const PAGE_HEADING_CLASS =
  "text-[26px] font-bold leading-[1.2] tracking-[-0.01em] text-inkstone";

export const PAGE_SUBHEADING_CLASS = "text-sm text-slate";

export const SECTION_HEADING_CLASS =
  "text-xl font-bold leading-[1.33] text-inkstone";

export const PRIMARY_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-full bg-violet px-5 text-sm font-medium text-white transition-colors hover:bg-violet-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export const GHOST_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center gap-2 rounded-full border border-mist bg-porcelain px-5 text-sm font-medium text-inkstone transition-colors hover:border-ash hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

export const INPUT_CLASS =
  "w-full min-h-10 rounded-[10px] border border-ash bg-porcelain px-3 py-2 text-sm text-inkstone placeholder:text-smoke focus-visible:border-inkstone focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet disabled:bg-cloud";

export const CARD_CLASS = "rounded-2xl border border-mist bg-porcelain p-6";

export const PANEL_CLASS = "rounded-2xl border border-mist bg-porcelain";

export const ERROR_CLASS =
  "rounded-[10px] bg-cloud px-3 py-2 text-sm text-inkstone";

export const PILL_TOGGLE_CLASS =
  "inline-flex min-h-10 items-center rounded-full border border-mist px-4 text-sm text-inkstone transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40 aria-pressed:border-inkstone aria-pressed:bg-inkstone aria-pressed:text-white";

export const CALENDAR_CELL_CLASS =
  "flex min-h-28 min-w-0 flex-col gap-1 border-mist border-t border-l p-1.5";

export const ENTRY_CHIP_CLASS =
  "flex w-full min-w-0 items-start gap-1.5 rounded-lg px-1.5 py-1 text-left text-xs transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet aria-pressed:bg-violet-soft";
