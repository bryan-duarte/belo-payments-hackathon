import { type ReactNode, useEffect, useState } from "react";
import { AgentWorking } from "@/components/brand/AgentWorking";
import { AgentText } from "@/components/console/AgentText";
import {
  BeloOrderCard,
  type OrderCheck,
} from "@/components/runs/BeloOrderCard";
import { FindingsList } from "@/components/runs/FindingsList";
import { api } from "@/lib/api";
import type { BeloOrder, CalendarItemStatus, Offer } from "@/lib/calendarTypes";
import { formatTimestamp } from "@/lib/format";
import type { RunEvent } from "@/lib/types";

const TOOL_LABELS: Record<string, string> = {
  list_accounts: "Read your balances",
  get_rules: "Read your rules",
  request_payment: "Asked the rules engine to pay",
  get_financial_profile: "Read your financial profile",
  record_findings: "Saved the offers it found",
  get_bill: "Read the bill",
  check_bill: "Checked the bill",
  prepare_belo_order: "Prepared the Belo order",
  tavily_search: "Searched the web",
  tavily_extract: "Read a web page",
  GMAIL_FETCH_EMAILS: "Read your email",
};

const VERDICT_LABELS: Record<string, string> = {
  execute: "Execute",
  review: "Ask you first",
  block: "Block",
};

type ToolResult = { ok: boolean; summary: string; durationMs: number };

type Entry =
  | {
      kind: "you";
      key: string;
      who: string;
      text: string;
      at: string;
      tag?: string;
    }
  | { kind: "agent"; key: string; text: string; at: string }
  | { kind: "reasoning"; key: string; text: string }
  | {
      kind: "step";
      key: string;
      label: string;
      detail?: string;
      duration?: string;
      state: "done" | "working" | "error";
      output?: string;
    }
  | { kind: "system"; key: string; text: string }
  | { kind: "findings"; key: string; summary: string; offers: Offer[] }
  | {
      kind: "order";
      key: string;
      itemId: string;
      order: BeloOrder;
      checks: OrderCheck[];
    };

function text(event: RunEvent, key: string): string {
  const value = event.payload[key];
  return typeof value === "string" ? value : "";
}

function toolResults(events: RunEvent[]): Map<string, ToolResult> {
  const results = new Map<string, ToolResult>();
  for (const event of events) {
    if (event.type !== "tool_finished") continue;
    results.set(text(event, "call_id"), {
      ok: event.payload.ok === true,
      summary: text(event, "summary"),
      durationMs: Number(event.payload.duration_ms ?? 0),
    });
  }
  return results;
}

function todoSummary(event: RunEvent): string {
  const todos = event.payload.todos;
  if (!Array.isArray(todos)) return "";
  return todos
    .map((todo) => (typeof todo?.content === "string" ? todo.content : ""))
    .filter(Boolean)
    .join(" · ");
}

function operationLine(event: RunEvent): string {
  const operation = event.payload.operation as
    | { decisions?: { verdict?: string; explanation?: string }[] }
    | undefined;
  const decision = operation?.decisions?.at(-1);
  if (!decision) return "";
  const verdict = VERDICT_LABELS[decision.verdict ?? ""] ?? decision.verdict;
  return `${verdict}: ${decision.explanation ?? ""}`;
}

export function threadEntries(events: RunEvent[], owner: string): Entry[] {
  const results = toolResults(events);
  const entries: Entry[] = [];
  for (const event of events) {
    const key = String(event.seq);
    const last = entries.at(-1);
    switch (event.type) {
      case "run_started":
        entries.push({
          kind: "you",
          key,
          who: owner,
          text: text(event, "instruction"),
          at: event.at,
        });
        break;
      case "thinking":
        if (last?.kind === "reasoning") {
          last.text += text(event, "text");
        } else {
          entries.push({ kind: "reasoning", key, text: text(event, "text") });
        }
        break;
      case "todos":
        entries.push({
          kind: "step",
          key,
          label: "Planned the steps",
          detail: todoSummary(event),
          state: "done",
        });
        break;
      case "tool_started": {
        const tool = text(event, "tool");
        const result = results.get(text(event, "call_id"));
        entries.push({
          kind: "step",
          key,
          label: TOOL_LABELS[tool] ?? tool,
          duration: result ? `${result.durationMs} ms` : "Working",
          state:
            result === undefined ? "working" : result.ok ? "done" : "error",
          output: result?.summary,
        });
        break;
      }
      case "operation":
        entries.push({
          kind: "step",
          key,
          label: "The rules engine decided",
          detail: operationLine(event),
          state: "done",
        });
        break;
      case "findings_recorded":
        entries.push({
          kind: "findings",
          key,
          summary: text(event, "summary"),
          offers: Array.isArray(event.payload.offers)
            ? (event.payload.offers as Offer[])
            : [],
        });
        break;
      case "belo_order_prepared":
        entries.push({
          kind: "order",
          key,
          itemId: text(event, "item_id"),
          order: event.payload.order as BeloOrder,
          checks: Array.isArray(event.payload.checks)
            ? (event.payload.checks as OrderCheck[])
            : [],
        });
        break;
      case "agent_summary":
        entries.push({
          kind: "agent",
          key,
          text: text(event, "text"),
          at: event.at,
        });
        break;
      case "steer_requested":
        entries.push({
          kind: "you",
          key,
          who: text(event, "actor"),
          text: text(event, "message"),
          at: event.at,
          tag: "Steer",
        });
        break;
      case "steer_applied":
        entries.push({
          kind: "system",
          key,
          text: "The agent read the steer before its next step.",
        });
        break;
      case "run_stopped": {
        const reason = text(event, "reason");
        entries.push({
          kind: "system",
          key,
          text: `Stopped by ${text(event, "actor")}${reason ? `: ${reason}` : ""}`,
        });
        break;
      }
      case "limit_exceeded":
        entries.push({
          kind: "system",
          key,
          text: `Stopped at the safety limit for ${text(event, "limit").replace("_", " ")}.`,
        });
        break;
      case "run_finished":
        entries.push({
          kind: "system",
          key,
          text: `Run ${text(event, "status")} · ${formatTimestamp(event.at)}`,
        });
        break;
      default:
        break;
    }
  }
  return entries;
}

export function Bubble({
  align,
  children,
}: {
  align: "start" | "end";
  children: ReactNode;
}) {
  const side =
    align === "end"
      ? "self-end rounded-2xl rounded-br-[4px] bg-cloud px-4 py-3"
      : "self-start";
  return (
    <div
      className={`flex max-w-[85%] min-w-0 flex-col gap-1 break-words text-inkstone ${side}`}
    >
      {children}
    </div>
  );
}

/** The order card reads the item so a paid bill shows "Paid" in the thread too. */
function OrderEntry({
  itemId,
  order,
  checks,
}: {
  itemId: string;
  order: BeloOrder;
  checks: OrderCheck[];
}) {
  const [status, setStatus] = useState<CalendarItemStatus | null>(null);
  useEffect(() => {
    api
      .calendarItem(itemId)
      .then((item) => setStatus(item.status))
      .catch(() => setStatus("awaiting_payment"));
  }, [itemId]);
  if (status === null) {
    return (
      <span aria-hidden className="h-40 animate-pulse rounded-2xl bg-cloud" />
    );
  }
  return (
    <BeloOrderCard
      itemId={itemId}
      order={order}
      checks={checks}
      isPaid={status === "paid"}
    />
  );
}

const STEP_DOT: Record<"done" | "error", string> = {
  done: "bg-inkstone",
  error: "border-2 border-inkstone bg-cloud",
};

export function ThreadEntry({
  entry,
  isLive,
}: {
  entry: Entry;
  isLive: boolean;
}) {
  switch (entry.kind) {
    case "you":
      return (
        <Bubble align="end">
          <span className="flex items-center gap-2 text-smoke text-xs">
            {entry.who}
            {entry.tag && (
              <span className="inline-flex h-5 items-center rounded-full bg-porcelain px-2 font-medium text-[11px] text-graphite">
                {entry.tag}
              </span>
            )}
          </span>
          <p className="whitespace-pre-wrap text-sm leading-relaxed [overflow-wrap:anywhere]">
            {entry.text}
          </p>
        </Bubble>
      );
    case "agent":
      return (
        <Bubble align="start">
          <span className="text-smoke text-xs">Agent</span>
          <AgentText text={entry.text} className="text-sm leading-relaxed" />
        </Bubble>
      );
    case "reasoning":
      return (
        <details className="self-start text-slate text-xs" open={isLive}>
          <summary className="cursor-pointer select-none rounded-sm hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet">
            Agent reasoning
          </summary>
          <p className="mt-2 max-h-40 overflow-y-auto whitespace-pre-wrap rounded-xl bg-cloud px-4 py-3">
            {entry.text.trim()}
          </p>
        </details>
      );
    case "step":
      return (
        <div className="flex gap-3 text-sm">
          {entry.state === "working" ? (
            <AgentWorking className="mt-1 size-3 text-inkstone" />
          ) : (
            <span
              aria-hidden
              className={`mt-1.5 size-2 shrink-0 rounded-full ${STEP_DOT[entry.state]}`}
            />
          )}
          <div className="flex min-w-0 flex-1 flex-col gap-1">
            <div className="flex items-baseline gap-3">
              <span className="min-w-0 flex-1 font-medium text-inkstone">
                {entry.label}
                {entry.state === "error" && (
                  <span className="font-normal text-slate">
                    {" "}
                    · returned an error
                  </span>
                )}
              </span>
              {entry.duration && (
                <span className="shrink-0 text-[13px] text-smoke tabular-nums">
                  {entry.duration}
                </span>
              )}
            </div>
            {entry.detail && (
              <span className="text-[13px] text-slate leading-relaxed">
                {entry.detail}
              </span>
            )}
            {entry.output && (
              <details className="text-[13px] text-slate">
                <summary className="cursor-pointer select-none self-start rounded-sm hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet">
                  Tool output
                </summary>
                <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap rounded-xl bg-cloud px-4 py-3 font-mono text-graphite text-xs [overflow-wrap:anywhere]">
                  {entry.output}
                </pre>
              </details>
            )}
          </div>
        </div>
      );
    case "findings":
      return (
        <section className="flex flex-col gap-3 pt-4">
          <h3 className="eyebrow text-smoke">Findings</h3>
          {entry.summary && (
            <AgentText
              text={entry.summary}
              className="text-inkstone text-sm leading-relaxed"
            />
          )}
          <FindingsList offers={entry.offers} />
        </section>
      );
    case "order":
      return (
        <OrderEntry
          itemId={entry.itemId}
          order={entry.order}
          checks={entry.checks}
        />
      );
    case "system":
      return (
        <p className="self-center text-center text-smoke text-xs">
          {entry.text}
        </p>
      );
  }
}
