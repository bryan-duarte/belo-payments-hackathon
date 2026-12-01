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
  proposed: { label: "Propuesta", tone: "outline" },
  pending_approval: { label: "Esperando aprobación", tone: "outline" },
  approving: { label: "Aprobando", tone: "outline" },
  executed: { label: "Transferida", tone: "filled" },
  blocked: { label: "Bloqueada", tone: "sunken" },
  rejected: { label: "Rechazada", tone: "sunken" },
  queued: { label: "En cola", tone: "outline" },
  running: { label: "En curso", tone: "outline" },
  completed: { label: "Completada", tone: "filled" },
  failed: { label: "Falló", tone: "sunken" },
  stopped: { label: "Detenida", tone: "sunken" },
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
