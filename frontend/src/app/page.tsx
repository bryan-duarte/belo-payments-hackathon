import Image from "next/image";
import Link from "next/link";
import { Wordmark } from "@/components/brand/Wordmark";
import {
  BookmarkIcon,
  CalendarIcon,
  CardIcon,
  ChatIcon,
  CheckIcon,
  ChevronDownIcon,
  InboxIcon,
  LinkIcon,
  PlayIcon,
  SearchIcon,
  SlidersIcon,
} from "@/components/landing/icons";
import { LandingFooter } from "@/components/landing/LandingFooter";
import { ProductCluster } from "@/components/landing/ProductCluster";
import {
  BODY_CLASS,
  CONTAINER_CLASS,
  DISPLAY_CLASS,
  H2_CLASS,
  H3_CLASS,
  LANDING_GHOST_CLASS,
  LANDING_LINK_CLASS,
  LANDING_PRIMARY_CLASS,
  SOFT_CARD_CLASS,
} from "@/components/landing/styles";

// Public landing page. Static marketing content; the console lives under /calendar.

const NAV_LINKS = [
  { label: "Features", href: "#features" },
  { label: "How it works", href: "#how-it-works" },
  { label: "Security", href: "#security" },
  { label: "FAQ", href: "#faq" },
];

const FEATURES = [
  {
    Icon: ChatIcon,
    title: "Bills from WhatsApp and Gmail",
    body: "Forward a bill on WhatsApp or let it arrive by email. The agent reads the payee, the amount and the due date.",
  },
  {
    Icon: CalendarIcon,
    title: "A calendar of every payment",
    body: "Bills, card statements, subscription charges and research runs, each with a planned pay day and a status.",
  },
  {
    Icon: PlayIcon,
    title: "Scheduled agents",
    body: "Bill runs prepare a Belo payment order. Research runs search the web for discounts on what you already buy.",
  },
  {
    Icon: InboxIcon,
    title: "One inbox for every run",
    body: "Each run gets a thread. Steer a running agent, stop it, or answer when it needs a statement password.",
  },
  {
    Icon: BookmarkIcon,
    title: "Financial memory",
    body: "Habits, merchants, subscriptions and banks learned from your statements. Add, edit or delete any of it.",
  },
  {
    Icon: SearchIcon,
    title: "Discount research",
    body: "The agent searches the web for offers on the merchants you pay, and saves the ones worth a look.",
  },
];

const STEPS = [
  {
    title: "Connect Belo and Gmail",
    body: "Sign in with Belo, connect your email and pick your banks.",
  },
  {
    title: "Set your rules",
    body: "Choose what the agent may pay without asking, and the most it may ever pay.",
  },
  {
    title: "Bills arrive",
    body: "By WhatsApp or Gmail. The agent reads each one and puts it on your calendar.",
  },
  {
    title: "Pay from Belo",
    body: "The agent prepares the Belo order. You approve if needed and mark it paid.",
  },
];

const CONTROLS = [
  {
    Icon: SlidersIcon,
    title: "Risk rules",
    body: "You set what the agent may pay without asking, the most it may ever pay, and your monthly and daily limits.",
  },
  {
    Icon: CheckIcon,
    title: "Approvals",
    body: "Anything over your limits waits in Approvals. Nothing moves until you approve it.",
  },
  {
    Icon: LinkIcon,
    title: "Tamper-proof history",
    body: "Each action is hashed and linked to the one before, and the history shows a chain verified check.",
  },
  {
    Icon: CardIcon,
    title: "Belo OAuth permissions",
    body: "You connect Belo through its own sign-in and grant Read and operate. Reconnect or review it any time.",
  },
];

const FAQS = [
  {
    q: "Does the agent move money on its own?",
    a: "Every payment goes to your rules first. Under your pay without asking limit it can go ahead, above it the payment waits for your approval, and blocked counterparties are never paid. For bills, the agent prepares a Belo payment order and you mark it paid.",
  },
  {
    q: "How does it connect to my Belo account?",
    a: "Through Belo's own sign-in. You grant access once, and you can review or reconnect it from the Belo account page in the console.",
  },
  {
    q: "What happens with my statement passwords?",
    a: "When a bank statement is locked, the agent asks you for its password in the inbox. It keeps the password for that bank's next statements.",
  },
  {
    q: "Do I need WhatsApp?",
    a: "No. Bills can also arrive through Gmail. WhatsApp is one more way to forward a bill and talk to the agent.",
  },
];

export default function LandingPage() {
  return (
    <>
      <header className="sticky top-0 z-20 border-mist border-b bg-porcelain">
        <div
          className={`${CONTAINER_CLASS} flex h-16 items-center justify-between gap-4 lg:h-[76px]`}
        >
          <Link href="/" className={`${LANDING_LINK_CLASS} text-inkstone`}>
            <Wordmark />
          </Link>
          <nav aria-label="Sections" className="hidden md:block">
            <ul className="flex gap-8">
              {NAV_LINKS.map((link) => (
                <li key={link.href}>
                  <a
                    href={link.href}
                    className={`${LANDING_LINK_CLASS} font-medium text-base text-inkstone transition-colors hover:text-slate`}
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className={`${LANDING_GHOST_CLASS} hidden min-h-10! px-5! text-[15px]! sm:inline-flex`}
            >
              Sign in
            </Link>
            <Link
              href="/calendar"
              className={`${LANDING_PRIMARY_CLASS} min-h-10! px-5! text-[15px]!`}
            >
              Open the console
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="overflow-x-clip pt-12 pb-4 sm:pt-16">
          <div className={`${CONTAINER_CLASS} text-center`}>
            <p className="eyebrow">For Belo accounts</p>
            <h1 className={`${DISPLAY_CLASS} mx-auto mt-4 max-w-[960px]`}>
              Your bills, paid on time from Belo
            </h1>
            <p className="mx-auto mt-6 max-w-[600px] text-[17px] text-slate leading-[1.5]">
              Forward a bill on WhatsApp or let it land in Gmail. An agent plans
              the payment, checks it against your rules and prepares the Belo
              order.
            </p>
            <div className="mt-8 flex flex-wrap justify-center gap-3">
              <Link href="/calendar" className={LANDING_PRIMARY_CLASS}>
                Open the console
              </Link>
              <Link href="/login" className={LANDING_GHOST_CLASS}>
                Sign in
              </Link>
            </div>
            <ProductCluster />
          </div>
        </section>

        <section
          id="features"
          className={`${CONTAINER_CLASS} scroll-mt-20 py-16 lg:py-24`}
        >
          <div className="text-center">
            <p className="eyebrow">What it does</p>
            <h2 className={`${H2_CLASS} mt-3`}>
              Bills in, payments planned, you in control
            </h2>
          </div>
          <ul className="mt-12 grid gap-x-8 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ Icon, title, body }) => (
              <li key={title}>
                <Icon className="size-6 text-violet" />
                <h3 className={`${H3_CLASS} mt-5`}>{title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section
          id="how-it-works"
          className={`${CONTAINER_CLASS} scroll-mt-20 py-16`}
        >
          <div className="grid items-center gap-8 md:grid-cols-2">
            <div>
              <p className="eyebrow">How it works</p>
              <h2 className={`${H2_CLASS} mt-3`}>
                Four steps from bill to paid
              </h2>
              <p className={`${BODY_CLASS} mt-4 max-w-[440px]`}>
                Every bill lands on one calendar with a planned pay day, so you
                see what leaves your Belo account and when.
              </p>
            </div>
            <div className="relative aspect-video overflow-hidden rounded-[36px] border border-mist">
              <Image
                src="/images/calendar-planes.webp"
                alt=""
                fill
                sizes="(min-width: 768px) 536px, 100vw"
                className="object-cover"
              />
            </div>
          </div>
          <ol className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((step, i) => (
              <li key={step.title} className={SOFT_CARD_CLASS}>
                <p className="font-bold text-smoke text-sm tabular-nums tracking-[0.075em]">
                  {String(i + 1).padStart(2, "0")}
                </p>
                <h3 className={`${H3_CLASS} mt-5`}>{step.title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section
          id="security"
          className={`${CONTAINER_CLASS} scroll-mt-20 py-16 lg:py-24`}
        >
          <div className="text-center">
            <p className="eyebrow">Security and control</p>
            <h2 className={`${H2_CLASS} mt-3`}>
              You decide what the agent may pay
            </h2>
          </div>
          <div className="mt-12 grid gap-6 lg:grid-cols-[5fr_7fr]">
            <div className="relative aspect-[4/3] overflow-hidden rounded-[36px] border border-mist lg:aspect-auto lg:min-h-full">
              <Image
                src="/images/trust-rings.webp"
                alt=""
                fill
                sizes="(min-width: 1024px) 440px, 100vw"
                className="object-cover"
              />
            </div>
            <ul className="grid gap-6 sm:grid-cols-2">
              {CONTROLS.map(({ Icon, title, body }) => (
                <li key={title} className={SOFT_CARD_CLASS}>
                  <Icon className="size-6 text-violet" />
                  <h3 className={`${H3_CLASS} mt-5`}>{title}</h3>
                  <p className={`${BODY_CLASS} mt-2`}>{body}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section
          id="faq"
          className={`${CONTAINER_CLASS} scroll-mt-20 pt-8 pb-20 lg:pb-24`}
        >
          <div className="text-center">
            <p className="eyebrow">FAQ</p>
            <h2 className={`${H2_CLASS} mt-3`}>Questions</h2>
          </div>
          <div className="mx-auto mt-10 flex max-w-[720px] flex-col gap-3">
            {FAQS.map((item, i) => (
              <details
                key={item.q}
                open={i === 0}
                className="group rounded-2xl bg-cloud"
              >
                <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 rounded-2xl px-6 py-4 font-medium text-base text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet [&::-webkit-details-marker]:hidden">
                  {item.q}
                  <ChevronDownIcon className="size-5 shrink-0 text-slate group-open:rotate-180" />
                </summary>
                <p className={`${BODY_CLASS} px-6 pb-5`}>{item.a}</p>
              </details>
            ))}
          </div>
        </section>
      </main>

      <LandingFooter />
    </>
  );
}
