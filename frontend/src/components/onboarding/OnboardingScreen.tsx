"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ERROR_CLASS } from "@/components/console/styles";
import { OnboardingMessage } from "@/components/onboarding/OnboardingMessage";
import { api } from "@/lib/api";
import type {
  OnboardingStatus,
  OnboardingStep,
  OnboardingView,
} from "@/lib/onboardingTypes";
import { useOnboardingStream } from "@/lib/useOnboardingStream";

const STEP_ORDER: OnboardingStep[] = [
  "welcome",
  "connect_gmail",
  "banks",
  "discover",
  "passwords",
  "analyze",
  "plan",
  "whatsapp",
  "done",
];
const STEP_COUNT = STEP_ORDER.length - 1;
const LOAD_ERROR = "No pude cargar tu configuración. Recarga la página.";

type Progress = { step: OnboardingStep; status: OnboardingStatus };

function stepNumber(step: OnboardingStep): number {
  return Math.max(1, STEP_ORDER.indexOf(step));
}

async function loadOrStart(): Promise<OnboardingView> {
  const view = await api.onboarding();
  if (view.messages.length > 0) return view;
  return api.startOnboarding();
}

export function OnboardingScreen() {
  const [progress, setProgress] = useState<Progress | null>(null);
  const [isReady, setIsReady] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const { messages, merge, error: streamError } = useOnboardingStream(isReady);
  const listEnd = useRef<HTMLDivElement>(null);

  const applyView = useCallback(
    (view: OnboardingView) => {
      setProgress({ step: view.step, status: view.status });
      merge(view.messages);
    },
    [merge],
  );

  useEffect(() => {
    let isCancelled = false;
    loadOrStart()
      .then((view) => {
        if (isCancelled) return;
        applyView(view);
        setIsReady(true);
      })
      .catch(() => {
        if (!isCancelled) setLoadError(LOAD_ERROR);
      });
    return () => {
      isCancelled = true;
    };
  }, [applyView]);

  const activeFormSeq = messages.findLast(
    (message) => message.kind === "form" && !message.answered,
  )?.seq;
  const lastMessage = messages.at(-1);
  const lastSeq = lastMessage?.seq;
  const isLastProgress = lastMessage?.kind === "progress";

  // The stream carries messages only, so a new agent turn refreshes the step.
  useEffect(() => {
    if (!isReady || lastSeq === undefined || isLastProgress) return;
    api
      .onboarding()
      .then((view) => setProgress({ step: view.step, status: view.status }))
      .catch(() => undefined);
  }, [isReady, lastSeq, isLastProgress]);

  useEffect(() => {
    if (lastSeq !== undefined) {
      listEnd.current?.scrollIntoView({ block: "end" });
    }
  }, [lastSeq]);

  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between gap-4 border-line border-b px-5 py-4 md:px-10">
        <div className="flex min-w-0 items-center gap-2 text-sm">
          <span aria-hidden className="size-2 shrink-0 rounded-full bg-ink" />
          <span className="font-bold">Belo</span>
          <span className="truncate text-muted">
            Configura tu perfil financiero
          </span>
        </div>
        {progress && (
          <span className="shrink-0 text-muted text-sm">
            {progress.status === "completed"
              ? "Listo"
              : `Paso ${stepNumber(progress.step)}/${STEP_COUNT}`}
          </span>
        )}
      </header>
      <main className="mx-auto flex w-full max-w-2xl flex-1 flex-col gap-4 px-5 py-8">
        {loadError && (
          <p role="alert" className={ERROR_CLASS}>
            {loadError}
          </p>
        )}
        {!isReady && !loadError && (
          <div
            className="h-24 animate-pulse rounded-lg bg-sunken"
            aria-busy="true"
          />
        )}
        <section
          role="log"
          aria-live="polite"
          aria-label="Conversación con el agente"
          className="flex flex-col gap-4"
        >
          {messages.map((message) => (
            <OnboardingMessage
              key={message.seq}
              message={message}
              isActiveForm={message.seq === activeFormSeq}
              onView={applyView}
            />
          ))}
        </section>
        {streamError && (
          <p className="text-center text-muted text-xs">{streamError}</p>
        )}
        <div ref={listEnd} />
      </main>
    </div>
  );
}
