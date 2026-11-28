"use client";

import { type SubmitEvent, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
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
    <form onSubmit={onSubmit} className={`${CARD_CLASS} flex flex-col gap-3`}>
      <h3 className="font-medium">Sube tus estados de cuenta</h3>
      <label htmlFor={bankFieldId} className="text-sm">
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
      <label htmlFor={fileFieldId} className="text-sm">
        Estados de cuenta en PDF
      </label>
      <input
        id={fileFieldId}
        type="file"
        accept="application/pdf,.pdf"
        multiple
        disabled={isSending}
        onChange={(event) => onFiles(event.target.files)}
        className="text-sm file:mr-3 file:rounded-full file:border file:border-ink file:bg-canvas file:px-4 file:py-2 file:font-medium file:text-ink file:text-sm"
      />
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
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
