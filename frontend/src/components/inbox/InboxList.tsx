import { AgentWorking } from "@/components/brand/AgentWorking";
import { plainPreview } from "@/components/console/AgentText";
import { formatMoney, formatRelative } from "@/lib/format";
import type { InboxItem, PaymentStatus } from "@/lib/types";

export const KIND_LABELS: Record<InboxItem["kind"], string> = {
  run: "Ejecución del agente",
  approval: "Requiere tu aprobación",
  suggestion: "Sugerencia",
  notice: "Aviso",
};

const STATUS_LABELS: Record<string, string> = {
  queued: "En cola",
  running: "Trabajando",
  completed: "Terminada",
  failed: "Falló",
  stopped: "Detenida",
  pending_approval: "Esperándote",
  flagged: "Retenido para revisión",
  needs_password: "Requiere una clave",
  high: "Actúa pronto",
  warning: "Vale la pena revisarlo",
  info: "Para ti",
};

export function statusLabel(item: InboxItem): string {
  return STATUS_LABELS[item.status] ?? item.status;
}

// Research runs append the raw query JSON to the instruction; the list shows only the sentence before it.
const QUERY_SUFFIX =
  /\.?\s*(?:Research query|Consulta de investigación):[\s\S]*$/;

export function shortTitle(title: string): string {
  return title.replace(QUERY_SUFFIX, "").trim() || title;
}

export type ResearchOutcome = "found" | "empty";

/** A finished research run either found offers worth reading or came back empty. */
export function researchOutcome(item: InboxItem): ResearchOutcome | null {
  if (item.offers_found == null) return null;
  return item.offers_found > 0 ? "found" : "empty";
}

export function offersLabel(count: number): string {
  if (count === 0) return "Sin ofertas";
  return count === 1 ? "1 oferta" : `${count} ofertas`;
}

/** Small pill that answers "do I need to open this?" for a research run. */
export function OffersBadge({
  count,
  size = "sm",
}: {
  count: number;
  size?: "sm" | "md";
}) {
  const tone =
    count > 0
      ? "bg-violet-soft font-medium text-violet"
      : "bg-cloud text-smoke";
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full text-xs ${size === "md" ? "h-6 px-2.5" : "h-5 px-2"} ${tone}`}
    >
      {offersLabel(count)}
    </span>
  );
}

export const PAYMENT_LABELS: Record<PaymentStatus, string> = {
  to_pay: "Por aprobar",
  paid: "Transferido",
  blocked: "Bloqueado",
};

const PAYMENT_TONES: Record<PaymentStatus, string> = {
  to_pay: "bg-violet-soft font-medium text-violet",
  paid: "bg-pay-soft font-medium text-pay",
  blocked: "bg-review-soft font-medium text-review",
};

/** Small pill that answers "where does this Belo transfer request stand?". */
export function PaymentBadge({
  status,
  size = "sm",
}: {
  status: PaymentStatus;
  size?: "sm" | "md";
}) {
  return (
    <span
      className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full text-xs ${size === "md" ? "h-6 px-2.5" : "h-5 px-2"} ${PAYMENT_TONES[status]}`}
    >
      {PAYMENT_LABELS[status]}
    </span>
  );
}

// Monoline 16px marks, one per kind of thread. Stroke follows the text color.
const MARK_PATHS = {
  run: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18ZM10 9v6l5-3-5-3Z",
  approval: "M8.5 12.5l2.5 2.5 4.5-5M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z",
  suggestion:
    "M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.4 1 1.1 1 1.8V16h5v-.3c0-.7.4-1.4 1-1.8A6 6 0 0 0 12 3Z",
  notice:
    "M12 9v4m0 3.5v.01M10.3 4.2 2.8 17.5A2 2 0 0 0 4.5 20.5h15a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0Z",
  offers:
    "M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4L12.6 2.6ZM7.5 7.5h.01",
  lock: "M7 11V8a5 5 0 0 1 10 0v3M6 11h12a1 1 0 0 1 1 1v8a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-8a1 1 0 0 1 1-1Z",
  payment: "M4 9h15l-4-4M20 15H5l4 4",
};

function markPath(item: InboxItem): string {
  if (item.status === "needs_password") return MARK_PATHS.lock;
  if (item.payment) return MARK_PATHS.payment;
  if (researchOutcome(item) === "found") return MARK_PATHS.offers;
  return MARK_PATHS[item.kind];
}

export function KindMark({ item }: { item: InboxItem }) {
  const isLive = item.status === "running" || item.status === "queued";
  const outcome = researchOutcome(item);
  const tone =
    item.needs_you || outcome === "found"
      ? "bg-violet-soft text-violet"
      : item.payment === "paid"
        ? "bg-pay-soft text-pay"
        : isLive
          ? "bg-inkstone text-porcelain"
          : outcome === "empty"
            ? "bg-cloud text-ash"
            : "bg-cloud text-graphite";
  return (
    <span
      aria-hidden
      className={`flex size-8 shrink-0 items-center justify-center rounded-full ${tone}`}
    >
      {isLive && !item.needs_you ? (
        <AgentWorking className="size-4" trackOpacity={0.3} />
      ) : (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="size-4"
          fill="none"
          stroke="currentColor"
          strokeWidth={1.75}
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d={markPath(item)} />
        </svg>
      )}
    </span>
  );
}

function titleTone(item: InboxItem, outcome: ResearchOutcome | null): string {
  if (item.needs_you) return "font-bold text-inkstone";
  if (outcome === "found") return "font-semibold text-inkstone";
  if (outcome === "empty") return "font-normal text-slate";
  return "font-medium text-inkstone";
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
    <ul className="flex flex-col gap-0.5 px-3 py-3 md:py-4">
      {items.map((item) => {
        const isSelected = item.id === selectedId;
        const outcome = researchOutcome(item);
        return (
          <li key={`${item.kind}:${item.id}`}>
            <button
              type="button"
              aria-current={isSelected}
              title={item.title}
              onClick={() => onSelect(item)}
              className={`flex w-full items-center gap-3 rounded-xl px-3 py-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-violet focus-visible:-outline-offset-2 ${isSelected ? "bg-cloud" : "hover:bg-cloud"}`}
            >
              <KindMark item={item} />
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="flex min-w-0 items-center gap-2">
                  <span
                    className={`line-clamp-1 break-all text-sm ${titleTone(item, outcome)}`}
                  >
                    {shortTitle(item.title)}
                  </span>
                  {item.payment && <PaymentBadge status={item.payment} />}
                  {item.offers_found != null && (
                    <OffersBadge count={item.offers_found} />
                  )}
                </span>
                <span
                  className={`line-clamp-1 break-all text-[13px] ${outcome === "empty" ? "text-smoke" : "text-slate"}`}
                >
                  {outcome ? (
                    item.subtitle && plainPreview(item.subtitle)
                  ) : (
                    <>
                      <span className={item.needs_you ? "text-inkstone" : ""}>
                        {statusLabel(item)}
                      </span>
                      {item.subtitle && ` · ${plainPreview(item.subtitle)}`}
                    </>
                  )}
                </span>
              </span>
              <span className="flex shrink-0 flex-col items-end gap-0.5 pl-3 text-[13px] tabular-nums">
                <span className="text-smoke">{formatRelative(item.at)}</span>
                {item.amount && (
                  <span className="font-medium text-inkstone">
                    {formatMoney(item.amount)}
                  </span>
                )}
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

export function InboxListSkeleton() {
  return (
    <ul aria-hidden className="flex flex-col gap-0.5 px-3 py-3 md:py-4">
      {[0, 1, 2, 3, 4].map((row) => (
        <li key={row} className="flex items-center gap-3 px-3 py-3">
          <span className="size-8 shrink-0 animate-pulse rounded-full bg-cloud" />
          <span className="flex flex-1 flex-col gap-2">
            <span className="h-3.5 w-2/3 animate-pulse rounded bg-cloud" />
            <span className="h-3 w-1/2 animate-pulse rounded bg-cloud" />
          </span>
          <span className="h-3 w-10 animate-pulse rounded bg-cloud" />
        </li>
      ))}
    </ul>
  );
}
