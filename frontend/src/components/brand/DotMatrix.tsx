// The Kalendium grid of days. Every brand dot (logo, icons, loaders, day rows) is drawn here,
// on the logo geometry: dots of radius 4.4 on a 12-unit pitch.
//
// A pattern is a list of rows. "k" = an ink day, "a" = the violet day ("today"), "." = an empty day.

const PITCH = 12;
const OFFSET = 8;
const RADIUS = 4.4;

export type DotCell = "k" | "a" | ".";

export function DotMatrix({
  pattern,
  className = "",
  fills = {},
  trackOpacity = 0.12,
  isWorking = false,
  litColor,
}: {
  pattern: readonly string[];
  className?: string;
  /** Fill per cell kind. Ink and empty days follow the text color unless set here. */
  fills?: Partial<Record<DotCell, string>>;
  /** Opacity of the empty days. Use about 0.2 on dark surfaces. */
  trackOpacity?: number;
  /** The violet day walks across the grid, one cell after the other. */
  isWorking?: boolean;
  /** Color of the walking day when isWorking. Defaults to violet. */
  litColor?: string;
}) {
  const columns = Math.max(...pattern.map((row) => row.length));
  const cellCount = pattern.length * columns;
  const paint: Record<DotCell, string> = {
    k: fills.k ?? "currentColor",
    a: fills.a ?? "var(--color-violet)",
    ".": fills["."] ?? "currentColor",
  };
  return (
    <svg
      viewBox={`0 0 ${columns * PITCH + 4} ${pattern.length * PITCH + 4}`}
      aria-hidden="true"
      focusable="false"
      className={className}
      style={
        isWorking
          ? ({
              "--dot-track": trackOpacity,
              "--dot-lit": litColor,
            } as React.CSSProperties)
          : undefined
      }
    >
      {pattern.flatMap((row, rowIndex) =>
        [...row].map((cell, columnIndex) => {
          const kind = cell as DotCell;
          const order = rowIndex * columns + columnIndex;
          return (
            <circle
              key={order}
              cx={OFFSET + columnIndex * PITCH}
              cy={OFFSET + rowIndex * PITCH}
              r={RADIUS}
              fill={paint[kind]}
              opacity={kind === "." ? trackOpacity : undefined}
              className={isWorking ? "dot-working" : undefined}
              style={
                isWorking
                  ? {
                      animationDelay: `${(order - cellCount) * 140}ms`,
                      animationDuration: `${cellCount * 140}ms`,
                    }
                  : undefined
              }
            />
          );
        }),
      )}
    </svg>
  );
}
