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
import { api } from "@/lib/api";
import type { OnboardingView } from "@/lib/onboardingTypes";

const MAX_FILES = 12;

type Props = {
  formId: string;
  bankOptions: string[];
  onView: (view: OnboardingView) => void;
  onCancel?: () => void;
};

function fileSummary(files: File[]): string {
  if (files.length === 0) return "Ningún archivo elegido";
  if (files.length === 1) return files[0].name;
  return `${files.length} archivos elegidos`;
}

export function UploadCard({ formId, bankOptions, onView, onCancel }: Props) {
  const [bank, setBank] = useState(bankOptions[0] ?? "");
  const [files, setFiles] = useState<File[]>([]);
  const { isSending, error, setError, send } = useFormSend(onView);
  const bankFieldId = `upload-bank-${formId}`;
  const fileFieldId = `upload-files-${formId}`;

  function onFiles(selected: FileList | null) {
    const chosen = Array.from(selected ?? []);
    if (chosen.length > MAX_FILES) {
      setError(`Sube hasta ${MAX_FILES} PDF a la vez.`);
      setFiles([]);
      return;
    }
    setError(null);
    setFiles(chosen);
  }

  function onSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!bank.trim() || files.length === 0) return;
    void send(
      () => api.uploadStatements(bank.trim(), files),
      () => "No pude subir los PDF. Intenta otra vez.",
    );
  }

  return (
    <form onSubmit={onSubmit} className={ACTIVE_CARD_CLASS}>
      <FormCardHeader
        icon="file"
        title="Sube tus estados de cuenta"
        subtitle={`Hasta ${MAX_FILES} PDF a la vez.`}
      />
      <div className={FIELD_CLASS}>
        <label htmlFor={bankFieldId} className={LABEL_CLASS}>
          Banco
        </label>
        {bankOptions.length > 0 ? (
          <select
            id={bankFieldId}
            value={bank}
            disabled={isSending}
            onChange={(event) => setBank(event.target.value)}
            className={INPUT_CLASS}
          >
            {bankOptions.map((option) => (
              <option key={option} value={option}>
                {option}
              </option>
            ))}
          </select>
        ) : (
          <input
            id={bankFieldId}
            value={bank}
            disabled={isSending}
            onChange={(event) => setBank(event.target.value)}
            className={INPUT_CLASS}
          />
        )}
      </div>
      <div className={FIELD_CLASS}>
        <span id={`${fileFieldId}-label`} className={LABEL_CLASS}>
          Estados de cuenta en PDF
        </span>
        {/* The native file input shows browser-language text, so it stays hidden behind a Spanish label. */}
        <div className="flex flex-wrap items-center gap-3">
          <input
            id={fileFieldId}
            type="file"
            accept="application/pdf,.pdf"
            multiple
            disabled={isSending}
            aria-labelledby={`${fileFieldId}-label ${fileFieldId}-button`}
            onChange={(event) => onFiles(event.target.files)}
            className="peer sr-only"
          />
          <label
            id={`${fileFieldId}-button`}
            htmlFor={fileFieldId}
            className={`${GHOST_BUTTON_CLASS} cursor-pointer peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-violet peer-disabled:cursor-not-allowed peer-disabled:opacity-40`}
          >
            Elegir archivos
          </label>
          <span className="min-w-0 text-slate text-sm [overflow-wrap:anywhere]">
            {fileSummary(files)}
          </span>
        </div>
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className={ACTIONS_CLASS}>
        <button
          type="submit"
          disabled={isSending || !bank.trim() || files.length === 0}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSending ? "Subiendo..." : "Subir PDF"}
        </button>
        {onCancel && (
          <button
            type="button"
            disabled={isSending}
            onClick={onCancel}
            className={GHOST_BUTTON_CLASS}
          >
            Volver a los bancos
          </button>
        )}
      </div>
    </form>
  );
}
