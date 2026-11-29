"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { ERROR_CLASS } from "@/components/console/styles";
import { OnboardingMessage } from "@/components/onboarding/OnboardingMessage";
import {
  STEP_LABELS,
  STEP_TOTAL,
  type StepPosition,
  stepPosition,
} from "@/components/onboarding/OnboardingSteps";
import { api } from "@/lib/api";
import type {
  OnboardingStatus,
  OnboardingStep,
  OnboardingView,
} from "@/lib/onboardingTypes";
import { useOnboardingStream } from "@/lib/useOnboardingStream";

const LOAD_ERROR = "No pude cargar tu configuración. Recarga la página.";
const LATER_PATH = "/calendar";

type Progress = { step: OnboardingStep; status: OnboardingStatus };

function spanishList(items: string[]): string {
  if (items.length < 2) return items.join("");
  return `${items.slice(0, -1).join(", ")} y ${items.at(-1)}`;
}

function StepBar({ position }: { position: StepPosition }) {
  const isDone = position.index >= STEP_TOTAL;
  return (
    <div className="flex flex-col items-end gap-1.5">
      <p className="text-[13px] text-inkstone">
        {isDone ? (
          <span className="font-bold">Listo</span>
        ) : (
          <>
            <span className="font-bold">
              Paso {position.index + 1} de {STEP_TOTAL}
            </span>{" "}
            <span className="hidden text-slate sm:inline">
              {position.label}
            </span>
          </>
        )}
      </p>
      <div aria-hidden className="flex w-20 gap-1 sm:w-56">
        {STEP_LABELS.map((label, index) => {
          const tone =
            index < position.index
              ? "bg-inkstone"
              : index === position.index
                ? "bg-violet"
                : "bg-mist";
          return (
            <i key={label} className={`h-1 flex-1 rounded-full ${tone}`} />
          );
        })}
      </div>
    </div>
  );
}

function LoadingConversation() {
  return (
    <div aria-busy="true" className="flex flex-col gap-4">
      <div className="flex items-start gap-3">
        <span className="size-7 shrink-0 animate-pulse rounded-full bg-cloud" />
        <div className="flex flex-1 flex-col gap-2 pt-1">
          <span className="h-3 w-16 animate-pulse rounded-full bg-cloud" />
          <span className="h-3 w-full max-w-[520px] animate-pulse rounded-full bg-cloud" />
          <span className="h-3 w-3/4 max-w-[420px] animate-pulse rounded-full bg-cloud" />
        </div>
      </div>
      <span className="h-40 animate-pulse rounded-2xl bg-cloud" />
    </div>
  );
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

  const position = progress
    ? stepPosition(progress.step, progress.status)
    : null;

  return (
    <div className="flex min-h-screen flex-col bg-porcelain">
      <header className="sticky top-0 z-10 flex min-h-16 items-center gap-3 sm:gap-4 border-mist border-b bg-porcelain px-5 py-3 md:px-7">
        <Wordmark className="shrink-0 text-inkstone" />
        <span aria-hidden className="hidden text-smoke md:inline">
          /
        </span>
        <span className="hidden min-w-0 truncate text-slate text-sm md:inline">
          Configura tu perfil financiero
        </span>
        <span className="flex-1" />
        {position && <StepBar position={position} />}
        <Link
          href={LATER_PATH}
          className="shrink-0 rounded-full text-[13px] text-inkstone underline decoration-ash underline-offset-[3px] hover:decoration-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        >
          Terminar después
        </Link>
      </header>
      <div
        aria-hidden="true"
        className="pointer-events-none fixed right-8 bottom-8 hidden w-[200px] xl:block 2xl:w-[260px]"
      >
        <Image
          src="/images/onboarding-cards.webp"
          alt=""
          width={880}
          height={1184}
          sizes="260px"
          className="h-auto w-full"
        />
      </div>
      <main className="mx-auto flex w-full max-w-[760px] flex-1 flex-col gap-3.5 px-5 py-7">
        {loadError && (
          <p role="alert" className={ERROR_CLASS}>
            {loadError}
          </p>
        )}
        {!isReady && !loadError && <LoadingConversation />}
        <section
          role="log"
          aria-live="polite"
          aria-label="Conversación con el agente"
          className="flex flex-col gap-3.5"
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
          <p className="text-center text-slate text-xs">{streamError}</p>
        )}
        {isReady && position && position.upNext.length > 0 && (
          <p className="mt-4 flex items-center gap-2.5 border-mist border-t pt-3.5 text-[13px] text-slate">
            <ClockIcon />
            Después: {spanishList(position.upNext)}.
          </p>
        )}
        <div ref={listEnd} />
      </main>
    </div>
  );
}

function ClockIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-4 shrink-0"
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}
