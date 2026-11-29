import Link from "next/link";
import { DotMatrix } from "@/components/brand/DotMatrix";
import { Wordmark } from "@/components/brand/Wordmark";
import { CONTAINER_CLASS, LANDING_LINK_CLASS } from "./styles";

// A month of days: three bills paid so far, and today in violet.
const FOOTER_MONTH = ["..k....", "..k....", "k...a..", ".......", "......."];

const COLUMNS = [
  {
    title: "Product",
    links: [
      { label: "Calendar", href: "/calendar" },
      { label: "Inbox", href: "/inbox" },
      { label: "Approvals", href: "/approvals" },
      { label: "Memory", href: "/memories" },
    ],
  },
  {
    title: "Control",
    links: [
      { label: "Risk rules", href: "/rules" },
      { label: "History", href: "/history" },
      { label: "Webhooks", href: "/webhooks" },
      { label: "Belo account", href: "/belo" },
    ],
  },
  {
    title: "Account",
    links: [
      { label: "Sign in", href: "/login" },
      { label: "Open the console", href: "/calendar" },
      { label: "FAQ", href: "#faq" },
    ],
  },
];

export function LandingFooter() {
  return (
    <footer className="bg-obsidian text-white">
      <div className={`${CONTAINER_CLASS} py-14 lg:py-16`}>
        <div className="grid gap-10 md:grid-cols-[1.4fr_repeat(3,1fr)]">
          <div className="max-w-[300px]">
            <Wordmark tone="dark" />
            <p className="mt-4 text-ash text-sm leading-[1.6]">
              An agent that plans and pays your bills from your Belo account,
              inside the limits you set.
            </p>
            <DotMatrix
              pattern={FOOTER_MONTH}
              fills={{ a: "var(--color-violet-on-dark)" }}
              trackOpacity={0.22}
              className="mt-8 h-14 w-auto text-white"
            />
          </div>
          {COLUMNS.map((column) => (
            <nav key={column.title} aria-label={column.title}>
              <h2 className="eyebrow text-smoke!">{column.title}</h2>
              <ul className="mt-4 flex flex-col gap-3">
                {column.links.map((link) => (
                  <li key={link.label}>
                    <Link
                      href={link.href}
                      className={`${LANDING_LINK_CLASS} font-medium text-[15px] text-white transition-colors hover:text-ash`}
                    >
                      {link.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>
        <p className="mt-12 border-graphite border-t pt-6 text-ash text-sm">
          Works with your Belo account in USD, ARS and USDT.
        </p>
      </div>
    </footer>
  );
}
