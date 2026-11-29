import {
  CELL_CLASS,
  HEAD_CELL_CLASS,
  RulesSection,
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
    <div className="flex flex-col gap-2 border-mist border-b py-3 first:border-t sm:flex-row sm:items-center sm:justify-between sm:gap-8">
      <label htmlFor={id} className="text-inkstone text-sm">
        {label}
      </label>
      <div className="flex items-center gap-4">
        <input
          id={id}
          type="range"
          min="0"
          max="1"
          step={RATIO_STEP}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="h-10 w-full cursor-pointer accent-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet sm:w-64"
        />
        <output
          htmlFor={id}
          className="w-12 flex-none text-right font-medium text-inkstone text-sm tabular-nums"
        >
          {shownValue}
        </output>
      </div>
    </div>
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
    <RulesSection
      title="When to ask you first"
      description="Each signal below adds to the risk score of a payment."
    >
      <div className="flex flex-col">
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
        <table className={`${TABLE_CLASS} mt-6`}>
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
                <td className={`${CELL_CLASS} text-inkstone`}>
                  {signal.label}
                </td>
                <td className={`${CELL_CLASS} text-right text-inkstone`}>
                  {signal.weight}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </RulesSection>
  );
}
