"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, Suspense, useEffect, useState } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { NavIcon, type NavIconName } from "@/components/console/NavIcon";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import { api, signOut, tokenStore } from "@/lib/api";
import { formatAmount } from "@/lib/format";
import type { AccountBalance, BeloConnection, CurrentUser } from "@/lib/types";

const LOGIN_PATH = "/login";
export const BALANCES_CHANGED_EVENT = "kalendium:balances-changed";
const ONBOARDING_PATH = "/onboarding";

type BadgeKey = "inbox" | "approvals";

type NavItem = {
  href: string;
  label: string;
  icon: NavIconName;
  badge?: BadgeKey;
};

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: "Hoy",
    items: [
      { href: "/calendar", label: "Calendario", icon: "calendar" },
      { href: "/inbox", label: "Bandeja", icon: "inbox", badge: "inbox" },
      {
        href: "/approvals",
        label: "Aprobaciones",
        icon: "approvals",
        badge: "approvals",
      },
    ],
  },
  {
    label: "Agentes",
    items: [{ href: "/history", label: "Historial", icon: "history" }],
  },
  {
    label: "Control",
    items: [
      { href: "/rules", label: "Reglas", icon: "rules" },
      { href: "/memories", label: "Memoria", icon: "memory" },
    ],
  },
  {
    label: "Tus datos",
    items: [
      { href: "/transactions", label: "Movimientos", icon: "transactions" },
      { href: "/statements", label: "Extractos", icon: "statements" },
    ],
  },
  {
    label: "Ajustes",
    items: [
      { href: "/whatsapp", label: "WhatsApp", icon: "whatsapp" },
      { href: "/webhooks", label: "Webhooks", icon: "webhooks" },
      { href: "/belo", label: "Cuenta Belo", icon: "belo" },
    ],
  },
];

type Badges = Record<BadgeKey, number>;

// Screens that lay out their own full-width panes. Every other screen sits in a centered column.
// Decided by route, not by CSS :has(), because Next keeps hidden copies of earlier routes in the DOM.
const WIDE_SECTIONS = ["/calendar", "/inbox"];

function isWideSection(pathname: string | null): boolean {
  return WIDE_SECTIONS.some((href) => isCurrentSection(pathname, href));
}

const NAV_LINK_CLASS =
  "flex min-h-9 shrink-0 items-center gap-3 whitespace-nowrap rounded-lg px-3 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-violet";

function isCurrentSection(pathname: string | null, href: string): boolean {
  if (pathname === null) return false;
  return pathname === href || pathname.startsWith(`${href}/`);
}

function navLinkClass(isCurrent: boolean): string {
  const tone = isCurrent
    ? "bg-cloud font-medium text-inkstone [&>svg]:text-violet"
    : "text-slate hover:bg-cloud hover:text-inkstone";
  return `${NAV_LINK_CLASS} ${tone}`;
}

function CountBadge({ count, label }: { count: number; label: string }) {
  if (count === 0) return null;
  return (
    <span className="ml-auto inline-flex min-w-5 items-center justify-center rounded-full bg-inkstone px-1.5 font-bold text-[11px] text-white leading-5">
      {count}
      <span className="sr-only"> {label}</span>
    </span>
  );
}

function NavLinks({
  pathname,
  badges,
}: {
  pathname: string | null;
  badges: Badges;
}) {
  return (
    <nav
      aria-label="Consola"
      className="relative -mx-4 flex gap-1 overflow-x-auto px-4 md:mx-0 md:flex-col md:gap-5 md:overflow-visible md:px-0"
    >
      {NAV_GROUPS.map((group) => (
        <div key={group.label} className="flex gap-1 md:flex-col">
          <p className="eyebrow hidden px-3 pb-1 md:block">{group.label}</p>
          {group.items.map((item) => {
            const isCurrent = isCurrentSection(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={isCurrent ? "page" : undefined}
                className={navLinkClass(isCurrent)}
              >
                <NavIcon name={item.icon} />
                {item.label}
                {item.badge ? (
                  <CountBadge count={badges[item.badge]} label="esperándote" />
                ) : null}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}

function CurrentNavLinks({ badges }: { badges: Badges }) {
  return <NavLinks pathname={usePathname()} badges={badges} />;
}

function BeloCard({
  connection,
  balances,
}: {
  connection: BeloConnection | null;
  balances: AccountBalance[] | null;
}) {
  if (connection === null) {
    return (
      <div
        aria-busy="true"
        className="h-28 animate-pulse rounded-xl bg-cloud"
      />
    );
  }
  if (connection.status !== "connected") {
    const label =
      connection.status === "needs_reconnect"
        ? "Belo necesita reconectarse"
        : "Belo no está conectado";
    return (
      <Link
        href="/belo"
        className="flex flex-col gap-1 rounded-xl bg-cloud p-3 text-sm transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-violet"
      >
        <span className="font-medium">{label}</span>
        <span className="text-slate text-xs">
          Conéctalo para pagar tus cuentas
        </span>
      </Link>
    );
  }
  const main =
    balances?.find((balance) => balance.currency === "CLP") ??
    balances?.find((balance) => balance.currency === "USD");
  const others = (balances ?? []).filter((balance) => balance !== main);
  return (
    <Link
      href="/belo"
      className="flex flex-col gap-2 rounded-xl bg-cloud p-3 transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-violet"
    >
      <span className="flex items-center gap-1.5 text-slate text-xs">
        <span aria-hidden className="size-1.5 rounded-full bg-inkstone" />
        Belo conectado
      </span>
      {main ? (
        <span className="flex flex-col">
          <span className="text-slate text-xs">{main.currency} disponible</span>
          <span className="font-bold text-xl tabular-nums">
            {formatAmount(main.available, main.currency)}
          </span>
        </span>
      ) : null}
      {others.length > 0 ? (
        <dl className="flex flex-col gap-0.5 text-xs">
          {others.map((balance) => (
            <div key={balance.account_id} className="flex justify-between">
              <dt className="text-slate">{balance.currency}</dt>
              <dd className="tabular-nums">
                {formatAmount(balance.available, balance.currency)}
              </dd>
            </div>
          ))}
        </dl>
      ) : null}
    </Link>
  );
}

const DEMO_HOLDER_NAME = "Camila Rojas";

function displayName(user: CurrentUser): string {
  if (user.is_demo) return DEMO_HOLDER_NAME;
  return user.nickname ? `@${user.nickname}` : user.email;
}

/** "CR" for "Camila Rojas"; the first two letters of a nickname or an email. */
function initials(user: CurrentUser): string {
  const words = displayName(user)
    .split(/[\s@._-]+/)
    .map((word) => word.replace(/[^\p{L}]/gu, ""))
    .filter(Boolean);
  const letters =
    user.is_demo && words.length > 1
      ? words[0][0] + words[1][0]
      : (words[0] ?? "").slice(0, 2);
  return letters.toUpperCase() || "U";
}

function UserRow({ user }: { user: CurrentUser | null }) {
  return (
    <div className="flex items-center gap-3 px-1">
      <span
        aria-hidden
        className="inline-flex size-9 shrink-0 items-center justify-center rounded-full bg-cloud font-bold text-xs"
      >
        {user ? initials(user) : ""}
      </span>
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="truncate font-medium text-sm">
          {user ? displayName(user) : ""}
        </span>
        <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5">
          {user?.is_demo && <SimulatedBadge />}
          <button
            type="button"
            onClick={signOut}
            className="w-fit whitespace-nowrap text-left text-slate text-xs transition-colors hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
          >
            Cerrar sesión
          </button>
        </span>
      </span>
    </div>
  );
}

export function ConsoleShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [isSignedIn, setIsSignedIn] = useState(false);
  const [badges, setBadges] = useState<Badges>({ inbox: 0, approvals: 0 });
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [connection, setConnection] = useState<BeloConnection | null>(null);
  const [balances, setBalances] = useState<AccountBalance[] | null>(null);

  useEffect(() => {
    const hasToken = tokenStore.get() !== null;
    if (!hasToken) {
      router.replace(LOGIN_PATH);
      return;
    }
    let isCancelled = false;
    api
      .onboarding()
      .then((view) => {
        if (isCancelled) return;
        if (view.status !== "completed") {
          router.replace(ONBOARDING_PATH);
          return;
        }
        setIsSignedIn(true);
      })
      // If the check fails, the console still opens.
      .catch(() => {
        if (!isCancelled) setIsSignedIn(true);
      });
    return () => {
      isCancelled = true;
    };
  }, [router]);

  useEffect(() => {
    if (!isSignedIn) return;
    let isCancelled = false;
    api
      .me()
      .then((me) => !isCancelled && setUser(me))
      .catch(() => {});
    api
      .beloConnection()
      .then((value) => !isCancelled && setConnection(value))
      .catch(() => {});
    api
      .accounts()
      .then((value) => !isCancelled && setBalances(value))
      .catch(() => !isCancelled && setBalances([]));
    return () => {
      isCancelled = true;
    };
  }, [isSignedIn]);

  useEffect(() => {
    if (!isSignedIn) return;
    function reloadBalances() {
      api
        .accounts()
        .then(setBalances)
        .catch(() => undefined);
    }
    window.addEventListener(BALANCES_CHANGED_EVENT, reloadBalances);
    return () =>
      window.removeEventListener(BALANCES_CHANGED_EVENT, reloadBalances);
  }, [isSignedIn]);

  // Refresh the badge counts and the Belo balance when the user moves between sections.
  // biome-ignore lint/correctness/useExhaustiveDependencies: pathname is the refresh trigger
  useEffect(() => {
    if (!isSignedIn) return;
    let isCancelled = false;
    Promise.all([
      api.inbox().catch(() => null),
      api.operations("pending_approval").catch(() => null),
      api.accounts().catch(() => null),
    ]).then(([inbox, pending, accounts]) => {
      if (isCancelled) return;
      if (accounts) setBalances(accounts);
      setBadges({
        inbox: inbox?.counts.needs_you ?? 0,
        approvals: pending?.length ?? 0,
      });
    });
    return () => {
      isCancelled = true;
    };
  }, [isSignedIn, pathname]);

  return (
    <div
      hidden={!isSignedIn}
      className="min-h-screen flex-col md:flex-row [&:not([hidden])]:flex"
    >
      <aside className="flex min-w-0 shrink-0 flex-col gap-5 border-mist border-b px-4 py-4 md:sticky md:top-0 md:h-screen md:w-60 md:gap-6 md:overflow-y-auto md:border-r md:border-b-0 md:py-6">
        <div className="flex items-center justify-between gap-3">
          <Link
            href="/calendar"
            aria-label="Ir al inicio de la consola (Calendario)"
            className="px-3 focus-visible:outline-2 focus-visible:outline-violet"
          >
            <Wordmark />
          </Link>
          {/* On phones the account block at the bottom of the side nav is hidden. */}
          <button
            type="button"
            onClick={signOut}
            className="inline-flex min-h-10 items-center rounded-full px-3 text-slate text-sm transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet md:hidden"
          >
            Cerrar sesión
          </button>
        </div>
        <Suspense fallback={<NavLinks pathname={null} badges={badges} />}>
          <CurrentNavLinks badges={badges} />
        </Suspense>
        <div className="mt-auto hidden flex-col gap-4 md:flex">
          <BeloCard connection={connection} balances={balances} />
          <UserRow user={user} />
        </div>
      </aside>
      <main className="min-w-0 flex-1">
        {isWideSection(pathname) ? (
          children
        ) : (
          <div className="mx-auto w-full max-w-[1120px] px-5 py-8 md:px-12 md:py-10">
            {children}
          </div>
        )}
      </main>
    </div>
  );
}
