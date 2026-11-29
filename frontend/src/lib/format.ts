import type { Money } from "@/lib/types";

const MIN_FRACTION_DIGITS = 2;
const THOUSANDS_GROUPS = /\B(?=(\d{3})+(?!\d))/g;
// Chilean pesos have no cents, so CLP amounts show whole pesos only.
const WHOLE_UNIT_CURRENCIES: ReadonlySet<string> = new Set(["CLP"]);

// es-CL style: "." groups thousands and "," marks decimals (1.234.567,50).
export function formatAmount(amount: string, currency?: string): string {
  const isNegative = amount.startsWith("-");
  const unsignedAmount = isNegative ? amount.slice(1) : amount;
  const [wholePart, fractionPart = ""] = unsignedAmount.split(".");
  if (currency && WHOLE_UNIT_CURRENCIES.has(currency)) {
    const rounded = Math.round(Number(unsignedAmount)).toString();
    const sign = isNegative && rounded !== "0" ? "-" : "";
    return `${sign}${rounded.replace(THOUSANDS_GROUPS, ".")}`;
  }
  const fraction = fractionPart
    .replace(/0+$/, "")
    .padEnd(MIN_FRACTION_DIGITS, "0");
  const groupedWhole = wholePart.replace(THOUSANDS_GROUPS, ".");
  return `${isNegative ? "-" : ""}${groupedWhole},${fraction}`;
}

export function formatMoney(money: Money): string {
  return `${formatAmount(money.amount, money.currency)} ${money.currency}`;
}

const timeFormatter = new Intl.DateTimeFormat("es-CL", {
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

const relativeFormatter = new Intl.RelativeTimeFormat("es-CL", {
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
