"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { PendingOperation } from "@/components/approvals/PendingOperation";
import { ERROR_CLASS, PAGE_HEADING_CLASS } from "@/components/console/styles";
import { AskAgent } from "@/components/inbox/AskAgent";
import { InboxList, InboxListSkeleton } from "@/components/inbox/InboxList";
import { InboxMetrics } from "@/components/inbox/InboxMetrics";
import { NoticeThread } from "@/components/inbox/NoticeThread";
import { RunThread } from "@/components/inbox/RunThread";
import { ScanNow } from "@/components/inbox/ScanNow";
import { SuggestionThread } from "@/components/inbox/SuggestionThread";
import { api } from "@/lib/api";
import type {
  AccountBalance,
  CurrentUser,
  InboxItem,
  InboxView,
  OperationRecord,
  RunView,
} from "@/lib/types";
import { type StreamState, useInboxStream } from "@/lib/useInboxStream";

type Filter = "all" | "needs_you" | "running" | "suggestions";

const FILTERS: { key: Filter; label: string }[] = [
  { key: "all", label: "All" },
  { key: "needs_you", label: "Needs you" },
  { key: "running", label: "Working" },
  { key: "suggestions", label: "Suggestions" },
];

const LIVE_STATUSES = new Set(["queued", "running"]);

const FILTER_TESTS: Record<Filter, (item: InboxItem) => boolean> = {
  all: () => true,
  needs_you: (item) => item.needs_you,
  running: (item) => LIVE_STATUSES.has(item.status),
  suggestions: (item) => item.kind === "suggestion",
};

const STREAM_LABELS: Record<StreamState, string> = {
  connecting: "Connecting",
  live: "Live",
  offline: "Reconnecting",
};

function filterCount(view: InboxView | null, filter: Filter): number | null {
  if (!view) return null;
  if (filter === "needs_you") return view.counts.needs_you;
  if (filter === "running") return view.counts.running;
  if (filter === "suggestions") return view.counts.suggestions;
  return view.counts.total;
}

function StreamBadge({ state }: { state: StreamState }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-muted text-xs">
      <span
        aria-hidden
        className={`size-1.5 rounded-full ${state === "live" ? "bg-belo" : "bg-muted"}`}
      />
      {STREAM_LABELS[state]}
    </span>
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
  if (!operation) return <p className="text-muted text-sm">Loading...</p>;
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

  function handleStarted(run: RunView) {
    refresh();
    setFilter("all");
    select(run.id);
  }

  const caption = view
    ? `${view.counts.total} ${view.counts.total === 1 ? "item" : "items"} · ${view.counts.needs_you} ${view.counts.needs_you === 1 ? "needs" : "need"} you`
    : "Loading...";

  return (
    <div data-wide className="flex min-h-screen flex-col">
      <header className="flex flex-col gap-4 border-line border-b px-5 py-6 md:px-8 lg:flex-row lg:items-end lg:justify-between">
        <div className="flex flex-col gap-1">
          <h1 className={PAGE_HEADING_CLASS}>Inbox</h1>
          <p className="flex items-center gap-3 text-muted text-sm">
            {caption}
            <StreamBadge state={streamState} />
          </p>
        </div>
        <div className="flex w-full flex-col gap-3 md:max-w-2xl lg:flex-row lg:items-start lg:justify-end">
          <AskAgent onStarted={handleStarted} />
          <ScanNow
            onScanned={() => {
              refresh();
              setFilter("suggestions");
            }}
          />
        </div>
      </header>
      <InboxMetrics counts={view?.counts ?? null} balances={balances} />
      {loadError && (
        <p role="alert" className={`${ERROR_CLASS} m-5`}>
          {loadError}
        </p>
      )}
      <div className="grid flex-1 lg:grid-cols-[minmax(18rem,24rem)_1fr]">
        <section
          aria-label="Inbox items"
          className={`flex-col border-line lg:sticky lg:top-0 lg:flex lg:max-h-screen lg:border-r ${selectedItem ? "hidden" : "flex"}`}
        >
          <div
            role="tablist"
            aria-label="Filter"
            className="flex gap-1 overflow-x-auto border-line border-b px-3 py-2"
          >
            {FILTERS.map((option) => {
              const count = filterCount(view, option.key);
              const isActive = option.key === filter;
              return (
                <button
                  key={option.key}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => setFilter(option.key)}
                  className={`flex min-h-9 shrink-0 items-center gap-1.5 rounded-full px-3 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-ink ${isActive ? "bg-ink text-white" : "text-ink hover:bg-sunken"}`}
                >
                  {option.label}
                  {count !== null && count > 0 && (
                    <span className={isActive ? "text-white/70" : "text-muted"}>
                      {count}
                    </span>
                  )}
                </button>
              );
            })}
          </div>
          <div className="overflow-y-auto">
            {view === null && !loadError && <InboxListSkeleton />}
            {view !== null && visibleItems.length === 0 && (
              <div className="px-4 py-10">
                <p className="text-sm">Nothing here yet</p>
                <p className="mt-1 text-muted text-sm">
                  Ask the agent to pay someone. Runs, payments that need your
                  approval and the agent&apos;s suggestions all land here.
                </p>
              </div>
            )}
            <InboxList
              items={visibleItems}
              selectedId={selectedId}
              onSelect={(item) => select(item.id)}
            />
          </div>
        </section>
        <section
          aria-label="Thread"
          className={`min-w-0 flex-col px-5 py-6 md:px-8 lg:flex ${selectedItem ? "flex" : "hidden"}`}
        >
          {selectedItem ? (
            <div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
              <button
                type="button"
                onClick={() => select(null)}
                className="self-start text-muted text-sm hover:text-ink lg:hidden"
              >
                ← Inbox
              </button>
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
          ) : (
            <div className="m-auto flex max-w-sm flex-col items-center gap-2 py-16 text-center">
              <p className="font-serif text-2xl">Open a thread</p>
              <p className="text-muted text-sm">
                Pick an item to see every message, tool call and decision the
                agent made, and stop or steer it while it works.
              </p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
