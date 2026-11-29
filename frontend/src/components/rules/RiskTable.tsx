import {
  CELL_CLASS,
  HEAD_CELL_CLASS,
  RulesPanel,
  TABLE_CLASS,
} from "./RulesPanel";

const RATIO_STEP = "0.05";
const RISK_SIGNALS: { label: string; weight: string }[] = [
  { label: "New counterparty", weight: "0.35" },
  { label: "3x your 30-day average (2x adds 0.15)", weight: "0.30" },
  { label: "3 or more payments in 24 hours", weight: "0.20" },
  { label: "Between midnight and 6 AM", weight: "0.15" },
];

function asPercent(ratio: string): string {
  return `${Math.round(Number(ratio) * 100)}%`;
}

function RatioSlider({
  id,
  label,
  value,
  shownValue,
  onChange,
}: {
  id: string;
  label: string;
  value: string;
  shownValue: string;
  onChange: (value: string) => void;
}) {
  return (
    <tr>
      <td colSpan={2} className={`${CELL_CLASS} bg-cloud`}>
        <label htmlFor={id} className="flex flex-col gap-1.5">
          <span className="flex justify-between gap-3">
            <span className="font-medium text-inkstone">{label}</span>
            <span className="font-bold text-inkstone">{shownValue}</span>
          </span>
          <input
            id={id}
            type="range"
            min="0"
            max="1"
            step={RATIO_STEP}
            value={value}
            onChange={(event) => onChange(event.target.value)}
            className="min-h-6 accent-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
          />
        </label>
      </td>
    </tr>
  );
}

export function RiskTable({
  reviewThreshold,
  minConfidence,
  onReviewThresholdChange,
  onMinConfidenceChange,
}: {
  reviewThreshold: string;
  minConfidence: string;
  onReviewThresholdChange: (value: string) => void;
  onMinConfidenceChange: (value: string) => void;
}) {
  return (
    <RulesPanel title="When to ask you first">
      <table className={TABLE_CLASS}>
        <thead>
          <tr>
            <th scope="col" className={HEAD_CELL_CLASS}>
              Signal
            </th>
            <th scope="col" className={`${HEAD_CELL_CLASS} text-right`}>
              Adds to risk
            </th>
          </tr>
        </thead>
        <tbody>
          {RISK_SIGNALS.map((signal) => (
            <tr key={signal.label}>
              <td className={`${CELL_CLASS} text-inkstone`}>{signal.label}</td>
              <td className={`${CELL_CLASS} text-right`}>{signal.weight}</td>
            </tr>
          ))}
          <RatioSlider
            id="review-threshold"
            label="Ask me when the risk score reaches"
            value={reviewThreshold}
            shownValue={Number(reviewThreshold).toFixed(2)}
            onChange={onReviewThresholdChange}
          />
          <RatioSlider
            id="min-confidence"
            label="Ask me when the agent is less sure than"
            value={minConfidence}
            shownValue={asPercent(minConfidence)}
            onChange={onMinConfidenceChange}
          />
        </tbody>
      </table>
    </RulesPanel>
  );
}
