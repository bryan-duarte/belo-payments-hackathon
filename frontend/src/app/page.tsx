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
  { label: "Funciones", href: "#features" },
  { label: "Cómo funciona", href: "#how-it-works" },
  { label: "Seguridad", href: "#security" },
  { label: "Preguntas", href: "#faq" },
];

const FEATURES = [
  {
    Icon: ChatIcon,
    title: "Cuentas desde WhatsApp y Gmail",
    body: "Reenvía una cuenta por WhatsApp o deja que llegue por correo. El agente lee a quién pagar, el monto y el vencimiento.",
  },
  {
    Icon: CalendarIcon,
    title: "Un calendario con todos tus pagos",
    body: "Cuentas, estados de cuenta de tarjetas, cobros de suscripciones e investigaciones, cada uno con un día de pago planificado y un estado.",
  },
  {
    Icon: PlayIcon,
    title: "Agentes programados",
    body: "Las ejecuciones de cuentas preparan una orden de pago en Belo. Las de investigación buscan descuentos en la web para lo que ya compras.",
  },
  {
    Icon: InboxIcon,
    title: "Una bandeja para cada ejecución",
    body: "Cada ejecución tiene su hilo. Guía al agente mientras trabaja, detenlo o respóndele cuando necesite la clave de un estado de cuenta.",
  },
  {
    Icon: BookmarkIcon,
    title: "Memoria financiera",
    body: "Hábitos, comercios, suscripciones y bancos aprendidos de tus estados de cuenta. Puedes agregar, editar o borrar cualquiera.",
  },
  {
    Icon: SearchIcon,
    title: "Búsqueda de descuentos",
    body: "El agente busca ofertas en la web para los comercios que pagas y guarda las que valen la pena.",
  },
];

const STEPS = [
  {
    title: "Conecta Belo y Gmail",
    body: "Inicia sesión con Belo, conecta tu correo y elige tus bancos.",
  },
  {
    title: "Define tus reglas",
    body: "Elige qué puede pagar el agente sin preguntarte y el máximo que puede pagar.",
  },
  {
    title: "Llegan las cuentas",
    body: "Por WhatsApp o Gmail. El agente lee cada una y la pone en tu calendario.",
  },
  {
    title: "Paga desde Belo",
    body: "El agente prepara la orden en Belo. Tú la apruebas si hace falta y la marcas como pagada.",
  },
];

const CONTROLS = [
  {
    Icon: SlidersIcon,
    title: "Reglas de riesgo",
    body: "Tú defines qué puede pagar el agente sin preguntarte, el máximo que puede pagar y tus límites mensual y diario.",
  },
  {
    Icon: CheckIcon,
    title: "Aprobaciones",
    body: "Todo lo que supera tus límites espera en Aprobaciones. Nada se mueve hasta que lo apruebes.",
  },
  {
    Icon: LinkIcon,
    title: "Historial a prueba de alteraciones",
    body: "Cada acción tiene un hash enlazado a la anterior, y el historial muestra que la cadena está verificada.",
  },
  {
    Icon: CardIcon,
    title: "Permisos OAuth de Belo",
    body: "Conectas Belo con su propio inicio de sesión y das permiso de lectura y operación. Puedes revisarlo o reconectarlo cuando quieras.",
  },
];

const FAQS = [
  {
    q: "¿El agente mueve dinero por su cuenta?",
    a: "Cada pago pasa primero por tus reglas. Bajo tu límite de pago sin preguntar puede seguir; sobre ese límite, el pago espera tu aprobación, y nunca se paga a una contraparte bloqueada. Para las cuentas, el agente prepara una orden de pago en Belo y tú la marcas como pagada.",
  },
  {
    q: "¿Cómo se conecta a mi cuenta Belo?",
    a: "Con el inicio de sesión de Belo. Das acceso una vez y puedes revisarlo o reconectarlo desde la página de tu cuenta Belo en la consola.",
  },
  {
    q: "¿Qué pasa con las claves de mis estados de cuenta?",
    a: "Cuando un estado de cuenta viene con clave, el agente te la pide en la bandeja. La guarda para los próximos estados de cuenta de ese banco.",
  },
  {
    q: "¿Necesito WhatsApp?",
    a: "No. Las cuentas también pueden llegar por Gmail. WhatsApp es una forma más de reenviar una cuenta y hablar con el agente.",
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
              <Eyebrow>Para cuentas Belo</Eyebrow>
              <h1 className={`${DISPLAY_CLASS} mt-5`}>
                Tus cuentas, pagadas a tiempo desde Belo
                <span className="text-violet">.</span>
              </h1>
              <p className="mt-6 max-w-[500px] text-pretty text-[18px] text-slate leading-[1.55]">
                Reenvía una cuenta por WhatsApp o deja que llegue a Gmail. Un
                agente planifica el pago, lo revisa contra tus reglas y prepara
                la orden en Belo.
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

        <section id="features" className={`${CONTAINER_CLASS} scroll-mt-28`}>
          <SectionHeader
            eyebrow="Qué hace"
            title="Llegan las cuentas, se planifican los pagos y tú decides"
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
            eyebrow="Cómo funciona"
            title="Cuatro pasos de la cuenta al pago"
            body="Cada cuenta llega a un solo calendario con un día de pago planificado, para que veas qué sale de tu cuenta Belo y cuándo."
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
            eyebrow="Seguridad y control"
            title="Tú decides qué puede pagar el agente"
            body="Tus reglas se aplican antes de cada pago, y todo lo que supera tus límites te espera."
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
