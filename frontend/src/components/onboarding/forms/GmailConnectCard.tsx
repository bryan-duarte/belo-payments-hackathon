"use client";

import { useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import {
  ACTIONS_CLASS,
  ACTIVE_CARD_CLASS,
  FormCardHeader,
} from "@/components/onboarding/forms/FormCard";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import { ApiError, api } from "@/lib/api";
import { useIsDemo } from "@/lib/demo";
import type { OnboardingView } from "@/lib/onboardingTypes";

const HTTP_CONFLICT = 409;

type Props = { formId: string; onView: (view: OnboardingView) => void };

export function GmailConnectCard({ formId, onView }: Props) {
  const { isSending, error, setError, send } = useFormSend(onView);
  const [isRedirecting, setIsRedirecting] = useState(false);
  const isDemo = useIsDemo() === true;

  function answer(connected: boolean) {
    return send(
      () => api.answerForm(formId, { kind: "gmail_connect", connected }),
      () => "No pude guardar tu respuesta. Intenta otra vez.",
    );
  }

  async function connect() {
    setIsRedirecting(true);
    setError(null);
    try {
      const started = await api.gmailConnect();
      window.location.assign(started.redirect_url);
    } catch (connectError) {
      setIsRedirecting(false);
      const isAlreadyConnected =
        connectError instanceof ApiError &&
        connectError.status === HTTP_CONFLICT;
      if (isAlreadyConnected) {
        await answer(true);
        return;
      }
      setError("No pude abrir Google. Intenta otra vez.");
    }
  }

  const isBusy = isSending || isRedirecting;

  return (
    <div className={ACTIVE_CARD_CLASS}>
      {isDemo ? (
        <FormCardHeader
          icon="mail"
          title="Conecta el Gmail de demostración"
          badge={<SimulatedBadge />}
          subtitle="Usaré el correo ficticio de Camila Rojas, con seis meses de estados de cuenta de BCI, CMR y Banco Falabella. Tu Gmail real no se toca."
        />
      ) : (
        <FormCardHeader
          icon="mail"
          title="Conecta tu Gmail"
          subtitle="Solo leo los correos de tus bancos para encontrar tus estados de cuenta."
        />
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className={ACTIONS_CLASS}>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => void connect()}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isRedirecting
            ? "Abriendo Google..."
            : isDemo
              ? "Conectar Gmail simulado"
              : "Conectar Gmail"}
        </button>
        {/* The demo always reads the fictitious mailbox, so there is nothing to skip. */}
        {!isDemo && (
          <button
            type="button"
            disabled={isBusy}
            onClick={() => void answer(false)}
            className={GHOST_BUTTON_CLASS}
          >
            Ahora no
          </button>
        )}
      </div>
    </div>
  );
}
