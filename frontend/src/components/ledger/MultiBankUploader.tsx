"use client";

import { type SubmitEvent, useId, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError } from "@/lib/api";
import type { BankFiles } from "@/lib/ledgerTypes";
import type { BankCountry } from "@/lib/onboardingTypes";

export const DEFAULT_MAX_UPLOAD_BANKS = 5;
export const DEFAULT_MAX_UPLOAD_FILES = 24;
const SERVER_MESSAGE_STATUSES = [409, 413, 422];
const ADD_PLACEHOLDER = "";

const ROW_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center rounded-full bg-porcelain px-4 text-sm font-medium text-inkstone transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";
const REMOVE_BUTTON_CLASS =
  "inline-flex min-h-10 items-center justify-center rounded-full px-3 text-sm text-slate transition-colors hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

type Props = {
  initialBanks: string[];
  knownBanks?: string[];
  countries?: BankCountry[];
  maxBanks?: number;
  maxFiles?: number;
  submitLabel: string;
  onSubmit: (rows: BankFiles[]) => Promise<void>;
  onCancel?: () => void;
  cancelLabel?: string;
};

function filesText(files: File[]): string {
  if (files.length === 0) return "Ningún PDF elegido";
  if (files.length <= 2) return files.map((file) => file.name).join(", ");
  return `${files[0].name} y ${files.length - 1} más`;
}

function errorText(error: unknown): string {
  const hasServerMessage =
    error instanceof ApiError && SERVER_MESSAGE_STATUSES.includes(error.status);
  return hasServerMessage
    ? error.message
    : "No pude subir los PDF. Intenta otra vez.";
}

/** One row per bank, each with its own PDFs, sent together in one upload. */
export function MultiBankUploader({
  initialBanks,
  knownBanks = [],
  countries = [],
  maxBanks = DEFAULT_MAX_UPLOAD_BANKS,
  maxFiles = DEFAULT_MAX_UPLOAD_FILES,
  submitLabel,
  onSubmit,
  onCancel,
  cancelLabel = "Cancelar",
}: Props) {
  const fieldId = useId();
  const [rows, setRows] = useState<BankFiles[]>(() =>
    [...new Set(initialBanks)]
      .slice(0, maxBanks)
      .map((bank) => ({ bank, files: [] })),
  );
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const totalFiles = rows.reduce((total, row) => total + row.files.length, 0);
  const isFull = rows.length >= maxBanks;
  const rowBanks = new Set(rows.map((row) => row.bank));
  const freeKnownBanks = knownBanks.filter((bank) => !rowBanks.has(bank));
  const canAddBank =
    !isFull && (freeKnownBanks.length > 0 || countries.length > 0);

  function addBank(bank: string) {
    if (!bank || rowBanks.has(bank) || isFull) return;
    setError(null);
    setRows((current) => [...current, { bank, files: [] }]);
  }

  function removeBank(bank: string) {
    setError(null);
    setRows((current) => current.filter((row) => row.bank !== bank));
  }

  function pickFiles(bank: string, picked: FileList | null) {
    const chosen = Array.from(picked ?? []);
    const otherFiles = rows
      .filter((row) => row.bank !== bank)
      .reduce((total, row) => total + row.files.length, 0);
    if (otherFiles + chosen.length > maxFiles) {
      setError(
        `Puedes subir hasta ${maxFiles} PDF por vez. Elige menos archivos para ${bank}.`,
      );
      return;
    }
    setError(null);
    setRows((current) =>
      current.map((row) => (row.bank === bank ? { bank, files: chosen } : row)),
    );
  }

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const filledRows = rows.filter((row) => row.files.length > 0);
    if (filledRows.length === 0) return;
    setIsSending(true);
    setError(null);
    try {
      await onSubmit(filledRows);
    } catch (submitError) {
      setError(errorText(submitError));
    } finally {
      setIsSending(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      {rows.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {rows.map((row, index) => {
            const inputId = `${fieldId}-files-${index}`;
            return (
              <li
                key={row.bank}
                className="flex flex-col gap-3 rounded-xl bg-cloud px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="flex min-w-0 flex-col gap-0.5">
                  <span
                    id={`${inputId}-bank`}
                    className="font-medium text-inkstone text-sm"
                  >
                    {row.bank}
                  </span>
                  <span className="truncate text-[13px] text-slate">
                    {filesText(row.files)}
                  </span>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  {/* The native file input shows browser-language text, so it stays hidden behind a Spanish label. */}
                  <input
                    id={inputId}
                    type="file"
                    accept="application/pdf,.pdf"
                    multiple
                    disabled={isSending}
                    aria-labelledby={`${inputId}-bank ${inputId}-button`}
                    onChange={(event) => {
                      pickFiles(row.bank, event.target.files);
                      event.target.value = "";
                    }}
                    className="peer sr-only"
                  />
                  <label
                    id={`${inputId}-button`}
                    htmlFor={inputId}
                    className={`${ROW_BUTTON_CLASS} cursor-pointer peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-violet peer-disabled:cursor-not-allowed peer-disabled:opacity-40`}
                  >
                    {row.files.length > 0 ? "Cambiar PDF" : "Elegir PDF"}
                  </label>
                  <span className="min-w-12 text-right text-[13px] text-graphite tabular-nums">
                    {row.files.length} PDF
                  </span>
                  <button
                    type="button"
                    disabled={isSending}
                    onClick={() => removeBank(row.bank)}
                    aria-label={`Quitar ${row.bank}`}
                    className={REMOVE_BUTTON_CLASS}
                  >
                    Quitar
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="rounded-xl bg-cloud px-4 py-5 text-center text-slate text-sm">
          Agrega un banco para elegir sus PDF.
        </p>
      )}

      {canAddBank && (
        <div className="flex flex-col gap-1.5 sm:max-w-sm">
          <label
            htmlFor={`${fieldId}-add`}
            className="font-medium text-[13px] text-graphite"
          >
            Agregar banco
          </label>
          <select
            id={`${fieldId}-add`}
            value={ADD_PLACEHOLDER}
            disabled={isSending}
            onChange={(event) => addBank(event.target.value)}
            className={INPUT_CLASS}
          >
            <option value={ADD_PLACEHOLDER}>Elige un banco</option>
            {freeKnownBanks.length > 0 && (
              <optgroup label="Tus bancos">
                {freeKnownBanks.map((bank) => (
                  <option key={bank} value={bank}>
                    {bank}
                  </option>
                ))}
              </optgroup>
            )}
            {countries.map((country) => (
              <optgroup key={country.code} label={country.name}>
                {[...country.banks, ...country.digital]
                  .filter(
                    (choice) =>
                      !rowBanks.has(choice.value) &&
                      !freeKnownBanks.includes(choice.value),
                  )
                  .map((choice) => (
                    <option key={choice.value} value={choice.value}>
                      {choice.label}
                    </option>
                  ))}
              </optgroup>
            ))}
          </select>
        </div>
      )}
      {isFull && (
        <p className="text-slate text-sm">
          Llegaste al máximo de {maxBanks} bancos por subida. Quita uno para
          agregar otro.
        </p>
      )}

      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}

      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={isSending || totalFiles === 0}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isSending ? "Subiendo..." : submitLabel}
          </button>
          {onCancel && (
            <button
              type="button"
              disabled={isSending}
              onClick={onCancel}
              className={GHOST_BUTTON_CLASS}
            >
              {cancelLabel}
            </button>
          )}
        </div>
        <span aria-live="polite" className="text-smoke text-sm tabular-nums">
          {totalFiles} de {maxFiles} PDF · {rows.length} de {maxBanks} bancos
        </span>
      </div>
    </form>
  );
}
