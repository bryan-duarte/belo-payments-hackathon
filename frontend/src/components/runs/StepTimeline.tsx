import type { RunEvent } from "@/lib/types";

type Step = {
  key: string;
  label: string;
  detail?: string;
  isPending?: boolean;
};

const TOOL_LABELS: Record<string, string> = {
  list_accounts: "Read your balances",
  get_rules: "Read your rules",
  request_payment: "Asked the rules engine to pay",
};

const HIDDEN_EVENTS = new Set(["llm_call", "tool_finished", "thinking"]);

function textOf(event: RunEvent, key: string): string {
  const fieldValue = event.payload[key];
  return typeof fieldValue === "string" ? fieldValue : "";
}

function todoSummary(event: RunEvent): string {
  const todos = event.payload.todos;
  if (!Array.isArray(todos)) return "";
  return todos
    .map((todo) => (typeof todo?.content === "string" ? todo.content : ""))
    .filter(Boolean)
    .join(" · ");
}

function recalledMemories(event: RunEvent): string {
  const memories = event.payload.memories;
  if (!Array.isArray(memories)) return "";
  return memories
    .map((memory) => (typeof memory?.text === "string" ? memory.text : ""))
    .filter(Boolean)
    .join(" · ");
}

function toolSuccessByCallId(events: RunEvent[]): Map<string, boolean> {
  const toolSuccessByCall = new Map<string, boolean>();
  for (const event of events) {
    if (event.type === "tool_finished") {
      toolSuccessByCall.set(
        textOf(event, "call_id"),
        event.payload.ok === true,
      );
    }
  }
  return toolSuccessByCall;
}

function toolStep(
  event: RunEvent,
  toolSuccessByCall: Map<string, boolean>,
): Step {
  const tool = textOf(event, "tool");
  const toolSucceeded = toolSuccessByCall.get(textOf(event, "call_id"));
  const isPending = toolSucceeded === undefined;
  const status = toolSucceeded ? "done" : "returned an error";
  return {
    key: String(event.seq),
    label: TOOL_LABELS[tool] ?? tool,
    detail: isPending ? "working" : status,
    isPending,
  };
}

function toStep(
  event: RunEvent,
  toolSuccessByCall: Map<string, boolean>,
): Step | null {
  const key = String(event.seq);
  switch (event.type) {
    case "run_started":
      return { key, label: "Run started" };
    case "memories_recalled":
      return {
        key,
        label: "Remembered what you told me",
        detail: recalledMemories(event),
      };
    case "todos":
      return { key, label: "Planned the steps", detail: todoSummary(event) };
    case "tool_started":
      return toolStep(event, toolSuccessByCall);
    case "operation":
      return { key, label: "The rules engine decided" };
    case "agent_summary":
      return { key, label: "Agent summary", detail: textOf(event, "text") };
    case "limit_exceeded":
      return {
        key,
        label: "Stopped at a safety limit",
        detail: textOf(event, "limit"),
      };
    case "steer_requested":
      return {
        key,
        label: `${textOf(event, "actor")} steered the agent`,
        detail: textOf(event, "message"),
      };
    case "steer_applied":
      return { key, label: "The agent read the steer" };
    case "run_stopped":
      return {
        key,
        label: `Stopped by ${textOf(event, "actor")}`,
        detail: textOf(event, "reason"),
      };
    case "run_finished":
      return { key, label: "Run finished", detail: textOf(event, "summary") };
    default:
      return null;
  }
}

export function StepTimeline({ events }: { events: RunEvent[] }) {
  const toolSuccessByCall = toolSuccessByCallId(events);
  const steps = events
    .filter((event) => !HIDDEN_EVENTS.has(event.type))
    .map((event) => toStep(event, toolSuccessByCall))
    .filter((step): step is Step => step !== null);
  return (
    <ol aria-live="polite" className="flex flex-col gap-3">
      {steps.map((step) => (
        <li key={step.key} className="flex animate-enter gap-3 text-sm">
          <span
            aria-hidden
            className={`mt-1.5 size-2 shrink-0 rounded-full ${step.isPending ? "border border-ink" : "bg-ink"}`}
          />
          <div className="flex flex-col">
            <span className="font-medium">{step.label}</span>
            {step.detail && <span className="text-muted">{step.detail}</span>}
          </div>
        </li>
      ))}
    </ol>
  );
}
