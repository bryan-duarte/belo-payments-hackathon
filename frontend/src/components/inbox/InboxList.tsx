import { formatMoney, formatRelative } from "@/lib/format";
import type { InboxItem } from "@/lib/types";

const KIND_LABELS: Record<InboxItem["kind"], string> = {
  run: "Agent run",
  approval: "Needs your approval",
  suggestion: "Suggestion",
  notice: "Notice",
};

const STATUS_LABELS: Record<string, string> = {
  queued: "Queued",
  running: "Working",
  completed: "Finished",
  failed: "Failed",
  stopped: "Stopped",
  pending_approval: "Waiting for you",
  flagged: "Held for review",
  needs_password: "Needs a password",
  high: "Act soon",
  warning: "Worth a look",
  info: "For you",
};

function KindMark({ item }: { item: InboxItem }) {
  if (item.needs_you) {
    return (
      <span
        aria-hidden
        className="flex size-4 shrink-0 items-center justify-center rounded-full bg-belo font-bold text-[10px] text-white"
      >
        !
      </span>
    );
  }
  const isLive = item.status === "running" || item.status === "queued";
  return (
    <span
      aria-hidden
      className="relative flex size-4 shrink-0 items-center justify-center"
    >
      {isLive && (
        <span className="absolute size-2 animate-ping rounded-full bg-belo opacity-60" />
      )}
      <span
        className={`size-2 rounded-full ${isLive ? "bg-belo" : "bg-current opacity-40"}`}
      />
    </span>
  );
}

export function InboxList({
  items,
  selectedId,
  onSelect,
}: {
  items: InboxItem[];
  selectedId: string | null;
  onSelect: (item: InboxItem) => void;
}) {
  return (
    <ul className="divide-y divide-line">
      {items.map((item) => {
        const isSelected = item.id === selectedId;
        const metaTone = isSelected ? "text-white/70" : "text-muted";
        return (
          <li key={`${item.kind}:${item.id}`}>
            <button
              type="button"
              aria-current={isSelected}
              onClick={() => onSelect(item)}
              className={`flex w-full flex-col gap-1.5 px-4 py-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-ink focus-visible:-outline-offset-2 ${isSelected ? "bg-ink text-white" : "text-ink hover:bg-sunken"}`}
            >
              <span className="flex items-center gap-2">
                <KindMark item={item} />
                <span className="truncate font-medium text-sm">
                  {item.title}
                </span>
                <span className={`ml-auto shrink-0 text-xs ${metaTone}`}>
                  {formatRelative(item.at)}
                </span>
              </span>
              <span
                className={`flex items-center gap-2 pl-6 text-xs ${metaTone}`}
              >
                <span className="shrink-0">
                  {KIND_LABELS[item.kind]} ·{" "}
                  {STATUS_LABELS[item.status] ?? item.status}
                </span>
                {item.amount && (
                  <span className="ml-auto shrink-0 font-mono tabular-nums">
                    {formatMoney(item.amount)}
                  </span>
                )}
              </span>
              {item.subtitle && (
                <span className={`line-clamp-2 pl-6 text-xs ${metaTone}`}>
                  {item.subtitle}
                </span>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function InboxListSkeleton() {
  return (
    <ul aria-hidden className="divide-y divide-line">
      {[0, 1, 2, 3].map((row) => (
        <li key={row} className="flex flex-col gap-2 px-4 py-3">
          <div className="h-3.5 w-2/3 animate-pulse rounded bg-sunken" />
          <div className="h-3 w-1/3 animate-pulse rounded bg-sunken" />
        </li>
      ))}
    </ul>
  );
}
