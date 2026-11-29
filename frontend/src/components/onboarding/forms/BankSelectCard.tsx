"use client";

import { type SubmitEvent, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PILL_TOGGLE_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import {
  ACTIONS_CLASS,
  ACTIVE_CARD_CLASS,
  FIELD_CLASS,
  FormCardHeader,
  LABEL_CLASS,
} from "@/components/onboarding/forms/FormCard";
import { UploadCard } from "@/components/onboarding/forms/UploadCard";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import { api } from "@/lib/api";
import type { BankSelectForm, OnboardingView } from "@/lib/onboardingTypes";

const MAX_BANKS = 6;
const BANK_NAME_MAX_LENGTH = 64;

type Props = {
  formId: string;
  form: BankSelectForm;
  onView: (view: OnboardingView) => void;
};

export function BankSelectCard({ formId, form, onView }: Props) {
  const [options, setOptions] = useState(form.options);
  const [chosen, setChosen] = useState<string[]>([]);
  const [otherBank, setOtherBank] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const { isSending, error, setError, send } = useFormSend(onView);
  const otherFieldId = `other-bank-${formId}`;
  const isFull = chosen.length >= MAX_BANKS;

  function toggle(bank: string) {
    setError(null);
    setChosen((current) =>
      current.includes(bank)
        ? current.filter((name) => name !== bank)
        : [...current, bank],
    );
  }

  function addOther() {
    const name = otherBank.trim();
    if (!name || isFull) return;
    if (!options.includes(name)) setOptions((current) => [...current, name]);
    if (!chosen.includes(name)) setChosen((current) => [...current, name]);
    setOtherBank("");
  }

  function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (chosen.length === 0) return;
    void send(
      () => api.answerForm(formId, { kind: "bank_select", banks: chosen }),
      () => "No pude guardar tus bancos. Intenta otra vez.",
    );
  }

  if (isUploading) {
    return (
      <UploadCard
        formId={formId}
        bankOptions={chosen.length > 0 ? chosen : options}
        onView={onView}
        onCancel={() => setIsUploading(false)}
      />
    );
  }

  return (
    <form onSubmit={onSubmit} className={ACTIVE_CARD_CLASS}>
      <FormCardHeader
        icon="bank"
        title="¿Con qué bancos tienes tarjeta?"
        subtitle={`Elige hasta ${MAX_BANKS}.`}
      />
      <fieldset className="flex flex-wrap gap-2" disabled={isSending}>
        <legend className="sr-only">Bancos</legend>
        {options.map((bank) => {
          const isChosen = chosen.includes(bank);
          return (
            <button
              key={bank}
              type="button"
              aria-pressed={isChosen}
              disabled={!isChosen && isFull}
              onClick={() => toggle(bank)}
              className={PILL_TOGGLE_CLASS}
            >
              {bank}
            </button>
          );
        })}
      </fieldset>
      {form.allow_other && (
        <div className={FIELD_CLASS}>
          <label htmlFor={otherFieldId} className={LABEL_CLASS}>
            Otro banco
          </label>
          <div className="flex gap-2">
            <input
              id={otherFieldId}
              value={otherBank}
              maxLength={BANK_NAME_MAX_LENGTH}
              disabled={isSending || isFull}
              onChange={(event) => setOtherBank(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  addOther();
                }
              }}
              className={INPUT_CLASS}
            />
            <button
              type="button"
              disabled={isSending || isFull || !otherBank.trim()}
              onClick={addOther}
              className={GHOST_BUTTON_CLASS}
            >
              Agregar
            </button>
          </div>
        </div>
      )}
      {isFull && (
        <p className="text-slate text-sm">
          Puedes elegir hasta {MAX_BANKS} bancos.
        </p>
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className={ACTIONS_CLASS}>
        <button
          type="submit"
          disabled={isSending || chosen.length === 0}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSending ? "Guardando..." : "Continuar"}
        </button>
        {form.allow_upload && (
          <button
            type="button"
            disabled={isSending}
            onClick={() => setIsUploading(true)}
            className={GHOST_BUTTON_CLASS}
          >
            Prefiero subir los PDF
          </button>
        )}
      </div>
    </form>
  );
}
