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
