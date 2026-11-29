"use client";

import { type SubmitEvent, useState } from "react";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PILL_TOGGLE_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { BankCountryPanel } from "@/components/onboarding/forms/BankCountryPanel";
import {
  ACTIONS_CLASS,
  ACTIVE_CARD_CLASS,
  FormCardHeader,
  LABEL_CLASS,
} from "@/components/onboarding/forms/FormCard";
import { UploadCard } from "@/components/onboarding/forms/UploadCard";
import { useFormSend } from "@/components/onboarding/forms/useFormSend";
import { api } from "@/lib/api";
import type {
  BankChoice,
  BankCountry,
  BankSelectForm,
  OnboardingView,
} from "@/lib/onboardingTypes";

const DEFAULT_MAX_BANKS = 10;
/** Shown before "Más países"; the rest of the region is one tap away. */
const FEATURED_COUNTRIES = [
  "CL",
  "AR",
  "BR",
  "CA",
  "CO",
  "US",
  "MX",
  "PE",
  "UY",
];
const LEGACY_CODE = "";

type Props = {
  formId: string;
  form: BankSelectForm;
  onView: (view: OnboardingView) => void;
};

function choicesOf(country: BankCountry): BankChoice[] {
  return [...country.banks, ...country.digital];
}

export function BankSelectCard({ formId, form, onView }: Props) {
  const hasCountries = (form.countries?.length ?? 0) > 0;
  const countries: BankCountry[] = hasCountries
    ? (form.countries ?? [])
    : [
        {
          code: LEGACY_CODE,
          name: "Bancos",
          banks: form.options.map((name) => ({ label: name, value: name })),
          digital: [],
        },
      ];
  const maxBanks = form.max_banks ?? DEFAULT_MAX_BANKS;

  const [countryCodes, setCountryCodes] = useState<string[]>(
    hasCountries ? (form.default_countries ?? []) : [LEGACY_CODE],
  );
  const [showAllCountries, setShowAllCountries] = useState(false);
  const [chosen, setChosen] = useState<string[]>([]);
  const [custom, setCustom] = useState<Record<string, BankChoice[]>>({});
  const [isUploading, setIsUploading] = useState(false);
  const { isSending, error, setError, send } = useFormSend(onView);
  const isFull = chosen.length >= maxBanks;

  const pickedCountries = countryCodes
    .map((code) => countries.find((country) => country.code === code))
    .filter((country): country is BankCountry => country !== undefined);
  const featured = countries.filter(
    (country) =>
      FEATURED_COUNTRIES.includes(country.code) ||
      countryCodes.includes(country.code),
  );
  const visibleCountries = showAllCountries ? countries : featured;
  const hiddenCount = countries.length - featured.length;

  function valuesIn(code: string): string[] {
    const country = countries.find((item) => item.code === code);
    const listed = country ? choicesOf(country) : [];
    return [...listed, ...(custom[code] ?? [])].map((choice) => choice.value);
  }

  function toggleCountry(code: string) {
    setError(null);
    if (countryCodes.includes(code)) {
      const dropped = new Set(valuesIn(code));
      setCountryCodes((current) => current.filter((item) => item !== code));
      setChosen((current) => current.filter((value) => !dropped.has(value)));
      return;
    }
    setCountryCodes((current) => [...current, code]);
  }

  function toggleBank(value: string) {
    setError(null);
    setChosen((current) =>
      current.includes(value)
        ? current.filter((item) => item !== value)
        : [...current, value],
    );
  }

  function addOther(country: BankCountry, name: string) {
    if (isFull) return;
    const known = [...choicesOf(country), ...(custom[country.code] ?? [])].find(
      (choice) => choice.label.toLowerCase() === name.toLowerCase(),
    );
    const choice = known ?? { label: name, value: name };
    if (!known) {
      setCustom((current) => ({
        ...current,
        [country.code]: [...(current[country.code] ?? []), choice],
      }));
    }
    setChosen((current) =>
      current.includes(choice.value) ? current : [...current, choice.value],
    );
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
    const offered = pickedCountries.flatMap((country) =>
      choicesOf(country).map((choice) => choice.value),
    );
    return (
      <UploadCard
        formId={formId}
        bankOptions={chosen.length > 0 ? chosen : offered}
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
        subtitle={
          hasCountries
            ? `Elige tus países y marca todos tus bancos, aunque estén en distintos países. Hasta ${maxBanks} en total.`
            : `Elige hasta ${maxBanks}.`
        }
      />

      {hasCountries && (
        <fieldset className="flex flex-col gap-2.5" disabled={isSending}>
          <legend className={`${LABEL_CLASS} mb-2.5`}>
            ¿En qué países tienes cuentas o tarjetas?
          </legend>
          <div className="flex flex-wrap gap-2">
            {visibleCountries.map((country) => (
              <button
                key={country.code}
                type="button"
                aria-pressed={countryCodes.includes(country.code)}
                onClick={() => toggleCountry(country.code)}
                className={PILL_TOGGLE_CLASS}
              >
                {country.name}
              </button>
            ))}
            {hiddenCount > 0 && (
              <button
                type="button"
                aria-expanded={showAllCountries}
                onClick={() => setShowAllCountries((current) => !current)}
                className="inline-flex min-h-9 items-center rounded-full px-3 font-medium text-sm text-violet transition-colors hover:text-violet-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
              >
                {showAllCountries ? "Ver menos" : `Más países (${hiddenCount})`}
              </button>
            )}
          </div>
        </fieldset>
      )}

      {pickedCountries.length > 0 ? (
        <div className="flex flex-col gap-3">
          {pickedCountries.map((country) => (
            <BankCountryPanel
              key={country.code}
              country={country}
              showHeading={hasCountries}
              chosen={chosen}
              custom={custom[country.code] ?? []}
              isFull={isFull}
              isDisabled={isSending}
              allowOther={form.allow_other}
              onToggle={toggleBank}
              onAddOther={(name) => addOther(country, name)}
            />
          ))}
        </div>
      ) : (
        <p className="rounded-2xl bg-cloud px-4 py-5 text-center text-slate text-sm">
          Elige al menos un país para ver sus bancos.
        </p>
      )}

      {isFull && (
        <p className="text-slate text-sm">
          Llegaste al máximo de {maxBanks} bancos. Quita uno para elegir otro.
        </p>
      )}
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
      <div className={`${ACTIONS_CLASS} justify-between`}>
        <div className="flex flex-wrap items-center gap-2">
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
        <span aria-live="polite" className="text-smoke text-sm tabular-nums">
          {chosen.length} de {maxBanks} elegidos
        </span>
      </div>
    </form>
  );
}
