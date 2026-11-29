"use client";

import { GHOST_BUTTON_CLASS } from "@/components/console/styles";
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
import type { WhatsAppState } from "@/lib/types";

type Props = {
  formId: string;
  form: WhatsAppForm;
  onView: (view: OnboardingView) => void;
};

const SEND_ERROR = "No pude seguir con el siguiente paso. Intenta otra vez.";

/**
 * Optional onboarding step: the WhatsApp connection workflow (benefits, number,
 * activation code) inside the form card. Connecting answers the form; "Ahora no" skips it.
 */
export function WhatsAppCard({ formId, form, onView }: Props) {
  const { isSending, error, send } = useFormSend(onView);

  function finish(state: WhatsAppState) {
    void send(
      () =>
        api.answerForm(formId, {
          kind: "whatsapp_phone",
          phone: state.phone,
          skip: false,
        }),
      () => SEND_ERROR,
    );
  }

  function skip() {
    void send(
      () =>
        api.answerForm(formId, {
          kind: "whatsapp_phone",
          phone: null,
          skip: true,
        }),
      () => SEND_ERROR,
    );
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
        onConnected={finish}
        secondaryAction={
          form.optional && (
            <button
              type="button"
              disabled={isSending}
              onClick={skip}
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
      <BeloMcpConnect />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-smoke">
          Puedes conectarlos o cambiarlos después en Ajustes.
        </p>
        <PoweredByKapso />
      </div>
    </section>
  );
}
