import { DotMatrix } from "@/components/brand/DotMatrix";

// Monoline icons for the landing page: 24px grid, 1.75px stroke, current color.

type IconProps = { className?: string };

function Icon({
  className = "size-6",
  children,
}: IconProps & { children: React.ReactNode }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {children}
    </svg>
  );
}

// Feature and trust icons: 5x5 dot pictograms on the logo grid. Ink days draw the shape,
// one violet day marks the point of each idea. Rows top to bottom; see DotMatrix for the cells.
const dotIcon = (pattern: readonly string[]) => (p: IconProps) => (
  <DotMatrix pattern={pattern} className={p.className ?? "size-8"} />
);

export const ChatIcon = dotIcon(["kkkkk", "k.a.k", "kkkkk", "kk...", "k...."]);
export const CalendarIcon = dotIcon([
  "k...k",
  "kkkkk",
  "k...k",
  "k.a.k",
  "kkkkk",
]);
export const PlayIcon = dotIcon(["k....", "kk...", "kkka.", "kk...", "k...."]);
export const InboxIcon = dotIcon([".....", "k...k", "k...k", "kkakk", "kkkkk"]);
export const BookmarkIcon = dotIcon([
  "kkkkk",
  "k...k",
  "k.a.k",
  "kk.kk",
  "k...k",
]);
export const SearchIcon = dotIcon([
  "kkk..",
  "kak..",
  "kkk..",
  "...k.",
  "....k",
]);
export const SlidersIcon = dotIcon([
  "kkk.k",
  ".....",
  "k.kkk",
  ".....",
  "kkakk",
]);
export const CheckIcon = dotIcon([".....", "....a", "...k.", "k.k..", ".k..."]);
export const LinkIcon = dotIcon(["kk...", "k.k..", ".kak.", "..k.k", "...kk"]);
export const CardIcon = dotIcon(["kkkkk", "kkkkk", "k...k", "ka..k", "kkkkk"]);

export const FileIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M6 3h8l4 4v14H6z" />
    <path d="M14 3v4h4" />
  </Icon>
);

export const ChevronDownIcon = (p: IconProps) => (
  <Icon {...p}>
    <path d="M6 9l6 6 6-6" />
  </Icon>
);
