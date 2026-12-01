"use client";

import Image from "next/image";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { PendingOperation } from "@/components/approvals/PendingOperation";
import { BackButton } from "@/components/console/BackButton";
import { BALANCES_CHANGED_EVENT } from "@/components/console/ConsoleShell";
import { RunAgentDialog } from "@/components/console/RunAgentDialog";
import { ERROR_CLASS, PAGE_HEADING_CLASS } from "@/components/console/styles";
import { SimulateAction } from "@/components/demo/SimulateAction";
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
import { useBackTarget } from "@/lib/navigation";
import type {
  AccountBalance,
  CurrentUser,
  DemoScenarioResult,
  InboxItem,
  InboxView,
  OperationRecord,
} from "@/lib/types";
import { type StreamState, useInboxStream } from "@/lib/useInboxStream";

type Filter =
  | "all"
  | "to_pay"
  | "paid"
  | "blocked"
  | "held"
  | "password"
  | "suggestions"
  | "working"
  | "scheduled"
  | "asked"
  | "offers";

const LIVE_STATUSES = new Set(["queued", "running"]);

const isResearch = (item: InboxItem) => item.purpose === "research";
const isAgentRun = (item: InboxItem) =>
  item.kind === "run" && !item.payment && !isResearch(item);

const FILTER_TESTS: Record<Filter, (item: InboxItem) => boolean> = {
  all: () => true,
  to_pay: (item) => item.payment === "to_pay",
  paid: (item) => item.payment === "paid",
  blocked: (item) => item.payment === "blocked",
  held: (item) => item.status === "flagged",
  password: (item) => item.status === "needs_password",
  suggestions: (item) => item.kind === "suggestion",
  working: (item) => item.kind === "run" && LIVE_STATUSES.has(item.status),
  scheduled: (item) => isAgentRun(item) && item.scheduled === true,
  asked: (item) => isAgentRun(item) && !item.scheduled,
  offers: isResearch,
};

const LABEL_GROUPS: { title: string | null; labels: [Filter, string][] }[] = [
  { title: null, labels: [["all", "Todos los hilos"]] },
  {
    title: "Transferencias con Belo",
    labels: [
      ["to_pay", "Por aprobar"],
      ["paid", "Transferidas"],
      ["blocked", "Bloqueadas"],
    ],
  },
  {
    title: "Te necesita",
    labels: [
      ["held", "Retenido para revisión"],
      ["password", "Requiere una clave"],
    ],
  },
  {
    title: "Agente",
    labels: [
      ["suggestions", "Sugerencias"],
      ["working", "Trabajando ahora"],
      ["scheduled", "Programadas"],
      ["asked", "Pedidas por ti"],
    ],
  },
  {
    title: "Complementos",
    labels: [["offers", "Ofertas y descuentos"]],
  },
];

/**
 * "Todos los hilos" reads top to bottom by what matters: payments first, then what needs you,
 * then the agent's work, and offers last. Each thread sits in the first section that takes it.
 */
const SECTIONS: { title: string; test: (item: InboxItem) => boolean }[] = [
  { title: "Por aprobar", test: FILTER_TESTS.to_pay },
  { title: "Te necesita", test: (item) => item.needs_you },
  {
    title: "Transferidas y bloqueadas",
    test: (item) => item.payment === "paid" || item.payment === "blocked",
  },
  { title: "Sugerencias", test: FILTER_TESTS.suggestions },
  { title: "Pedidas por ti", test: FILTER_TESTS.asked },
  { title: "Programadas", test: FILTER_TESTS.scheduled },
  { title: "Ofertas y descuentos", test: FILTER_TESTS.offers },
  { title: "Otros", test: () => true },
];

function sectioned(
  items: InboxItem[],
): { title: string; items: InboxItem[] }[] {
  const placed = new Set<InboxItem>();
  return SECTIONS.map((section) => {
    const sectionItems = items.filter(
      (item) => !placed.has(item) && section.test(item),
    );
    for (const item of sectionItems) placed.add(item);
    return { title: section.title, items: sectionItems };
  }).filter((section) => section.items.length > 0);
}

const STREAM_LABELS: Record<StreamState, string> = {
  connecting: "Conectando",
  live: "En vivo",
  offline: "Reconectando",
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
    to_pay: "M12 7v5l3 2M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
    paid: "M8.5 12.5l2.5 2.5 4.5-5M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
    blocked: "M5.6 5.6l12.8 12.8M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
    held: "M12 9v4m0 3.5v.01M10.3 4.2 2.8 17.5A2 2 0 0 0 4.5 20.5h15a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0Z",
    password:
      "M7 11V8a5 5 0 0 1 10 0v3M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1Z",
    suggestions:
      "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.4 1 1.1 1 1.8V16h5v-.3c0-.7.4-1.4 1-1.8A6 6 0 0 0 12 3Z",
    offers:
      "M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4L12.6 2.6ZM7.5 7.5h.01",
    working: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM10 9v6l5-3-5-3Z",
    scheduled:
      "M4 6.5h16M8 3v4m8-4v4M5 5h14a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z",
    asked: "M5 18.5 4 21l2.6-1A8.5 8.5 0 1 0 3.5 12c0 1.5.4 2.9 1.1 4.1",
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
      aria-label="Etiquetas"
      className="flex gap-1 overflow-x-auto md:flex-col md:gap-4 md:overflow-visible"
    >
      {LABEL_GROUPS.map((group) => (
        <div
          key={group.title ?? "top"}
          className="flex shrink-0 gap-1 md:flex-col md:gap-0.5"
        >
          {group.title && (
            <span className="eyebrow hidden px-3 pb-1 text-smoke md:block">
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
                className={`flex min-h-10 shrink-0 items-center gap-3 whitespace-nowrap rounded-[10px] px-3 text-left text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet md:min-h-9 ${isActive ? "bg-cloud font-medium text-inkstone" : "text-graphite hover:bg-cloud"}`}
              >
                <LabelIcon filter={key} />
                {label}
                <span
                  className={`ml-auto pl-2 text-xs tabular-nums ${isActive ? "text-inkstone" : "text-smoke"}`}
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
        <div className="h-6 w-1/3 animate-pulse rounded-full bg-cloud" />
        <div className="h-10 w-2/3 animate-pulse rounded bg-cloud" />
        <div className="h-48 animate-pulse rounded-2xl bg-cloud" />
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
      <span className={`${PILL_CLASS} border border-graphite text-graphite`}>
        Te necesita
      </span>
    );
  }
  if (item.kind === "suggestion") {
    const tone =
      item.status === "high"
        ? "border border-graphite font-medium text-graphite"
        : "bg-cloud text-slate";
    return <span className={`${PILL_CLASS} ${tone}`}>{statusLabel(item)}</span>;
  }
  return null;
}

function EmptyList({ filter }: { filter: Filter }) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
      <Image
        src="/images/empty-pebble.webp"
        alt=""
        width={1024}
        height={1024}
        sizes="112px"
        className="size-28"
      />
      <p className="font-display font-semibold text-inkstone">
        {filter === "all"
          ? "Aún no hay nada aquí"
          : "No hay nada con esta etiqueta"}
      </p>
      <p className="max-w-sm text-slate text-sm leading-relaxed">
        Aquí llegan las solicitudes de transferencia de tus boletas, lo que
        requiere tu aprobación, el trabajo del agente y las sugerencias. Usa
        Ejecutar agente para pedirle algo.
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
        // The sidebar shows the same Belo balance; tell it to read it again.
        window.dispatchEvent(new Event(BALANCES_CHANGED_EVENT));
        setLoadError(null);
      })
      .catch(() =>
        setLoadError("No pudimos cargar la bandeja. Reintentando..."),
      );
  }, [refreshKey]);

  useEffect(() => {
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null));
  }, []);

  const origin = useBackTarget();
  // True while the open thread was opened with a new history entry, so closing it can step
  // back and the browser or phone back gesture closes the thread instead of leaving Bandeja.
  const wasPushedRef = useRef(false);

  const select = useCallback(
    (itemId: string | null) => {
      if (itemId === null) {
        if (wasPushedRef.current) {
          wasPushedRef.current = false;
          router.back();
        } else {
          router.replace(pathname, { scroll: false });
        }
        return;
      }
      const href = `${pathname}?item=${itemId}`;
      if (selectedId) {
        router.replace(href, { scroll: false });
      } else {
        wasPushedRef.current = true;
        router.push(href, { scroll: false });
      }
    },
    [router, pathname, selectedId],
  );

  const visibleItems = (view?.items ?? []).filter(FILTER_TESTS[filter]);
  const selectedItem =
    view?.items.find((item) => item.id === selectedId) ?? null;
  const owner = user?.nickname ? `@${user.nickname}` : "Tú";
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

  const [simulation, setSimulation] = useState<string | null>(null);

  function handleSimulated(result: DemoScenarioResult) {
    refresh();
    setFilter("all");
    setSimulation(result.message);
    const runId = result.link?.startsWith("/inbox?item=")
      ? result.link.slice("/inbox?item=".length)
      : null;
    if (runId) {
      select(runId);
    } else if (result.link && result.link !== "/inbox") {
      router.push(result.link);
    }
  }

  const sections = filter === "all" ? sectioned(visibleItems) : null;

  return (
    <div className="flex min-h-screen flex-col md:h-screen md:overflow-hidden">
      <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4 border-mist border-b px-6 py-5">
        <div className="flex min-w-0 flex-wrap items-baseline gap-x-4 gap-y-1">
          <h1 className={PAGE_HEADING_CLASS}>Bandeja</h1>
          <InboxMetrics counts={view?.counts ?? null} balances={balances} />
          <StreamBadge state={streamState} />
        </div>
        <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:items-center">
          {user?.is_demo && <SimulateAction onDone={handleSimulated} />}
          <RunAgentDialog
            onStarted={(runId) => {
              refresh();
              setFilter("all");
              select(runId);
            }}
          />
        </div>
      </header>
      {simulation && (
        <output className="mx-6 mt-4 flex items-start justify-between gap-3 rounded-[10px] bg-violet-soft px-3 py-2 text-inkstone text-sm">
          {simulation}
          <button
            type="button"
            onClick={() => setSimulation(null)}
            className="shrink-0 font-medium text-violet text-sm underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-violet"
          >
            Cerrar
          </button>
        </output>
      )}
      {loadError && (
        <p role="alert" className={`${ERROR_CLASS} mx-6 mt-4`}>
          {loadError}
        </p>
      )}
      <div className="relative flex min-h-0 flex-1 flex-col md:grid md:grid-cols-[248px_1fr]">
        <aside
          aria-label="Etiquetas de la bandeja"
          className="flex flex-col gap-4 border-mist border-b px-3 py-3 md:min-h-0 md:overflow-y-auto md:border-r md:border-b-0 md:py-4"
        >
          <LabelList
            items={view?.items ?? null}
            filter={filter}
            onChange={setFilter}
          />
          <div className="px-3 md:mt-auto">
            <ScanNow
              onScanned={() => {
                refresh();
                setFilter("suggestions");
              }}
            />
          </div>
        </aside>
        <section
          aria-label="Hilos"
          className="min-w-0 md:min-h-0 md:overflow-y-auto"
        >
          {view === null && !loadError && <InboxListSkeleton />}
          {view !== null && visibleItems.length === 0 && (
            <EmptyList filter={filter} />
          )}
          {sections ? (
            sections.map((section) => (
              <section
                key={section.title}
                aria-label={section.title}
                className="border-mist border-b last:border-b-0"
              >
                <h2 className="eyebrow flex items-center gap-2 px-6 pt-5 text-smoke">
                  {section.title}
                  <span className="tabular-nums">{section.items.length}</span>
                </h2>
                <InboxList
                  items={section.items}
                  selectedId={selectedId}
                  onSelect={(item) => select(item.id)}
                />
              </section>
            ))
          ) : (
            <InboxList
              items={visibleItems}
              selectedId={selectedId}
              onSelect={(item) => select(item.id)}
            />
          )}
        </section>
        {selectedItem && (
          <aside
            ref={drawerRef}
            tabIndex={-1}
            aria-label={`Hilo: ${selectedItem.title}`}
            className="fixed inset-0 z-40 flex flex-col bg-porcelain outline-none md:absolute md:inset-y-0 md:right-0 md:left-auto md:w-full md:max-w-[600px] md:shadow-float"
          >
            <div className="flex min-h-14 flex-wrap items-center gap-x-3 gap-y-1 border-mist border-b px-5 py-2 md:px-8">
              {origin ? (
                <BackButton href={origin.href} label={origin.label} />
              ) : (
                <BackButton
                  label="Volver a la bandeja"
                  onClick={() => select(null)}
                />
              )}
              <span className="flex min-w-0 items-center gap-3">
                <DrawerPill item={selectedItem} />
                <span className="min-w-0 truncate text-smoke text-xs">
                  {KIND_LABELS[selectedItem.kind]} ·{" "}
                  {formatRelative(selectedItem.at)}
                </span>
              </span>
              <button
                type="button"
                onClick={() => select(null)}
                aria-label="Cerrar hilo"
                className="ml-auto hidden size-10 shrink-0 items-center md:flex justify-center rounded-full text-graphite transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-violet"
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
            <div className="flex min-h-0 flex-1 flex-col overflow-y-auto px-5 pt-6 pb-8 md:px-8">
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
