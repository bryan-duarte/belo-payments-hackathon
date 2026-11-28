"use client";

import { ERROR_CLASS, PRIMARY_BUTTON_CLASS } from "@/components/console/styles";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import { api } from "@/lib/api";
import type { OnboardingView } from "@/lib/onboardingTypes";

type Props = { formId: string; onView: (view: OnboardingView) => void };

export function RetryCard({ formId, onView }: Props) {
  const { isSending, error, send } = useFormSend(onView);

  return (
    <div className="flex flex-col items-start gap-2">
      <button
        type="button"
        disabled={isSending}
        onClick={() =>
          void send(
            () => api.answerForm(formId, { kind: "retry" }),
            () => "No pude reintentar. Intenta otra vez.",
          )
        }
        className={PRIMARY_BUTTON_CLASS}
      >
        {isSending ? "Reintentando..." : "Reintentar"}
      </button>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </div>
  );
}
