import { DotMatrix } from "./DotMatrix";

// The Kalendium "Dot Matrix" mark: a 5x5 grid of days that draws a K, with one violet day.
// Canonical colors from the branding thread. public/brand/*.svg and the app icons use the same grid.

export const MARK_ROWS = ["k..k.", "k.k..", "kk..a", "k.k..", "k..k."];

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
  return (
    <DotMatrix
      pattern={MARK_ROWS}
      fills={MARK_TONES[tone]}
      trackOpacity={1}
      className={className}
    />
  );
}
