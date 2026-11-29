"use client";

import { type SubmitEvent, useState } from "react";
import { PasswordHints } from "@/components/console/PasswordHints";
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
import { api } from "@/lib/api";
import type { SenderPasswordHint } from "@/lib/ledgerTypes";
import type { OnboardingView, PasswordForm } from "@/lib/onboardingTypes";

const PASSWORD_MAX_LENGTH = 128;

type Props = {
  formId: string;
  form: PasswordForm;
  onView: (view: OnboardingView) => void;
};

export function PasswordCard({ formId, form, onView }: Props) {
  const [password, setPassword] = useState("");
  const { isSending, error, send } = useFormSend(onView);
  const inputId = `password-${formId}`;

  function answer(value: string | null, skip: boolean) {
    // The value lives only in this state: never in the URL or in a log.
    setPassword("");
    return send(
      () => api.answerForm(formId, { kind: "password", password: value, skip }),
      () => "No pude enviar la clave. Intenta otra vez.",
    );
  }

  function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (password.trim()) void answer(password, false);
  }

  return (
    <form onSubmit={onSubmit} className={ACTIVE_CARD_CLASS}>
      <FormCardHeader
        icon="lock"
        title={`Clave del estado de cuenta de ${form.bank_name}`}
      />
      <PasswordHints bankName={form.bank_name} hints={passwordHints(form)} />
      <div className={FIELD_CLASS}>
        <label htmlFor={inputId} className={LABEL_CLASS}>
          Clave del PDF de {form.bank_name}
        </label>
        <input
          id={inputId}
          type="password"
          autoComplete="off"
          maxLength={PASSWORD_MAX_LENGTH}
          disabled={isSending}
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          className={INPUT_CLASS}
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
          disabled={isSending || !password.trim()}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSending ? "Abriendo..." : "Abrir estados de cuenta"}
        </button>
        {form.allow_skip && (
          <button
            type="button"
            disabled={isSending}
            onClick={() => void answer(null, true)}
            className={GHOST_BUTTON_CLASS}
          >
            Omitir este banco
          </button>
        )}
      </div>
    </form>
  );
}

/** Forms saved before per-sender hints carry only `hint` and `expected_format`. */
function passwordHints(form: PasswordForm): SenderPasswordHint[] {
  if (form.hints && form.hints.length > 0) return form.hints;
  if (!form.hint && !form.expected_format) return [];
  return [
    {
      sender: "",
      sender_name: null,
      rule: form.hint,
      expected_format: form.expected_format,
    },
  ];
}
