import type { OperationStatus, RunStatus } from "@/lib/types";

// Tones follow the status table in the DESIGN.md "Console adaptation" section.
type Tone = "filled" | "outline" | "sunken";

const TONE_CLASS: Record<Tone, string> = {
  filled: "bg-inkstone text-porcelain",
  outline: "border border-graphite text-graphite",
  sunken: "bg-cloud text-inkstone",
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
      className={`inline-flex h-6 shrink-0 items-center whitespace-nowrap rounded-full px-2.5 font-medium text-xs ${TONE_CLASS[tag.tone]}`}
    >
      {tag.label}
    </span>
  );
}
