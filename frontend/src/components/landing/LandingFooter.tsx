import Link from "next/link";
import { DotMatrix } from "@/components/brand/DotMatrix";
import { Wordmark } from "@/components/brand/Wordmark";
import { CONTAINER_CLASS, LANDING_LINK_CLASS } from "./styles";

// A month of days: three bills paid so far, and today in violet.
const FOOTER_MONTH = ["..k....", "..k....", "k...a..", ".......", "......."];

const COLUMNS = [
  {
    title: "Producto",
    links: [
      { label: "Calendario", href: "/calendar" },
      { label: "Bandeja", href: "/inbox" },
      { label: "Aprobaciones", href: "/approvals" },
      { label: "Memoria", href: "/memories" },
    ],
  },
  {
    title: "Control",
    links: [
      { label: "Reglas de riesgo", href: "/rules" },
      { label: "Historial", href: "/history" },
      { label: "Webhooks", href: "/webhooks" },
      { label: "Cuenta Belo", href: "/belo" },
    ],
  },
  {
    title: "Cuenta",
    links: [
      { label: "Iniciar sesión", href: "/login" },
      { label: "Abrir la consola", href: "/calendar" },
      { label: "Preguntas frecuentes", href: "#faq" },
    ],
  },
];

export function LandingFooter() {
  return (
    <footer className="bg-obsidian text-white">
      <div className={`${CONTAINER_CLASS} py-14 lg:py-16`}>
        <div className="grid gap-10 md:grid-cols-[1.4fr_repeat(3,1fr)]">
          <div className="max-w-[300px]">
            <Link
              href="/"
              aria-label="Ir al inicio de Kalendium"
              className="inline-flex rounded-md focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
            >
              <Wordmark tone="dark" />
            </Link>
            <p className="mt-4 text-ash text-sm leading-[1.6]">
              Un agente que planifica y paga tus cuentas desde tu cuenta Belo,
              dentro de los límites que tú defines.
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
          Funciona con tu cuenta Belo en CLP, USD y USDT.
        </p>
      </div>
    </footer>
  );
}
