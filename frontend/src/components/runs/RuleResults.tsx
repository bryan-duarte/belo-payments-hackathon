import type { RuleEffect, RuleResult } from "@/lib/types";

const EFFECT_LABELS: Record<RuleEffect, string> = {
  pass: "Pass",
  review: "Needs approval",
  block: "Blocks",
};

const EFFECT_CLASS: Record<RuleEffect, string> = {
  pass: "bg-ink text-white",
  review: "border border-ink text-ink",
  block: "bg-sunken text-ink",
};

export function RuleResults({ results }: { results: RuleResult[] }) {
  if (results.length === 0) return null;
  return (
    <ul className="flex flex-col divide-y divide-line border-line border-t">
      {results.map((result) => (
        <li
          key={result.rule_id}
          className="flex items-start gap-3 py-2 text-sm"
        >
          <span className="w-8 shrink-0 font-mono text-muted text-xs leading-5">
            {result.rule_id}
          </span>
          <div className="flex flex-1 flex-col gap-1.5">
            <span>{result.reason}</span>
            {result.signals && result.signals.length > 0 && (
              <ul className="flex flex-col gap-1 text-muted text-xs">
                {result.signals.map((signal) => (
                  <li key={signal.name} className="flex gap-2">
                    <span
                      className={`w-10 shrink-0 font-mono ${signal.fired ? "text-ink" : ""}`}
                    >
                      {signal.fired
                        ? `+${Number(signal.weight).toFixed(2)}`
                        : "0.00"}
                    </span>
                    <span className={signal.fired ? "text-ink" : ""}>
                      {signal.detail}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <span
            className={`shrink-0 rounded-full px-2 py-0.5 text-xs ${EFFECT_CLASS[result.effect]}`}
          >
            {EFFECT_LABELS[result.effect]}
          </span>
        </li>
      ))}
    </ul>
  );
}
