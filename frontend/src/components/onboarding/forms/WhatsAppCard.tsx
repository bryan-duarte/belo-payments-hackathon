"use client";

import { useCallback, useEffect, useState } from "react";
import {
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { BeloMcpConnect } from "@/components/onboarding/forms/BeloMcpConnect";
import {
  ACTIVE_CARD_CLASS,
  FormCardHeader,
} from "@/components/onboarding/forms/FormCard";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import {
  PoweredByKapso,
  WhatsAppConnect,
} from "@/components/whatsapp/WhatsAppConnect";
import { api } from "@/lib/api";
import type { OnboardingView, WhatsAppForm } from "@/lib/onboardingTypes";
import type { BeloConnection, WhatsAppState } from "@/lib/types";

type Props = {
  formId: string;
  form: WhatsAppForm;
  onView: (view: OnboardingView) => void;
};

const SEND_ERROR = "No pude seguir con el siguiente paso. Intenta otra vez.";

/** WhatsApp is handled once it is connected or the person said "Ahora no". */
type WhatsAppChoice = { phone: string | null } | null;

/**
 * Last onboarding step: WhatsApp and the Belo MCP, both optional. The step ends
 * by itself only when both are connected; otherwise "Terminar" ends it once
 * WhatsApp is handled, so connecting WhatsApp never hides the Belo block.
 */
export function WhatsAppCard({ formId, form, onView }: Props) {
  const { isSending, error, send } = useFormSend(onView);
  const [whatsapp, setWhatsapp] = useState<WhatsAppChoice>(null);
  const [isBeloConnected, setIsBeloConnected] = useState(false);
  const [hasFinished, setHasFinished] = useState(false);

  const finish = useCallback(
    (phone: string | null) => {
      setHasFinished(true);
      void send(
        () =>
          api.answerForm(formId, {
            kind: "whatsapp_phone",
            phone,
            skip: phone === null,
          }),
        () => SEND_ERROR,
      );
    },
    [formId, send],
  );

  const onBeloLoaded = useCallback(
    (connection: BeloConnection) =>
      setIsBeloConnected(connection.status === "connected"),
    [],
  );

  useEffect(() => {
    if (whatsapp !== null && isBeloConnected && !hasFinished) {
      finish(whatsapp.phone);
    }
  }, [whatsapp, isBeloConnected, hasFinished, finish]);

  function connected(state: WhatsAppState) {
    setWhatsapp({ phone: state.phone });
  }

  return (
    <section className={ACTIVE_CARD_CLASS} aria-label="Conecta tu WhatsApp">
      <FormCardHeader
        icon="phone"
        title={
          form.optional
            ? "Conecta tu WhatsApp (opcional)"
            : "Conecta tu WhatsApp"
        }
        subtitle="Mándame boletas y estados de cuenta por WhatsApp, como a un contacto más."
      />
      <WhatsAppConnect
        showBenefits
        onConnected={connected}
        secondaryAction={
          form.optional &&
          whatsapp === null && (
            <button
              type="button"
              disabled={isSending}
              onClick={() => setWhatsapp({ phone: null })}
              className={GHOST_BUTTON_CLASS}
            >
              Ahora no
            </button>
          )
        }
      />
      {error && (
        <p role="alert" className="text-sm text-inkstone">
          {error}
        </p>
      )}
      <BeloMcpConnect onLoaded={onBeloLoaded} />
      {whatsapp !== null && (
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={isSending}
            onClick={() => finish(whatsapp.phone)}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isSending ? "Terminando..." : "Terminar"}
          </button>
          {!isBeloConnected && (
            <p className="text-[13px] text-slate">
              Puedes conectar Belo ahora o después.
            </p>
          )}
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-smoke">
          Puedes conectarlos o cambiarlos después en Ajustes.
        </p>
        <PoweredByKapso />
      </div>
    </section>
  );
}
