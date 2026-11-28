import { ENTRY_CHIP_CLASS } from "@/components/console/styles";
import {
  type CalendarEntry,
  type CalendarItemKind,
  KIND_LABELS,
  NEEDS_YOU_STATUSES,
  STATUS_LABELS,
} from "@/lib/calendarTypes";
import { formatMoney } from "@/lib/format";

const KIND_MARKS: Record<CalendarItemKind, string> = {
  research: "◇",
  subscription: "●",
  bill: "!",
  card_statement: "!",
  offer: "★",
};

const MARKER_LABELS: Record<CalendarEntry["marker"], string> = {
  run: "Agent run",
  planned: "Pay day",
  due: "Due",
  charge: "Charge",
  offer: "Offer",
};

export function EntryMark({ entry }: { entry: CalendarEntry }) {
  const needsYou = NEEDS_YOU_STATUSES.has(entry.status);
  const tone = needsYou ? "bg-belo text-white" : "text-current";
  return (
    <span
      aria-hidden
      className={`flex size-4 shrink-0 items-center justify-center rounded-full font-bold text-[10px] leading-none ${tone}`}
    >
      {KIND_MARKS[entry.kind]}
    </span>
  );
}

/** A past run is done even when its item is scheduled again. */
export function entryStatus(entry: CalendarEntry): string {
  if (entry.marker === "run" && entry.run_id !== null) return "Ran";
  return STATUS_LABELS[entry.status];
}

export function entryStatusLine(entry: CalendarEntry): string {
  const parts = [MARKER_LABELS[entry.marker], entryStatus(entry)];
  if (entry.amount) parts.push(formatMoney(entry.amount));
  return parts.join(" · ");
}

export function EntryChip({
  entry,
  isSelected,
  onSelect,
}: {
  entry: CalendarEntry;
  isSelected: boolean;
  onSelect: (itemId: string) => void;
}) {
  const statusLine = entryStatusLine(entry);
  return (
    <button
      type="button"
      aria-pressed={isSelected}
      title={`${KIND_LABELS[entry.kind]}: ${entry.title} (${statusLine})`}
      onClick={() => onSelect(entry.item_id)}
      className={ENTRY_CHIP_CLASS}
    >
      <EntryMark entry={entry} />
      <span className="flex min-w-0 flex-col">
        <span className="truncate font-medium">
          <span className="sr-only">{KIND_LABELS[entry.kind]}: </span>
          {entry.title}
        </span>
        <span
          className={`truncate ${isSelected ? "text-white/70" : "text-muted"}`}
        >
          {entryStatus(entry)}
        </span>
      </span>
    </button>
  );
}
