import Image from "next/image";
import { ChatIcon, FileIcon } from "./icons";

// Hero visual: a WhatsApp bill, the payment calendar and the Belo order it produced,
// layered as product panels. Sample content only; nothing here is fetched.

const PANEL_CLASS = "rounded-2xl border border-mist bg-porcelain shadow-float";

const ROWS = [
  {
    day: "Dec 3",
    payee: "Edesur electricity",
    amount: "21,500 ARS",
    status: "Ready to pay",
    ready: true,
  },
  {
    day: "Dec 6",
    payee: "Netflix",
    amount: "12.99 USD",
    status: "Scheduled",
    ready: false,
  },
  {
    day: "Dec 10",
    payee: "Galicia card statement",
    amount: "184,300 ARS",
    status: "Scheduled",
    ready: false,
  },
];

const ORDER: [string, string][] = [
  ["payee", "Edesur"],
  ["amount", "21,500.00"],
  ["currency", "ARS"],
  ["due", "2026-12-05"],
  ["rules", "within limits"],
  ["status", "ready_to_pay"],
];

export function ProductCluster() {
  return (
    <figure
      aria-label="Preview: a bill sent on WhatsApp, the payment calendar and the Belo payment order"
      className="relative mx-auto mt-14 grid text-left w-full max-w-[1072px] gap-4 sm:grid-cols-2 lg:block lg:h-[520px]"
    >
      <Image
        src="/images/hero-flow.webp"
        alt=""
        width={1360}
        height={768}
        loading="eager"
        sizes="(min-width: 1024px) 880px, 140vw"
        className="pointer-events-none absolute -top-10 left-1/2 w-[140%] max-w-none -translate-x-1/2 select-none sm:w-full lg:top-8 lg:right-[-56px] lg:left-auto lg:w-[880px] lg:translate-x-0"
      />

      <PhonePanel />
      <CalendarPanel />
      <OrderPanel />
    </figure>
  );
}

function PhonePanel() {
  return (
    <div
      className={`${PANEL_CLASS} relative z-[2] flex flex-col gap-2.5 p-4 lg:absolute lg:top-[100px] lg:left-0 lg:h-[410px] lg:w-[250px]`}
    >
      <div className="flex items-center gap-2 border-mist border-b pb-3 font-bold text-[13px] text-inkstone">
        <span className="grid size-8 place-items-center rounded-full bg-cloud">
          <ChatIcon className="size-4" />
        </span>
        Bills agent
        <span className="ml-auto font-medium text-smoke">WhatsApp</span>
      </div>
      <p className="ml-auto flex w-[78%] items-center gap-2 rounded-xl bg-graphite px-3 py-2.5 font-medium text-[13px] text-white">
        <FileIcon className="size-4 shrink-0" />
        edesur-nov.pdf
      </p>
      <p className="w-[82%] rounded-xl bg-cloud px-3 py-2.5 text-[13px] text-inkstone leading-[1.45]">
        Got it. Edesur, 21,500 ARS, due Dec 5. I planned the payment for Dec 3.
      </p>
      <p className="w-[82%] rounded-xl bg-cloud px-3 py-2.5 text-[13px] text-inkstone leading-[1.45]">
        It fits your rules, so the Belo order is ready.
      </p>
      <p className="ml-auto rounded-xl bg-inkstone px-3 py-2.5 font-medium text-[13px] text-white">
        Great, thanks
      </p>
    </div>
  );
}

function CalendarPanel() {
  return (
    <div
      className={`${PANEL_CLASS} relative z-[1] p-5 sm:order-last sm:col-span-2 sm:p-6 lg:absolute lg:top-10 lg:left-[200px] lg:h-[420px] lg:w-[580px] lg:pl-16`}
    >
      <div className="flex items-center justify-between gap-3">
        <p className="font-bold text-inkstone text-xl tracking-[0.075em]">
          December 2026
        </p>
        <span className="rounded-full bg-cloud px-3 py-1 font-medium text-inkstone text-xs">
          This month
        </span>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-[1.6fr_1fr]">
        <div className="rounded-xl bg-cloud p-3">
          <p className="text-slate text-xs">USD available</p>
          <p className="font-bold text-inkstone text-xl tabular-nums">
            1,240.50
          </p>
          <svg
            aria-hidden="true"
            viewBox="0 0 260 60"
            preserveAspectRatio="none"
            className="mt-1 h-10 w-full"
          >
            <path
              d="M0 48 L30 44 L60 46 L90 34 L120 38 L150 26 L180 30 L210 18 L240 22 L260 12"
              fill="none"
              stroke="var(--color-chart)"
              strokeWidth={2}
              vectorEffect="non-scaling-stroke"
            />
          </svg>
        </div>
        <div className="rounded-xl bg-cloud p-3">
          <p className="text-slate text-xs">Waiting for you</p>
          <p className="font-bold text-inkstone text-xl tabular-nums">2</p>
          <p className="text-slate text-xs">1 approval, 1 password</p>
        </div>
      </div>

      <ul className="mt-4">
        {ROWS.map((row) => (
          <li
            key={row.payee}
            className="flex items-center gap-3 border-mist border-t py-2.5 text-[13px] sm:text-sm"
          >
            <span className="w-12 shrink-0 text-smoke">{row.day}</span>
            <span
              aria-hidden="true"
              className={`size-1.5 shrink-0 rounded-full ${row.ready ? "bg-inkstone" : "border border-graphite"}`}
            />
            <span className="min-w-0 flex-1 truncate text-inkstone">
              {row.payee}
            </span>
            <span className="hidden text-inkstone tabular-nums sm:inline">
              {row.amount}
            </span>
            <span
              className={`shrink-0 rounded-full px-2.5 py-0.5 font-medium text-xs ${
                row.ready
                  ? "bg-inkstone text-white"
                  : "border border-graphite text-graphite"
              }`}
            >
              {row.status}
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function OrderPanel() {
  return (
    <div
      className={`${PANEL_CLASS} relative z-0 px-6 py-5 font-mono text-[13px] text-graphite leading-[1.7] lg:absolute lg:top-0 lg:right-0 lg:w-[340px] lg:pl-16`}
    >
      <p className="mb-1 font-sans text-slate text-xs">Belo payment order</p>
      <pre className="overflow-x-auto font-mono">
        {"{\n"}
        {ORDER.map(([key, value], i) => (
          <span key={key}>
            {"  "}
            <span className="text-slate">"{key}"</span>:{" "}
            <span className="text-inkstone">"{value}"</span>
            {i < ORDER.length - 1 ? ",\n" : "\n"}
          </span>
        ))}
        {"}"}
      </pre>
    </div>
  );
}
