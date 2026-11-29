import { KalendiumMark } from "@/components/brand/KalendiumMark";
import { FileIcon } from "./icons";

// Hero visual: a WhatsApp bill, the payment calendar and the Belo order it produced,
// layered as product panels. Sample content only; nothing here is fetched.

const PANEL_CLASS = "rounded-2xl bg-porcelain shadow-float";

const ROWS = [
  {
    day: "3 dic",
    payee: "Luz Enel",
    amount: "32.450 CLP",
    status: "Lista para pagar",
    ready: true,
  },
  {
    day: "6 dic",
    payee: "Aguas Andinas",
    amount: "18.900 CLP",
    status: "Programada",
    ready: false,
  },
  {
    day: "10 dic",
    payee: "Estado de cuenta tarjeta Santander",
    amount: "284.300 CLP",
    status: "Programada",
    ready: false,
  },
];

const ORDER: [string, string][] = [
  ["payee", "Enel"],
  ["amount", "32450"],
  ["currency", "CLP"],
  ["due", "2026-12-05"],
  ["rules", "dentro de tus límites"],
  ["status", "ready_to_pay"],
];

export function ProductCluster() {
  return (
    <figure
      aria-label="Vista previa: una cuenta enviada por WhatsApp, el calendario de pagos y la orden de pago en Belo"
      className="relative grid w-full gap-4 text-left sm:grid-cols-2 lg:block lg:h-[520px]"
    >
      <PhonePanel />
      <CalendarPanel />
      <OrderPanel />
    </figure>
  );
}

function PhonePanel() {
  return (
    <div
      className={`${PANEL_CLASS} relative z-[2] flex flex-col gap-2.5 p-4 lg:absolute lg:top-[112px] lg:left-0 lg:w-[272px]`}
    >
      <div className="flex items-center gap-2 border-mist border-b pb-3 font-bold text-[13px] text-inkstone">
        <span className="grid size-8 place-items-center rounded-full bg-cloud">
          <KalendiumMark className="size-4" />
        </span>
        Agente de cuentas
        <span className="ml-auto font-medium text-smoke">WhatsApp</span>
      </div>
      <p className="ml-auto flex w-[78%] items-center gap-2 rounded-xl bg-graphite px-3 py-2.5 font-medium text-[13px] text-white">
        <FileIcon className="size-4 shrink-0" />
        enel-nov.pdf
      </p>
      <p className="w-[82%] rounded-xl bg-cloud px-3 py-2.5 text-[13px] text-inkstone leading-[1.45]">
        Listo. Enel, 32.450 CLP, vence el 5 dic. Planifiqué el pago para el 3
        dic.
      </p>
      <p className="w-[82%] rounded-xl bg-cloud px-3 py-2.5 text-[13px] text-inkstone leading-[1.45]">
        Cumple tus reglas, así que la orden en Belo está lista.
      </p>
      <p className="ml-auto rounded-xl bg-inkstone px-3 py-2.5 font-medium text-[13px] text-white">
        Perfecto, gracias
      </p>
    </div>
  );
}

function CalendarPanel() {
  return (
    <div
      className={`${PANEL_CLASS} relative z-[1] p-5 sm:order-last sm:col-span-2 sm:p-6 lg:absolute lg:top-[48px] lg:left-[216px] lg:w-[600px] lg:pl-[88px]`}
    >
      <div className="flex items-center justify-between gap-3">
        <p className="font-display font-semibold text-inkstone text-xl tracking-[-0.01em]">
          Diciembre 2026
        </p>
        <span className="rounded-full bg-cloud px-3 py-1 font-medium text-inkstone text-xs">
          Este mes
        </span>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-[1.6fr_1fr]">
        <div className="rounded-xl bg-cloud p-3">
          <p className="text-slate text-xs">CLP disponible</p>
          <p className="font-display font-semibold text-inkstone text-xl tabular-nums">
            1.240.500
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
          <p className="text-slate text-xs">Esperándote</p>
          <p className="font-display font-semibold text-inkstone text-xl tabular-nums">
            2
          </p>
          <p className="text-slate text-xs">1 aprobación, 1 clave</p>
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
      className={`${PANEL_CLASS} relative z-0 px-6 py-5 font-mono text-[13px] text-graphite leading-[1.7] lg:absolute lg:top-0 lg:right-0 lg:w-[420px] lg:pl-[64px]`}
    >
      <p className="mb-1 font-sans text-slate text-xs">Orden de pago en Belo</p>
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
