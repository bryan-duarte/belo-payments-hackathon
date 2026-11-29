import type { ReactNode } from "react";
import { CARD_CLASS } from "@/components/console/styles";
import { RuleResults } from "@/components/runs/RuleResults";
import { StatusTag } from "@/components/runs/StatusTag";
import { formatMoney, formatTimestamp } from "@/lib/format";
import type { DecisionRecord, OperationRecord } from "@/lib/types";

function latestRuleEvaluation(
  decisions: DecisionRecord[],
): DecisionRecord | undefined {
  return decisions.findLast((decision) => decision.rule_results.length > 0);
}

export function OperationCard({
  operation,
  children,
}: {
  operation: OperationRecord;
  children?: ReactNode;
}) {
  const latestDecision = operation.decisions.at(-1);
  const evaluatedDecision = latestRuleEvaluation(operation.decisions);
  return (
    <article className={`${CARD_CLASS} flex flex-col gap-4`}>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-1">
          <p className="font-display font-semibold text-inkstone text-lg tabular-nums leading-snug">
            {formatMoney(operation.request.amount)} to{" "}
            {operation.request.counterparty}
          </p>
          <p className="text-slate text-sm">
            {operation.request.reason || "No reason given"} ·{" "}
            {formatTimestamp(operation.created_at)}
          </p>
        </div>
        <StatusTag status={operation.status} />
      </header>
      {latestDecision && (
        <p className="text-inkstone text-sm leading-relaxed">
          {latestDecision.explanation}
        </p>
      )}
      {evaluatedDecision && (
        <RuleResults results={evaluatedDecision.rule_results} />
      )}
      {children}
    </article>
  );
}
