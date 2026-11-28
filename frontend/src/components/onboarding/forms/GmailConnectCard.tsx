"use client";

import { useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import { ApiError, api } from "@/lib/api";
import type { OnboardingView } from "@/lib/onboardingTypes";

const HTTP_CONFLICT = 409;

type Props = { formId: string; onView: (view: OnboardingView) => void };

export function GmailConnectCard({ formId, onView }: Props) {
  const { isSending, error, setError, send } = useFormSend(onView);
  const [isRedirecting, setIsRedirecting] = useState(false);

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
    <div className={`${CARD_CLASS} flex flex-col gap-3`}>
      <h3 className="font-medium">Conecta tu Gmail</h3>
      <p className="text-muted text-sm">
        Solo leo los correos de tus bancos para encontrar tus estados de cuenta.
      </p>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          disabled={isBusy}
          onClick={() => void connect()}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isRedirecting ? "Abriendo Google..." : "Conectar Gmail"}
        </button>
        <button
          type="button"
          disabled={isBusy}
          onClick={() => void answer(false)}
          className={GHOST_BUTTON_CLASS}
        >
          Ahora no
        </button>
      </div>
    </div>
  );
}
