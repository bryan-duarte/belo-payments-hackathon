// Landing classes. Values follow the top (marketing) part of the root DESIGN.md.

const FOCUS =
  "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet";

export const LANDING_PRIMARY_CLASS = `group inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-violet px-6 text-[15px] font-medium text-white transition-colors hover:bg-violet-hover ${FOCUS}`;

// Secondary action: a quiet Cloud pill, never a violet outline.
export const LANDING_GHOST_CLASS = `inline-flex min-h-11 items-center justify-center gap-2 rounded-full bg-cloud px-6 text-[15px] font-medium text-inkstone transition-colors hover:bg-mist ${FOCUS}`;

export const LANDING_LINK_CLASS = `rounded-md ${FOCUS}`;

export const DISPLAY_CLASS =
  "font-display text-[44px] font-bold leading-[1.05] tracking-[-0.03em] text-balance text-inkstone sm:text-[56px] lg:text-[72px]";

export const H2_CLASS =
  "font-display text-[28px] font-semibold leading-[1.15] tracking-[-0.02em] text-balance text-inkstone sm:text-[36px]";

export const H3_CLASS =
  "font-display text-xl font-semibold leading-[1.3] tracking-[-0.01em] text-inkstone";

export const BODY_CLASS = "text-base leading-[1.5] text-slate";

export const SOFT_CARD_CLASS = "rounded-[36px] bg-cloud p-8";

// One container for every section: 1200px of content at sm and up, 16px gutters on phones.
export const CONTAINER_CLASS = "mx-auto w-full max-w-[1264px] px-4 sm:px-8";
