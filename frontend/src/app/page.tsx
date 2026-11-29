import Image from "next/image";
import Link from "next/link";
import { DayRow } from "@/components/brand/DayRow";
import { Eyebrow } from "@/components/brand/Eyebrow";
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

function SectionHeader({
  eyebrow,
  title,
  body,
}: {
  eyebrow: string;
  title: string;
  body?: string;
}) {
  return (
    <div className="max-w-[560px]">
      <Eyebrow>{eyebrow}</Eyebrow>
      <h2 className={`${H2_CLASS} mt-3`}>{title}</h2>
      {body && <p className={`${BODY_CLASS} mt-4`}>{body}</p>}
    </div>
  );
}

// A large Cloud card with the copy on one side and the image running to the card edge.
// The images have white backgrounds; multiply blends them into the Cloud tint.
function ShowcaseCard({
  eyebrow,
  title,
  body,
  image,
  reverse = false,
}: {
  eyebrow: string;
  title: string;
  body: string;
  image: { src: string; width: number; height: number };
  reverse?: boolean;
}) {
  return (
    <div
      className={`grid overflow-hidden rounded-[36px] bg-cloud lg:min-h-[520px] ${reverse ? "lg:grid-cols-[7fr_5fr]" : "lg:grid-cols-[5fr_7fr]"}`}
    >
      <div
        className={`flex flex-col justify-end p-8 sm:p-12 ${reverse ? "lg:order-last" : ""}`}
      >
        <SectionHeader eyebrow={eyebrow} title={title} body={body} />
      </div>
      <div className="relative aspect-[4/3] lg:aspect-auto">
        <Image
          src={image.src}
          alt=""
          fill
          loading="eager"
          sizes="(min-width: 1264px) 700px, (min-width: 1024px) 58vw, 100vw"
          className="object-cover mix-blend-multiply"
        />
      </div>
    </div>
  );
}

export default function LandingPage() {
  return (
    <>
      <header className="sticky top-0 z-20 bg-porcelain/85 backdrop-blur-md">
        <div
          className={`${CONTAINER_CLASS} grid h-16 grid-cols-[1fr_auto] items-center gap-4 md:grid-cols-[1fr_auto_1fr] lg:h-[72px]`}
        >
          <Link
            href="/"
            className={`${LANDING_LINK_CLASS} flex items-center self-center text-inkstone`}
          >
            <Wordmark />
          </Link>
          <nav aria-label="Sections" className="hidden md:block">
            <ul className="flex items-center gap-1">
              {NAV_LINKS.map((link) => (
                <li key={link.href}>
                  <a
                    href={link.href}
                    className={`${LANDING_LINK_CLASS} inline-flex h-9 items-center rounded-full px-4 font-medium text-[15px] text-slate transition-colors hover:bg-cloud hover:text-inkstone`}
                  >
                    {link.label}
                  </a>
                </li>
              ))}
            </ul>
          </nav>
          <div className="flex items-center justify-end gap-2">
            <Link
              href="/login"
              className={`${LANDING_LINK_CLASS} inline-flex h-10 items-center rounded-full px-4 font-medium text-[15px] text-inkstone transition-colors hover:bg-cloud max-sm:hidden`}
            >
              Sign in
            </Link>
            <Link
              href="/calendar"
              className={`${LANDING_PRIMARY_CLASS} min-h-10! whitespace-nowrap px-5!`}
            >
              Open the console
            </Link>
          </div>
        </div>
      </header>

      <main className="flex flex-col gap-24 pb-24 lg:gap-32 lg:pb-32">
        <section className="relative flex flex-col overflow-x-clip pt-16 lg:block lg:pt-24">
          <Image
            src="/images/hero-flow.webp"
            alt=""
            width={3840}
            height={2160}
            loading="eager"
            fetchPriority="high"
            sizes="(min-width: 1024px) max(1280px, 100vw), 100vw"
            className="pointer-events-none order-2 mt-10 h-auto w-full select-none max-lg:aspect-square max-lg:object-cover max-lg:object-right-top lg:absolute lg:mt-0 lg:top-0 lg:right-0 lg:w-[max(1280px,100vw)] lg:max-w-none lg:[mask-image:linear-gradient(to_bottom,black_80%,transparent)]"
          />
          <div className={`${CONTAINER_CLASS} relative order-1`}>
            <div className="max-w-[640px]">
              <Eyebrow>For Belo accounts</Eyebrow>
              <h1 className={`${DISPLAY_CLASS} mt-5`}>
                Your bills, paid on time from Belo
                <span className="text-violet">.</span>
              </h1>
              <p className="mt-6 max-w-[500px] text-pretty text-[18px] text-slate leading-[1.55]">
                Forward a bill on WhatsApp or let it land in Gmail. An agent
                plans the payment, checks it against your rules and prepares the
                Belo order.
              </p>
              <div className="mt-10 flex flex-wrap gap-3">
                <Link
                  href="/calendar"
                  className={`${LANDING_PRIMARY_CLASS} min-h-13! px-7! text-base!`}
                >
                  Open the console
                  <svg
                    aria-hidden="true"
                    viewBox="0 0 16 16"
                    className="size-4 transition-transform group-hover:translate-x-0.5"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth={1.8}
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M3 8h10M9 4l4 4-4 4" />
                  </svg>
                </Link>
                <Link
                  href="/login"
                  className={`${LANDING_GHOST_CLASS} min-h-13! px-7! text-base!`}
                >
                  Sign in
                </Link>
              </div>
            </div>
          </div>
          <div className={`${CONTAINER_CLASS} relative order-3 -mt-6 lg:mt-28`}>
            <ProductCluster />
          </div>
        </section>

        <section id="features" className={`${CONTAINER_CLASS} scroll-mt-28`}>
          <SectionHeader
            eyebrow="What it does"
            title="Bills in, payments planned, you in control"
          />
          <ul className="mt-14 grid gap-x-8 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map(({ Icon, title, body }) => (
              <li key={title} className="max-w-[360px]">
                <Icon className="size-11 text-inkstone" />
                <h3 className={`${H3_CLASS} mt-5`}>{title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section
          id="how-it-works"
          className={`${CONTAINER_CLASS} flex scroll-mt-28 flex-col gap-6`}
        >
          <ShowcaseCard
            eyebrow="How it works"
            title="Four steps from bill to paid"
            body="Every bill lands on one calendar with a planned pay day, so you see what leaves your Belo account and when."
            image={{
              src: "/images/calendar-planes.webp",
              width: 3840,
              height: 2160,
            }}
          />
          <ol className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((step, i) => (
              <li key={step.title} className={SOFT_CARD_CLASS}>
                <p className="flex items-center gap-3 font-display font-semibold text-smoke text-sm tabular-nums">
                  {String(i + 1).padStart(2, "0")}
                  <DayRow
                    count={STEPS.length}
                    current={i}
                    className="h-2.5 w-auto text-inkstone"
                  />
                </p>
                <h3 className={`${H3_CLASS} mt-5`}>{step.title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{step.body}</p>
              </li>
            ))}
          </ol>
        </section>

        <section
          id="security"
          className={`${CONTAINER_CLASS} flex scroll-mt-28 flex-col gap-6`}
        >
          <ShowcaseCard
            reverse
            eyebrow="Security and control"
            title="You decide what the agent may pay"
            body="Your rules run before every payment, and anything above your limits waits for you."
            image={{
              src: "/images/trust-rings.webp",
              width: 3312,
              height: 2480,
            }}
          />
          <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {CONTROLS.map(({ Icon, title, body }) => (
              <li key={title} className={SOFT_CARD_CLASS}>
                <Icon className="size-11 text-inkstone" />
                <h3 className={`${H3_CLASS} mt-5`}>{title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section
          id="faq"
          className={`${CONTAINER_CLASS} grid scroll-mt-28 gap-12 lg:grid-cols-[4fr_8fr] lg:gap-8`}
        >
          <SectionHeader eyebrow="FAQ" title="Questions" />
          <div className="flex flex-col gap-3">
            {FAQS.map((item, i) => (
              <details
                key={item.q}
                open={i === 0}
                className="group rounded-2xl bg-cloud"
              >
                <summary className="flex min-h-16 cursor-pointer list-none items-center justify-between gap-4 rounded-2xl px-6 py-4 font-medium text-base text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet [&::-webkit-details-marker]:hidden">
                  {item.q}
                  <ChevronDownIcon className="size-5 shrink-0 text-slate group-open:rotate-180" />
                </summary>
                <p className={`${BODY_CLASS} max-w-[640px] px-6 pb-6`}>
                  {item.a}
                </p>
              </details>
            ))}
          </div>
        </section>
      </main>

      <LandingFooter />
    </>
  );
}
