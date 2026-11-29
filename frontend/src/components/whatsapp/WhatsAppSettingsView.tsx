"use client";

import { useState } from "react";
import {
  PAGE_HEADING_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import {
  BenefitList,
  PoweredByKapso,
  WhatsAppConnect,
} from "@/components/whatsapp/WhatsAppConnect";
import type { WhatsAppLinkStatus, WhatsAppState } from "@/lib/types";

const HERO_TITLE_CLASS =
  "max-w-[560px] font-display text-[22px] font-semibold leading-[1.3] tracking-[-0.02em] text-inkstone";
const HERO_TEXT_CLASS = "max-w-[520px] text-[15px] leading-[1.6] text-slate";
const PILL_CLASS =
  "inline-flex items-center whitespace-nowrap rounded-full px-3 py-1 text-xs font-medium";

const STATUS_LABELS: Record<WhatsAppLinkStatus, string> = {
  active: "Conectado",
  pending: "Esperando activación",
  disconnected: "No conectado",
};

// Status tones follow the DESIGN.md console status table.
const STATUS_TAG_CLASS: Record<WhatsAppLinkStatus, string> = {
  active: "bg-inkstone text-white",
  pending: "border border-violet text-violet",
  disconnected: "bg-cloud text-inkstone",
};

const HOW_IT_WORKS = [
  {
    title: "Escribe tu número",
    text: "El WhatsApp desde el que vas a mandar tus documentos.",
  },
  {
    title: "Envía tu código",
    text: "Abres el chat con Kalendium y mandas el código de 6 caracteres. Dura 15 minutos.",
  },
  {
    title: "Listo, manda tus PDF",
    text: "Reenvía boletas y estados de cuenta cuando quieras. Te avisamos en la Bandeja.",
  },
];

const HERO_COPY: Record<WhatsAppLinkStatus, { title: string; text: string }> = {
  disconnected: {
    title: "Manda tus boletas y estados de cuenta por WhatsApp",
    text: "Conecta tu número y reenvía tus PDF al chat de Kalendium. El agente los lee, los pone en tu calendario y aprende de tus finanzas. Es opcional.",
  },
  pending: {
    title: "Falta un paso: envía tu código desde WhatsApp",
    text: "Apenas llegue tu mensaje, tu número queda conectado y esta página cambia sola.",
  },
  active: {
    title: "Tu WhatsApp está conectado",
    text: "Reenvía tus boletas y estados de cuenta en PDF al chat de Kalendium. Los verás en la Bandeja y en tu calendario.",
  },
};

export function WhatsAppSettingsView() {
  const [status, setStatus] = useState<WhatsAppLinkStatus | null>(null);
  const hero = status ? HERO_COPY[status] : null;

  function onStateChange(state: WhatsAppState) {
    setStatus(state.status);
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className={PAGE_HEADING_CLASS}>WhatsApp</h1>
        {status && (
          <span className={`${PILL_CLASS} ${STATUS_TAG_CLASS[status]}`}>
            {STATUS_LABELS[status]}
          </span>
        )}
      </div>
      <section className="flex max-w-[720px] flex-col gap-5">
        {hero && (
          <div className="flex flex-col gap-2">
            <h2 className={HERO_TITLE_CLASS}>{hero.title}</h2>
            <p className={HERO_TEXT_CLASS}>{hero.text}</p>
          </div>
        )}
        <WhatsAppConnect manage onStateChange={onStateChange} />
        <PoweredByKapso />
      </section>
      <section className="flex flex-col gap-5">
        <h2 className={SECTION_HEADING_CLASS}>Qué ganas al conectarlo</h2>
        <BenefitList />
      </section>
      {status !== "active" && (
        <section className="flex flex-col gap-5">
          <h2 className={SECTION_HEADING_CLASS}>Cómo funciona la conexión</h2>
          <ol className="grid gap-6 md:grid-cols-3">
            {HOW_IT_WORKS.map((step, index) => (
              <li key={step.title} className="flex gap-3">
                <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-inkstone text-xs font-medium text-white tabular-nums">
                  {index + 1}
                </span>
                <div className="flex flex-col gap-1 text-sm leading-[1.5]">
                  <span className="font-medium text-inkstone">
                    {step.title}
                  </span>
                  <span className="text-slate">{step.text}</span>
                </div>
              </li>
            ))}
          </ol>
        </section>
      )}
      <p className="max-w-[640px] text-[13px] text-slate leading-[1.5]">
        Kalendium usa Kapso para hablar con WhatsApp. Solo leemos los PDF que
        llegan al chat conectado; nunca respondemos desde tu número propio.
      </p>
    </div>
  );
}
