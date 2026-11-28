import type { Money } from "@/lib/types";

const MIN_FRACTION_DIGITS = 2;
const THOUSANDS_GROUPS = /\B(?=(\d{3})+(?!\d))/g;

export function formatAmount(amount: string): string {
  const isNegative = amount.startsWith("-");
  const unsignedAmount = isNegative ? amount.slice(1) : amount;
  const [wholePart, fractionPart = ""] = unsignedAmount.split(".");
  const fraction = fractionPart
    .replace(/0+$/, "")
    .padEnd(MIN_FRACTION_DIGITS, "0");
  const groupedWhole = wholePart.replace(THOUSANDS_GROUPS, ",");
  return `${isNegative ? "-" : ""}${groupedWhole}.${fraction}`;
}

export function formatMoney(money: Money): string {
  return `${formatAmount(money.amount)} ${money.currency}`;
}

const timeFormatter = new Intl.DateTimeFormat("en-US", {
  dateStyle: "medium",
  timeStyle: "short",
});

export function formatTimestamp(isoTimestamp: string): string {
  return timeFormatter.format(new Date(isoTimestamp));
}

const RELATIVE_STEPS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["second", 60],
  ["minute", 60],
  ["hour", 24],
  ["day", 7],
  ["week", 4.35],
  ["month", 12],
  ["year", Number.POSITIVE_INFINITY],
];

const relativeFormatter = new Intl.RelativeTimeFormat("en-US", {
  numeric: "auto",
  style: "short",
});

export function formatRelative(
  isoTimestamp: string,
  now: number = Date.now(),
): string {
  let elapsed = (new Date(isoTimestamp).getTime() - now) / 1000;
  for (const [unit, unitsInNext] of RELATIVE_STEPS) {
    if (Math.abs(elapsed) < unitsInNext) {
      return relativeFormatter.format(Math.round(elapsed), unit);
    }
    elapsed /= unitsInNext;
  }
  return formatTimestamp(isoTimestamp);
}
