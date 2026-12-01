import {
  ENTRY_TYPE_FILL,
  ENTRY_TYPE_TEXT,
  type EntryType,
  entryStatusText,
  entryType,
  itemStatusText,
} from "@/components/calendar/entryTypes";
import type {
  CalendarEntry,
  CalendarItemKind,
  CalendarItemStatus,
} from "@/lib/calendarTypes";

// Monoline kind paths, reused by the type icons below.
const KIND_PATHS: Record<CalendarItemKind, string> = {
  research: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14Zm9 2-4-4",
  subscription:
    "M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4",
  bill: "M6 3.5h9l3.5 3.5v13.5H6ZM14.5 3.5v4h4M9 11h6m-6 3.5h6M9 18h3",
  card_statement:
    "M5.5 5.5h13A2.5 2.5 0 0 1 21 8v8a2.5 2.5 0 0 1-2.5 2.5h-13A2.5 2.5 0 0 1 3 16V8a2.5 2.5 0 0 1 2.5-2.5ZM3 10h18M7 15h4",
  offer: "M3.5 12.5v-8h8l9 9-8 8-9-9ZM8 8.5h.01",
};

// DESIGN.md console status table: done is filled, waiting is outlined,
// failed is a cloud fill, and only "needs your action" uses violet.
const STATUS_TONES: Record<CalendarItemStatus, string> = {
  scheduled: "border border-graphite text-graphite",
  running: "border border-graphite text-graphite",
  paused: "border border-graphite text-graphite",
  awaiting_payment: "border border-violet text-violet",
  paid: "bg-inkstone text-white",
  done: "bg-inkstone text-white",
  cancelled: "bg-cloud text-inkstone",
  failed: "bg-cloud text-inkstone",
  blocked: "bg-cloud text-inkstone",
};

export function StatusPill({
  status,
  kind,
}: {
  status: CalendarItemStatus;
  kind: CalendarItemKind;
}) {
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium text-xs ${STATUS_TONES[status]}`}
    >
      {itemStatusText(kind, status)}
    </span>
  );
}

// Monoline 16px type icons: the shape tells the type even without color.
const TYPE_PATHS: Record<EntryType, string> = {
  need: "M12 3.5 21 19.5H3ZM12 10v4.2M12 17h.01",
  due: "M6 3.5h9l3.5 3.5v13.5H6ZM14.5 3.5v4h4M9 12h6M9 15.5h4",
  pay: "M6 5h12a2.5 2.5 0 0 1 2.5 2.5v10A2.5 2.5 0 0 1 18 20H6a2.5 2.5 0 0 1-2.5-2.5v-10A2.5 2.5 0 0 1 6 5ZM3.5 9.5h17M8 3v4M16 3v4M9 14.5l2 2 4-4",
  charge: KIND_PATHS.subscription,
  offer: KIND_PATHS.offer,
  review: KIND_PATHS.research,
  done: "m5 12.5 4.5 4.5L19 7.5",
};

const TYPE_ICON_SIZES = {
  sm: "size-5 rounded-md [&>svg]:size-3",
  md: "size-8 rounded-[10px] [&>svg]:size-4",
} as const;

export function TypeIcon({
  type,
  size = "md",
  bare = false,
}: {
  type: EntryType;
  size?: keyof typeof TYPE_ICON_SIZES;
  /** No fill of its own: the chip behind it already carries the color. */
  bare?: boolean;
}) {
  const tone = bare
    ? type === "need"
      ? "text-white"
      : ENTRY_TYPE_TEXT[type]
    : `${ENTRY_TYPE_FILL[type]} ${ENTRY_TYPE_TEXT[type]}`;
  return (
    <span
      aria-hidden
      className={`flex shrink-0 items-center justify-center ${TYPE_ICON_SIZES[size]} ${tone}`}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.8}
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <path d={TYPE_PATHS[type]} />
      </svg>
    </span>
  );
}

/** Status in words, tinted with the type color. */
export function TypeStatus({ entry }: { entry: CalendarEntry }) {
  const type = entryType(entry);
  const tone =
    type === "need"
      ? "bg-violet text-white"
      : `${ENTRY_TYPE_FILL[type]} ${ENTRY_TYPE_TEXT[type]}`;
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full px-2.5 py-0.5 font-medium text-xs ${tone}`}
    >
      {entryStatusText(entry)}
    </span>
  );
}

export function entryKey(entry: CalendarEntry): string {
  return `${entry.item_id}-${entry.marker}-${entry.on}-${entry.run_id ?? ""}`;
}
