"use client";

import Image from "next/image";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { PendingOperation } from "@/components/approvals/PendingOperation";
import { ERROR_CLASS, PAGE_HEADING_CLASS } from "@/components/console/styles";
import { AskAgent } from "@/components/inbox/AskAgent";
import {
  InboxList,
  InboxListSkeleton,
  KIND_LABELS,
  statusLabel,
} from "@/components/inbox/InboxList";
import { InboxMetrics } from "@/components/inbox/InboxMetrics";
import { NoticeThread } from "@/components/inbox/NoticeThread";
import { RunThread } from "@/components/inbox/RunThread";
import { ScanNow } from "@/components/inbox/ScanNow";
import { SuggestionThread } from "@/components/inbox/SuggestionThread";
import { api } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import type {
  AccountBalance,
  CurrentUser,
  InboxItem,
  InboxView,
  OperationRecord,
  RunView,
} from "@/lib/types";
import { type StreamState, useInboxStream } from "@/lib/useInboxStream";

type Filter =
  | "all"
  | "waiting"
  | "held"
  | "password"
  | "suggestions"
  | "working"
  | "finished";

const LIVE_STATUSES = new Set(["queued", "running"]);
const FINISHED_STATUSES = new Set(["completed", "failed", "stopped"]);

const FILTER_TESTS: Record<Filter, (item: InboxItem) => boolean> = {
  all: () => true,
  waiting: (item) => item.needs_you && item.kind !== "notice",
  held: (item) => item.status === "flagged",
  password: (item) => item.status === "needs_password",
  suggestions: (item) => item.kind === "suggestion",
  working: (item) => LIVE_STATUSES.has(item.status),
  finished: (item) => item.kind === "run" && FINISHED_STATUSES.has(item.status),
};

const LABEL_GROUPS: { title: string | null; labels: [Filter, string][] }[] = [
  { title: null, labels: [["all", "All threads"]] },
  {
    title: "Needs you",
    labels: [
      ["waiting", "Waiting for your approval"],
      ["held", "Held for review"],
      ["password", "Needs a password"],
    ],
  },
  {
    title: "Agent",
    labels: [
      ["suggestions", "Suggestions"],
      ["working", "Working"],
      ["finished", "Finished"],
    ],
  },
];

const STREAM_LABELS: Record<StreamState, string> = {
  connecting: "Connecting",
  live: "Live",
  offline: "Reconnecting",
};

const PILL_CLASS =
  "inline-flex h-6 shrink-0 items-center whitespace-nowrap rounded-full px-2.5 text-xs";

function StreamBadge({ state }: { state: StreamState }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-slate text-xs">
      <span
        aria-hidden
        className={`size-2 rounded-full ${state === "live" ? "bg-inkstone ring-[3px] ring-mist" : "bg-ash"}`}
      />
      {STREAM_LABELS[state]}
    </span>
  );
}

function LabelIcon({ filter }: { filter: Filter }) {
  const paths: Record<Filter, string> = {
    all: "M4 13h4l1.5 2.5h5L16 13h4M5.5 5h13L21 13v5a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-5l2.5-8Z",
    waiting: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
    held: "M12 9v4m0 3.5v.01M10.3 4.2 2.8 17.5A2 2 0 0 0 4.5 20.5h15a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0Z",
    password:
      "M7 11V8a5 5 0 0 1 10 0v3M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1Z",
    suggestions:
      "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.4 1 1.1 1 1.8V16h5v-.3c0-.7.4-1.4 1-1.8A6 6 0 0 0 12 3Z",
    working: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM10 9v6l5-3-5-3Z",
    finished: "M5 12.5l4.5 4.5L19 7.5",
  };
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="size-4 shrink-0"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[filter]} />
    </svg>
  );
}

function LabelList({
  items,
  filter,
  onChange,
}: {
  items: InboxItem[] | null;
  filter: Filter;
  onChange: (filter: Filter) => void;
}) {
  return (
    <nav
      aria-label="Labels"
      className="flex gap-1 overflow-x-auto md:flex-col md:gap-0.5 md:overflow-visible"
    >
      {LABEL_GROUPS.map((group) => (
        <div
          key={group.title ?? "top"}
          className="flex shrink-0 gap-1 md:flex-col md:gap-0.5"
        >
          {group.title && (
            <span className="eyebrow hidden px-2.5 pt-3 pb-1 text-smoke md:block">
              {group.title}
            </span>
          )}
          {group.labels.map(([key, label]) => {
            const count = items ? items.filter(FILTER_TESTS[key]).length : null;
            const isActive = key === filter;
            return (
              <button
                key={key}
                type="button"
                aria-pressed={isActive}
                onClick={() => onChange(key)}
                className={`flex min-h-10 shrink-0 items-center gap-2.5 whitespace-nowrap rounded-[10px] px-2.5 text-left text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-violet md:min-h-9 ${isActive ? "bg-porcelain text-violet shadow-[inset_2px_0_0_var(--color-violet)]" : "text-graphite hover:bg-mist/60"}`}
              >
                <LabelIcon filter={key} />
                {label}
                <span
                  className={`ml-auto pl-2 text-xs tabular-nums ${isActive ? "text-violet" : "text-smoke"}`}
                >
                  {count ?? ""}
                </span>
              </button>
            );
          })}
        </div>
      ))}
    </nav>
  );
}

function ApprovalThread({
  operationId,
  onChanged,
}: {
  operationId: string;
  onChanged: () => void;
}) {
  const [operation, setOperation] = useState<OperationRecord | null>(null);
  useEffect(() => {
    api
      .operation(operationId)
      .then(setOperation)
      .catch(() => setOperation(null));
  }, [operationId]);
  if (!operation) {
    return (
      <div aria-hidden className="flex flex-col gap-4">
        <div className="h-5 w-1/2 animate-pulse rounded bg-cloud" />
        <div className="h-10 w-2/3 animate-pulse rounded bg-cloud" />
        <div className="h-32 animate-pulse rounded-2xl bg-cloud" />
      </div>
    );
  }
  return (
    <PendingOperation
      operation={operation}
      onDecided={onChanged}
      onFailed={onChanged}
    />
  );
}

function ThreadPane({
  item,
  owner,
  refreshKey,
  onChanged,
  onOpenRun,
}: {
  item: InboxItem;
  owner: string;
  refreshKey: number;
  onChanged: () => void;
  onOpenRun: (runId: string) => void;
}) {
  if (item.kind === "notice") {
    return <NoticeThread key={item.id} item={item} />;
  }
  if (item.kind === "suggestion") {
    return (
      <SuggestionThread
        key={item.id}
        item={item}
        onChanged={onChanged}
        onOpenRun={onOpenRun}
      />
    );
  }
  if (item.run_id) {
    return (
      <RunThread
        key={item.run_id}
        runId={item.run_id}
        owner={owner}
        refreshKey={refreshKey}
        onChanged={onChanged}
      />
    );
  }
  return (
    <ApprovalThread key={item.id} operationId={item.id} onChanged={onChanged} />
  );
}

/** Suggestions and notices carry their state in the drawer bar; runs and approvals show their own status tag. */
function DrawerPill({ item }: { item: InboxItem }) {
  if (item.kind === "notice") {
    return (
      <span className={`${PILL_CLASS} border border-violet text-violet`}>
        Needs you
      </span>
    );
  }
  if (item.kind === "suggestion") {
    const tone =
      item.status === "high"
        ? "border border-violet text-violet"
        : "bg-cloud text-slate";
    return <span className={`${PILL_CLASS} ${tone}`}>{statusLabel(item)}</span>;
  }
  return null;
}

function EmptyList({ filter }: { filter: Filter }) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-14 text-center">
      <Image
        src="/images/empty-pebble.webp"
        alt=""
        width={112}
        height={112}
        className="size-24"
      />
      <p className="font-bold text-inkstone">
        {filter === "all" ? "Nothing here yet" : "Nothing under this label"}
      </p>
      <p className="max-w-sm text-slate text-sm leading-relaxed">
        Ask the agent to pay someone, or run a scan to look for savings. Runs,
        payments that need your approval and suggestions all land here.
      </p>
    </div>
  );
}

export function InboxScreen() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const selectedId = searchParams.get("item");
  const [view, setView] = useState<InboxView | null>(null);
  const [balances, setBalances] = useState<AccountBalance[] | null>(null);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [refreshKey, setRefreshKey] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);
  const drawerRef = useRef<HTMLElement>(null);

  const refresh = useCallback(() => setRefreshKey((key) => key + 1), []);
  const streamState = useInboxStream(refresh);

  // biome-ignore lint/correctness/useExhaustiveDependencies: refreshKey is the reload signal
  useEffect(() => {
    Promise.all([api.inbox(), api.accounts()])
      .then(([inbox, accountBalances]) => {
        setView(inbox);
        setBalances(accountBalances);
        setLoadError(null);
      })
      .catch(() => setLoadError("The inbox could not be loaded. Retrying..."));
  }, [refreshKey]);

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null));
  }, []);

  const select = useCallback(
    (itemId: string | null) => {
      const query = itemId ? `?item=${itemId}` : "";
      router.replace(`${pathname}${query}`, { scroll: false });
    },
    [router, pathname],
  );

  const visibleItems = (view?.items ?? []).filter(FILTER_TESTS[filter]);
  const selectedItem =
    view?.items.find((item) => item.id === selectedId) ?? null;
  const owner = user?.nickname ? `@${user.nickname}` : "You";
  const openId = selectedItem?.id ?? null;

  // Move focus into the drawer when a thread opens, and close it with Escape.
  useEffect(() => {
    if (!openId) return;
    drawerRef.current?.focus();
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") select(null);
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [openId, select]);

  function handleStarted(run: RunView) {
    refresh();
    setFilter("all");
    select(run.id);
  }

  return (
    <div
      data-wide
      className="flex min-h-screen flex-col md:h-screen md:overflow-hidden"
    >
      <header className="flex flex-col gap-4 border-mist border-b px-5 py-5 md:px-6 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <h1 className={PAGE_HEADING_CLASS}>Inbox</h1>
          <InboxMetrics counts={view?.counts ?? null} balances={balances} />
          <StreamBadge state={streamState} />
        </div>
        <AskAgent onStarted={handleStarted} />
      </header>
      {loadError && (
        <p role="alert" className={`${ERROR_CLASS} mx-5 mt-4 md:mx-6`}>
          {loadError}
        </p>
      )}
      <div className="relative flex min-h-0 flex-1 flex-col md:grid md:grid-cols-[228px_1fr]">
        <aside
          aria-label="Inbox labels"
          className="flex flex-col gap-3 border-mist border-b bg-cloud px-3 py-3 md:min-h-0 md:overflow-y-auto md:border-r md:border-b-0 md:py-4"
        >
          <LabelList
            items={view?.items ?? null}
            filter={filter}
            onChange={setFilter}
          />
          <div className="md:mt-auto md:pt-4">
            <ScanNow
              onScanned={() => {
                refresh();
                setFilter("suggestions");
              }}
            />
          </div>
        </aside>
        <section
          aria-label="Threads"
          className="min-w-0 md:min-h-0 md:overflow-y-auto"
        >
          {view === null && !loadError && <InboxListSkeleton />}
          {view !== null && visibleItems.length === 0 && (
            <EmptyList filter={filter} />
          )}
          <InboxList
            items={visibleItems}
            selectedId={selectedId}
            onSelect={(item) => select(item.id)}
          />
        </section>
        {selectedItem && (
          <aside
            ref={drawerRef}
            tabIndex={-1}
            aria-label={`Thread: ${selectedItem.title}`}
            className="fixed inset-0 z-40 flex flex-col bg-porcelain outline-none md:absolute md:inset-y-0 md:right-0 md:left-auto md:w-full md:max-w-[560px] md:rounded-l-2xl md:border-mist md:border-l md:shadow-float"
          >
            <div className="flex items-center gap-3 border-mist border-b px-5 py-3 md:px-6">
              <DrawerPill item={selectedItem} />
              <span className="min-w-0 truncate text-smoke text-xs">
                {KIND_LABELS[selectedItem.kind]} ·{" "}
                {formatRelative(selectedItem.at)}
              </span>
              <button
                type="button"
                onClick={() => select(null)}
                aria-label="Close thread"
                className="ml-auto flex size-10 shrink-0 items-center justify-center rounded-full text-graphite transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-violet"
              >
                <svg
                  aria-hidden="true"
                  viewBox="0 0 24 24"
                  className="size-4"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.75}
                  strokeLinecap="round"
                >
                  <path d="M6 6l12 12M18 6 6 18" />
                </svg>
              </button>
            </div>
            <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-5 pt-5 pb-6 md:px-6">
              <ThreadPane
                item={selectedItem}
                owner={owner}
                refreshKey={refreshKey}
                onChanged={refresh}
                onOpenRun={(runId) => {
                  setFilter("all");
                  select(runId);
                }}
              />
            </div>
          </aside>
        )}
      </div>
    </div>
  );
}
