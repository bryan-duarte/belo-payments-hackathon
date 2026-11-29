import { DotMatrix } from "./DotMatrix";

// Shown while the agent works: the violet day walks across a 3x3 grid of days.
// With reduced motion the grid stays still, with the violet day in the center.
const WORKING_GRID = ["...", ".a.", "..."];

export function AgentWorking({
  className = "size-4",
  trackOpacity,
  litColor,
}: {
  className?: string;
  trackOpacity?: number;
  /** Color of the walking day. Violet by default; use currentColor on violet buttons. */
  litColor?: string;
}) {
  return (
    <DotMatrix
      pattern={WORKING_GRID}
      isWorking
      litColor={litColor}
      trackOpacity={trackOpacity}
      className={`shrink-0 ${className}`}
    />
  );
}
