import Image from "next/image";
import Link from "next/link";
import { DayRow } from "@/components/brand/DayRow";
import { Eyebrow } from "@/components/brand/Eyebrow";
import { Wordmark } from "@/components/brand/Wordmark";
import {
  BookmarkIcon,
  CardIcon,
  ChatIcon,
  CheckIcon,
  ChevronDownIcon,
  InboxIcon,
  LinkIcon,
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
  { label: "Cómo valida", href: "#how-it-works" },
  { label: "Tus reglas", href: "#security" },
  { label: "Qué aprende", href: "#learning" },
  { label: "Beneficios", href: "#benefits" },
  { label: "Preguntas", href: "#faq" },
];

// The payment path: the agent never pays directly, every request passes an exact rule check.
const STEPS = [
  {
    title: "Llega la cuenta",
    body: "Por Gmail o por WhatsApp, conectado con Kapso.",
  },
  {
    title: "El agente propone",
    body: "Arma una solicitud con monto, comercio y fecha.",
  },
  {
    title: "Validación exacta",
    body: "Cada regla se revisa contra tus montos, límites y comercios, sin interpretación.",
  },
  {
    title: "Solicitud en Belo",
    body: "Si pasa, se crea la solicitud de pago en Belo vía MCP. Nunca un pago directo.",
  },
  { title: "Tú apruebas", body: "Sin tu aprobación no se mueve ni un peso." },
];

const CONTROLS = [
  {
    Icon: SlidersIcon,
    title: "Monto máximo por pago",
    body: "Hasta cuánto puede proponer el agente por cada cuenta.",
  },
  {
    Icon: CheckIcon,
    title: "Límites diario y mensual",
    body: "Un techo para todo lo que sale de tu cuenta Belo.",
  },
  {
    Icon: CardIcon,
    title: "Comercios permitidos",
    body: "A quién se puede pagar y a quién nunca, aunque la cuenta parezca real.",
  },
  {
    Icon: LinkIcon,
    title: "Historial verificable",
    body: "Cada acción queda encadenada a la anterior con un hash, para que nada se altere.",
  },
];

// What Kalendium learns: onboarding sources plus the feedback loop.
const LEARNING = [
  {
    Icon: InboxIcon,
    title: "Tus cartolas",
    body: "Conectas Gmail y eliges tus bancos tradicionales. El agente extrae tus estados de cuenta y entiende tus hábitos, gustos y qué es normal en tu consumo.",
  },
  {
    Icon: BookmarkIcon,
    title: "Tu memoria financiera",
    body: "Lo que aprende queda guardado como memorias que puedes ver, editar o borrar.",
  },
  {
    Icon: ChatIcon,
    title: "Tus decisiones",
    body: "Cada aprobación, rechazo o comentario queda en su conocimiento interno y cambia lo que te propone después.",
  },
];

const BENEFITS = [
  {
    Icon: SearchIcon,
    title: "Promociones de tu banco",
    body: "En background busca descuentos y promociones para los servicios que usas seguido, según el banco que tienes.",
  },
  {
    Icon: InboxIcon,
    title: "Cuándo transferir",
    body: "Sabe cuándo recibes ingresos y cuándo sueles transferir. Te recomienda el día según tu flujo y el tipo de cambio.",
  },
  {
    Icon: CheckIcon,
    title: "Todo en tu calendario",
    body: "Cada pago, cartola, promoción vigente y recomendación aparece en su día.",
  },
];

const FAQS = [
  {
    q: "¿El agente paga así como así?",
    a: "No. El agente nunca ejecuta un pago directo. Genera una solicitud, la valida de forma exacta contra tus reglas y, si pasa, crea la solicitud de pago en Belo. El pago se ejecuta solo cuando tú lo apruebas.",
  },
  {
    q: "¿Qué pasa si el agente se equivoca?",
    a: "Si una regla no se cumple, la solicitud no se crea. Y aunque pase la validación, el pago espera tu aprobación. Cuando rechazas o comentas, el agente lo aprende.",
  },
  {
    q: "¿Kalendium tiene mi clave de Belo?",
    a: "No. Conectas Belo con su propio inicio de sesión y nuestros agentes usan el MCP de Belo con los permisos que diste. Puedes revisarlo o reconectarlo desde la consola.",
  },
  {
    q: "¿Qué lee de mi correo?",
    a: "Las cartolas de los bancos que eliges y las cuentas que te llegan. Cuando una cartola viene con clave, el agente te la pide en la bandeja y la guarda para las próximas.",
  },
  {
    q: "¿Necesito WhatsApp?",
    a: "No. Las cuentas también pueden llegar por Gmail. WhatsApp, conectado con Kapso, es una forma más de recibir cuentas y hablar con el agente.",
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
          <nav aria-label="Secciones" className="hidden md:block">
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
              Iniciar sesión
            </Link>
            <Link
              href="/calendar"
              className={`${LANDING_PRIMARY_CLASS} min-h-10! whitespace-nowrap px-5!`}
            >
              Abrir la consola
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
              <Eyebrow>Pagos con agentes, bajo tus reglas</Eyebrow>
              <h1 className={`${DISPLAY_CLASS} mt-5`}>
                Un agente que paga tus cuentas, dentro de tus reglas
                <span className="text-violet">.</span>
              </h1>
              <p className="mt-6 max-w-[500px] text-pretty text-[18px] text-slate leading-[1.55]">
                Tú pones los montos, límites y comercios. Kalendium propone cada
                pago, lo valida de forma exacta contra tus reglas y lo deja
                listo en Belo para que lo apruebes.
              </p>
              <div className="mt-10 flex flex-wrap gap-3">
                <Link
                  href="/calendar"
                  className={`${LANDING_PRIMARY_CLASS} min-h-13! px-7! text-base!`}
                >
                  Abrir la consola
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
                  Iniciar sesión
                </Link>
              </div>
            </div>
          </div>
          <div className={`${CONTAINER_CLASS} relative order-3 -mt-6 lg:mt-28`}>
            <ProductCluster />
          </div>
        </section>

        <section
          id="how-it-works"
          className={`${CONTAINER_CLASS} flex scroll-mt-28 flex-col gap-6`}
        >
          <ShowcaseCard
            eyebrow="Cómo valida"
            title="Del correo al pago, con un control en cada paso"
            body="El agente nunca paga directo. Cada cuenta se convierte en una solicitud que se valida de forma exacta contra tus reglas antes de llegar a Belo."
            image={{
              src: "/images/trust-rings.webp",
              width: 3312,
              height: 2480,
            }}
          />
          <ol className="grid gap-6 sm:grid-cols-2 lg:grid-cols-5">
            {STEPS.map((step, i) => (
              <li
                key={step.title}
                className={
                  i === 2
                    ? "rounded-[36px] bg-inkstone p-8 text-white [&_h3]:text-white [&_p]:text-mist"
                    : SOFT_CARD_CLASS
                }
              >
                <p className="flex items-center gap-3 font-display font-semibold text-sm tabular-nums">
                  {String(i + 1).padStart(2, "0")}
                  <DayRow
                    count={STEPS.length}
                    current={i}
                    className="h-2.5 w-auto"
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
          <SectionHeader
            eyebrow="Tus reglas"
            title="Reglas que se cumplen al peso"
            body="Tú configuras qué puede proponer el agente. Lo que no calza con tus reglas no llega a Belo."
          />
          <ul className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {CONTROLS.map(({ Icon, title, body }) => (
              <li key={title} className={SOFT_CARD_CLASS}>
                <Icon className="size-11 text-inkstone" />
                <h3 className={`${H3_CLASS} mt-5`}>{title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section id="learning" className={`${CONTAINER_CLASS} scroll-mt-28`}>
          <SectionHeader
            eyebrow="Qué aprende"
            title="Mientras más decides, mejor propone"
            body="Kalendium es un sistema activo. Parte leyendo tus cartolas para saber qué es normal en tu consumo y sigue aprendiendo de cada decisión."
          />
          <ul className="mt-14 grid gap-x-8 gap-y-12 sm:grid-cols-2 lg:grid-cols-3">
            {LEARNING.map(({ Icon, title, body }) => (
              <li key={title} className="max-w-[360px]">
                <Icon className="size-11 text-inkstone" />
                <h3 className={`${H3_CLASS} mt-5`}>{title}</h3>
                <p className={`${BODY_CLASS} mt-2`}>{body}</p>
              </li>
            ))}
          </ul>
        </section>

        <section
          id="benefits"
          className={`${CONTAINER_CLASS} flex scroll-mt-28 flex-col gap-6`}
        >
          <ShowcaseCard
            reverse
            eyebrow="Beneficios"
            title="Y además te ayuda a gastar menos"
            body="Con lo que sabe de ti, investiga en background para que ahorres y lo ordena todo en tu calendario."
            image={{
              src: "/images/calendar-planes.webp",
              width: 3840,
              height: 2160,
            }}
          />
          <ul className="grid gap-6 sm:grid-cols-3">
            {BENEFITS.map(({ Icon, title, body }) => (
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
          <SectionHeader eyebrow="Preguntas frecuentes" title="Preguntas" />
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
