"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, Suspense, useEffect, useState } from "react";
import { api, signOut, tokenStore } from "@/lib/api";

const LOGIN_PATH = "/login";
const ONBOARDING_PATH = "/onboarding";

const NAV_ITEMS = [
  { href: "/calendar", label: "Calendar" },
  { href: "/inbox", label: "Inbox" },
  { href: "/runs", label: "Runs" },
  { href: "/approvals", label: "Approvals" },
  { href: "/rules", label: "Rules" },
  { href: "/history", label: "History" },
  { href: "/memories", label: "Memory" },
  { href: "/webhooks", label: "Webhooks" },
  { href: "/belo", label: "Belo account" },
  { href: ONBOARDING_PATH, label: "Setup" },
];

const NAV_LINK_CLASS =
  "flex min-h-10 shrink-0 items-center whitespace-nowrap rounded-lg px-3 text-sm transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink";

function isCurrentSection(pathname: string | null, href: string): boolean {
  if (pathname === null) return false;
  return pathname === href || pathname.startsWith(`${href}/`);
}

function navLinkClass(isCurrent: boolean): string {
  const tone = isCurrent ? "bg-ink text-white" : "text-ink hover:bg-sunken";
  return `${NAV_LINK_CLASS} ${tone}`;
}

function NavLinks({ pathname }: { pathname: string | null }) {
  return (
    <nav
      aria-label="Console"
      className="-mx-4 flex gap-1 overflow-x-auto px-4 md:mx-0 md:flex-col md:overflow-visible md:px-0"
    >
      {NAV_ITEMS.map((item) => {
        const isCurrent = isCurrentSection(pathname, item.href);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={isCurrent ? "page" : undefined}
            className={navLinkClass(isCurrent)}
          >
            {item.label}
          </Link>
        );
      })}
    </nav>
  );
}

function CurrentNavLinks() {
  return <NavLinks pathname={usePathname()} />;
}

export function ConsoleShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [isSignedIn, setIsSignedIn] = useState(false);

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

  return (
    <div
      hidden={!isSignedIn}
      className="min-h-screen flex-col md:flex-row [&:not([hidden])]:flex"
    >
      <aside className="flex min-w-0 shrink-0 flex-col gap-6 border-line border-b px-4 py-5 md:w-56 md:border-r md:border-b-0">
        <Link
          href="/calendar"
          className="flex items-center gap-2 px-3 font-bold"
        >
          <span aria-hidden className="size-2 rounded-full bg-ink" />
          Belo Agent
        </Link>
        <Suspense fallback={<NavLinks pathname={null} />}>
          <CurrentNavLinks />
        </Suspense>
        <button
          type="button"
          onClick={signOut}
          className="mt-auto hidden min-h-10 items-center rounded-lg px-3 text-left text-muted text-sm transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-ink md:flex"
        >
          Sign out
        </button>
      </aside>
      <main className="mx-auto w-full min-w-0 max-w-4xl flex-1 px-5 py-8 md:px-10 has-[>[data-wide]]:max-w-none has-[>[data-wide]]:p-0">
        {children}
      </main>
    </div>
  );
}
