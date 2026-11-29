"use client";

import { type SubmitEvent, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import {
  ACTIONS_CLASS,
  ACTIVE_CARD_CLASS,
  FIELD_CLASS,
  FormCardHeader,
  LABEL_CLASS,
} from "@/components/onboarding/forms/FormCard";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import { ApiError, api } from "@/lib/api";
import type { OnboardingView, WhatsAppForm } from "@/lib/onboardingTypes";

const HTTP_CONFLICT = 409;
const HTTP_UNPROCESSABLE = 422;
const PHONE_MAX_LENGTH = 32;

type Props = {
  formId: string;
  form: WhatsAppForm;
  onView: (view: OnboardingView) => void;
};

function phoneErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === HTTP_UNPROCESSABLE) {
    return "Revisa el número: usa el formato +56912345678.";
  }
  if (error instanceof ApiError && error.status === HTTP_CONFLICT) {
    return "Otra cuenta ya registró ese número.";
  }
  return "No pude guardar tu WhatsApp. Intenta otra vez.";
}

export function WhatsAppCard({ formId, form, onView }: Props) {
  const [phone, setPhone] = useState("");
  const { isSending, error, send } = useFormSend(onView);
  const phoneFieldId = `whatsapp-${formId}`;

  function answer(value: string | null, skip: boolean) {
    return send(
      () =>
        api.answerForm(formId, { kind: "whatsapp_phone", phone: value, skip }),
      phoneErrorMessage,
    );
  }

  function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (phone.trim()) void answer(phone.trim(), false);
  }

  return (
    <form onSubmit={onSubmit} className={ACTIVE_CARD_CLASS}>
      <FormCardHeader
        icon="phone"
        title={form.optional ? "Tu WhatsApp (opcional)" : "Tu WhatsApp"}
        subtitle={`Manda tus estados de cuenta en PDF al ${form.sandbox_number} y los leo por ti.`}
      />
      <div className={FIELD_CLASS}>
        <label htmlFor={phoneFieldId} className={LABEL_CLASS}>
          Tu número de WhatsApp
        </label>
        <input
          id={phoneFieldId}
          type="tel"
          autoComplete="tel"
          placeholder="+56912345678"
          maxLength={PHONE_MAX_LENGTH}
          disabled={isSending}
          value={phone}
          onChange={(event) => setPhone(event.target.value)}
          className={`${INPUT_CLASS} max-w-[320px]`}
        />
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className={ACTIONS_CLASS}>
        <button
          type="submit"
          disabled={isSending || !phone.trim()}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSending ? "Guardando..." : "Guardar WhatsApp"}
        </button>
        {form.optional && (
          <button
            type="button"
            disabled={isSending}
            onClick={() => void answer(null, true)}
            className={GHOST_BUTTON_CLASS}
          >
            Ahora no
          </button>
        )}
      </div>
    </form>
  );
}
