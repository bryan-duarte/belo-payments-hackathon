import type { OperationStatus, RunStatus } from "@/lib/types";

type Tone = "filled" | "outline" | "sunken";

const TONE_CLASS: Record<Tone, string> = {
  filled: "bg-ink text-white",
  outline: "border border-ink text-ink",
  sunken: "bg-sunken text-ink",
};

const STATUS_TAGS: Record<
  OperationStatus | RunStatus,
  { label: string; tone: Tone }
> = {
  proposed: { label: "Proposed", tone: "outline" },
  pending_approval: { label: "Waiting for approval", tone: "outline" },
  approving: { label: "Approving", tone: "outline" },
  executed: { label: "Paid", tone: "filled" },
  blocked: { label: "Blocked", tone: "sunken" },
  rejected: { label: "Rejected", tone: "sunken" },
  queued: { label: "Queued", tone: "outline" },
  running: { label: "Running", tone: "outline" },
  completed: { label: "Completed", tone: "filled" },
  failed: { label: "Failed", tone: "sunken" },
  stopped: { label: "Stopped", tone: "sunken" },
};

export function StatusTag({ status }: { status: OperationStatus | RunStatus }) {
  const tag = STATUS_TAGS[status];
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full px-2.5 py-0.5 font-medium text-xs ${TONE_CLASS[tag.tone]}`}
    >
      {tag.label}
    </span>
  );
}
