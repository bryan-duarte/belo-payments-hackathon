"use client";

import { useState } from "react";
import { INPUT_CLASS } from "@/components/console/styles";
import type { BankChoice, BankCountry } from "@/lib/onboardingTypes";

export const BANK_NAME_MAX_LENGTH = 64;

/** A chip that sits on the Cloud panel, so its resting fill is white. */
const CHIP_CLASS =
  "inline-flex min-h-9 items-center gap-1.5 rounded-full bg-porcelain px-4 text-sm text-graphite transition-colors hover:bg-mist focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40 aria-pressed:bg-inkstone aria-pressed:text-white aria-pressed:hover:bg-graphite";

const GROUP_LABEL_CLASS = "text-xs font-medium text-smoke";

const ADD_BUTTON_CLASS =
  "inline-flex min-h-10 shrink-0 items-center justify-center rounded-full bg-inkstone px-5 text-sm font-medium text-white transition-colors hover:bg-graphite focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet disabled:cursor-not-allowed disabled:opacity-40";

type Props = {
  country: BankCountry;
  /** Hidden for old forms that have one flat list and no countries. */
  showHeading: boolean;
  chosen: string[];
  custom: BankChoice[];
  isFull: boolean;
  isDisabled: boolean;
  allowOther: boolean;
  onToggle: (value: string) => void;
  onAddOther: (name: string) => void;
};

export function BankCountryPanel({
  country,
  showHeading,
  chosen,
  custom,
  isFull,
  isDisabled,
  allowOther,
  onToggle,
  onAddOther,
}: Props) {
  const [isTypingOther, setIsTypingOther] = useState(false);
  const [otherName, setOtherName] = useState("");
  const otherFieldId = `other-bank-${country.code || "all"}`;
  const chosenHere = [...country.banks, ...country.digital, ...custom].filter(
    (choice) => chosen.includes(choice.value),
  ).length;

  function addOther() {
    const name = otherName.trim();
    if (!name || isFull) return;
    onAddOther(name);
    setOtherName("");
    setIsTypingOther(false);
  }

  function chip(choice: BankChoice) {
    const isChosen = chosen.includes(choice.value);
    return (
      <button
        key={choice.value}
        type="button"
        aria-pressed={isChosen}
        disabled={isDisabled || (!isChosen && isFull)}
        onClick={() => onToggle(choice.value)}
        className={CHIP_CLASS}
      >
        {choice.label}
      </button>
    );
  }

  return (
    <section
      aria-label={showHeading ? `Bancos en ${country.name}` : "Bancos"}
      className="flex flex-col gap-4 rounded-2xl bg-cloud p-4 sm:p-5"
    >
      {showHeading && (
        <div className="flex items-baseline justify-between gap-3">
          <h4 className="font-display font-semibold text-[15px] text-inkstone">
            {country.name}
          </h4>
          <span className="text-smoke text-xs tabular-nums">
            {chosenHere === 0
              ? "Ninguno aún"
              : chosenHere === 1
                ? "1 elegido"
                : `${chosenHere} elegidos`}
          </span>
        </div>
      )}
      <div className="flex flex-col gap-2">
        <p className={GROUP_LABEL_CLASS}>Bancos y tarjetas</p>
        <div className="flex flex-wrap gap-2">
          {[...country.banks, ...custom].map(chip)}
        </div>
      </div>
      {country.digital.length > 0 && (
        <div className="flex flex-col gap-2">
          <p className={GROUP_LABEL_CLASS}>Digitales y billeteras</p>
          <div className="flex flex-wrap gap-2">
            {country.digital.map(chip)}
          </div>
        </div>
      )}
      {allowOther &&
        (isTypingOther ? (
          <div className="flex flex-col gap-1.5">
            <label htmlFor={otherFieldId} className={GROUP_LABEL_CLASS}>
              ¿Cuál es? Escribe el nombre tal como aparece en tu tarjeta o app
            </label>
            <div className="flex gap-2">
              <input
                id={otherFieldId}
                // biome-ignore lint/a11y/noAutofocus: the person just asked to type a name.
                autoFocus
                value={otherName}
                maxLength={BANK_NAME_MAX_LENGTH}
                placeholder="Ej.: Banco Bolivariano, Revolut, Wise"
                disabled={isDisabled || isFull}
                onChange={(event) => setOtherName(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    addOther();
                  }
                  if (event.key === "Escape") setIsTypingOther(false);
                }}
                className={INPUT_CLASS}
              />
              <button
                type="button"
                disabled={isDisabled || isFull || !otherName.trim()}
                onClick={addOther}
                className={ADD_BUTTON_CLASS}
              >
                Agregar
              </button>
            </div>
          </div>
        ) : (
          <div>
            <button
              type="button"
              disabled={isDisabled || isFull}
              onClick={() => setIsTypingOther(true)}
              className={`${CHIP_CLASS} text-slate`}
            >
              <PlusIcon />
              Otro
            </button>
          </div>
        ))}
    </section>
  );
}

function PlusIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      className="size-3.5"
    >
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}
