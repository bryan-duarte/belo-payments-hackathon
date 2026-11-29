"use client";

import type { ReactNode } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";

type Props = {
  provider: string;
  title: string;
  intro: ReactNode;
  permissions: string[];
  note: string;
  allowLabel: string;
  isBusy: boolean;
  error: string | null;
  onAllow: () => void;
  onCancel: () => void;
};

function CheckGlyph() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="mt-0.5 size-4 shrink-0 text-violet"
    >
      <path d="m5 12 5 5 9-10" />
    </svg>
  );
}

/** The stand-in for a provider's permission screen, shown only to demo accounts. */
export function DemoConsent({
  provider,
  title,
  intro,
  permissions,
  note,
  allowLabel,
  isBusy,
  error,
  onAllow,
  onCancel,
}: Props) {
  return (
    <main className="flex min-h-screen flex-col bg-cloud">
      <header className="mx-auto flex w-full max-w-[560px] items-center justify-between px-4 py-6 sm:px-0">
        <Wordmark />
        <SimulatedBadge />
      </header>
      <div className="mx-auto flex w-full max-w-[560px] flex-1 flex-col px-4 pb-16 sm:px-0">
        <section className="flex flex-col gap-6 rounded-[28px] bg-porcelain p-6 sm:p-10">
          <div className="flex flex-col gap-2">
            <p className="eyebrow">Permiso simulado · {provider}</p>
            <h1 className="text-balance font-display font-semibold text-[26px] text-inkstone leading-[1.2] tracking-[-0.02em]">
              {title}
            </h1>
            <p className="text-pretty text-slate text-sm leading-[1.6]">
              {intro}
            </p>
          </div>
          <ul className="flex flex-col gap-3">
            {permissions.map((permission) => (
              <li
                key={permission}
                className="flex gap-3 text-inkstone text-sm leading-[1.5]"
              >
                <CheckGlyph />
                {permission}
              </li>
            ))}
          </ul>
          <p className="rounded-2xl bg-cloud px-4 py-3 text-pretty text-[13px] text-slate leading-[1.5]">
            {note}
          </p>
          {error && (
            <p role="alert" className={ERROR_CLASS}>
              {error}
            </p>
          )}
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
            <button
              type="button"
              disabled={isBusy}
              onClick={onCancel}
              className={GHOST_BUTTON_CLASS}
            >
              Cancelar
            </button>
            <button
              type="button"
              disabled={isBusy}
              onClick={onAllow}
              className={PRIMARY_BUTTON_CLASS}
            >
              {isBusy ? "Conectando..." : allowLabel}
            </button>
          </div>
        </section>
      </div>
    </main>
  );
}
