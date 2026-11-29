import type { RuleEffect, RuleResult } from "@/lib/types";

const EFFECT_LABELS: Record<RuleEffect, string> = {
  pass: "Cumple",
  review: "Requiere aprobación",
  block: "Bloquea",
};

const EFFECT_CLASS: Record<RuleEffect, string> = {
  pass: "bg-inkstone text-porcelain",
  review: "border border-graphite text-graphite",
  block: "bg-cloud text-inkstone",
};

export function RuleResults({ results }: { results: RuleResult[] }) {
  if (results.length === 0) return null;
  return (
    <ul className="flex flex-col divide-y divide-mist">
      {results.map((result) => (
        <li
          key={result.rule_id}
          className="flex items-start gap-3 py-3 text-sm"
        >
          <span className="w-8 shrink-0 text-smoke text-xs tabular-nums leading-5">
            {result.rule_id}
          </span>
          <div className="flex min-w-0 flex-1 flex-col gap-1.5">
            <span className="text-inkstone">{result.reason}</span>
            {result.signals && result.signals.length > 0 && (
              <ul className="flex flex-col gap-1 text-slate text-xs">
                {result.signals.map((signal) => (
                  <li key={signal.name} className="flex gap-2">
                    <span
                      className={`w-10 shrink-0 tabular-nums ${signal.fired ? "text-inkstone" : ""}`}
                    >
                      {signal.fired
                        ? `+${Number(signal.weight).toFixed(2).replace(".", ",")}`
                        : "0,00"}
                    </span>
                    <span className={signal.fired ? "text-inkstone" : ""}>
                      {signal.detail}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <span
            className={`inline-flex h-6 shrink-0 items-center whitespace-nowrap rounded-full px-2.5 font-medium text-xs ${EFFECT_CLASS[result.effect]}`}
          >
            {EFFECT_LABELS[result.effect]}
          </span>
        </li>
      ))}
    </ul>
  );
}
