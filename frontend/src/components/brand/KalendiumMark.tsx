// The Kalendium "Dot Matrix" mark: a 5x5 grid of days that draws a K, with one violet day.
// Canonical source from the branding thread. public/brand/*.svg and the app icons use the same grid.

// Rows from top to bottom. "k" = the K stroke, "a" = the accent day, "." = an empty day.
export const MARK_ROWS = ["k..k.", "k.k..", "kk..a", "k.k..", "k..k."];
const CELL_CENTERS = [8, 20, 32, 44, 56];
const CELL_RADIUS = 4.4;

export const MARK_TONES = {
  light: { k: "#1f1f1f", ".": "#e7e7e7", a: "#594ff4" },
  dark: { k: "#f6f6f6", ".": "#333333", a: "#7a72ff" },
} as const;

export type MarkTone = keyof typeof MARK_TONES;

export function KalendiumMark({
  tone = "light",
  className = "",
}: {
  tone?: MarkTone;
  className?: string;
}) {
  const colors = MARK_TONES[tone];
  return (
    <svg
      viewBox="0 0 64 64"
      aria-hidden="true"
      focusable="false"
      className={className}
    >
      {MARK_ROWS.flatMap((row, rowIndex) =>
        [...row].map((cell, columnIndex) => (
          <circle
            key={`${CELL_CENTERS[rowIndex]}-${CELL_CENTERS[columnIndex]}`}
            cx={CELL_CENTERS[columnIndex]}
            cy={CELL_CENTERS[rowIndex]}
            r={CELL_RADIUS}
            fill={colors[cell as keyof typeof colors]}
          />
        )),
      )}
    </svg>
  );
}
