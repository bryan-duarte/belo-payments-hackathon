"use client";

import { usePathname, useSearchParams } from "next/navigation";

// Detail views can be opened from several sections. The link carries the page the user came
// from in `from`, so the detail's Volver returns there instead of to a fixed parent.

const FROM_PARAM = "from";

const SECTION_BACK_LABELS: Record<string, string> = {
  calendar: "Volver al calendario",
  inbox: "Volver a la bandeja",
  approvals: "Volver a Aprobaciones",
  history: "Volver al historial",
  rules: "Volver a Reglas",
  memories: "Volver a Memoria",
  transactions: "Volver a Movimientos",
  statements: "Volver a Extractos",
  webhooks: "Volver a Webhooks",
  belo: "Volver a Cuenta Belo",
};

export type BackTarget = { href: string; label: string; section: string };

/** Adds the return path to an internal link. */
export function withFrom(href: string, from: string | null): string {
  if (!from) return href;
  const separator = href.includes("?") ? "&" : "?";
  return `${href}${separator}${FROM_PARAM}=${encodeURIComponent(from)}`;
}

/** Reads `from` and returns where Volver should go, or null when it is missing or not a console page. */
export function backTarget(from: string | null): BackTarget | null {
  // Only same-site paths: "/x", never "//host" or a full URL.
  if (!from || !from.startsWith("/") || from.startsWith("//")) return null;
  const section = from.slice(1).split(/[/?#]/)[0];
  const label = SECTION_BACK_LABELS[section];
  return label ? { href: from, label, section } : null;
}

export function useBackTarget(): BackTarget | null {
  return backTarget(useSearchParams().get(FROM_PARAM));
}

/** The current path with its query, to pass as `from`. */
export function useCurrentPath(): string {
  const pathname = usePathname();
  const query = useSearchParams().toString();
  return query ? `${pathname}?${query}` : pathname;
}
