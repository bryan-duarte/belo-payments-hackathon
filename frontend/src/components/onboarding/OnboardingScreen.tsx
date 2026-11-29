"use client";

import Image from "next/image";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import { ERROR_CLASS } from "@/components/console/styles";
import { Icon } from "@/components/onboarding/forms/FormCard";
import { OnboardingMessage } from "@/components/onboarding/OnboardingMessage";
import {
  STEP_LABELS,
  STEP_TOTAL,
  type StepPosition,
  stepPosition,
} from "@/components/onboarding/OnboardingSteps";
import {
  StatementProgressGroup,
  statementEvent,
} from "@/components/onboarding/StatementProgress";
import { PoweredByKapso } from "@/components/whatsapp/WhatsAppConnect";
import { api, signOut } from "@/lib/api";
import type {
  OnboardingMessage as Message,
  OnboardingStatus,
  OnboardingStep,
  OnboardingView,
} from "@/lib/onboardingTypes";
import { useOnboardingStream } from "@/lib/useOnboardingStream";

const LOAD_ERROR = "No pude cargar tu configuración. Recarga la página.";

type ConversationBlock =
  | { kind: "message"; message: Message }
  | { kind: "statements"; messages: Message[] };

/** Runs of two or more statement progress lines become one summary block. */
function conversationBlocks(messages: Message[]): ConversationBlock[] {
  const blocks: ConversationBlock[] = [];
  let run: Message[] = [];
  const flush = () => {
    if (run.length > 1) blocks.push({ kind: "statements", messages: run });
    else for (const message of run) blocks.push({ kind: "message", message });
    run = [];
  };
  for (const message of messages) {
    if (statementEvent(message)) {
      run.push(message);
      continue;
    }
    flush();
    blocks.push({ kind: "message", message });
  }
  flush();
  return blocks;
}

type Progress = { step: OnboardingStep; status: OnboardingStatus };
type StepTone = "done" | "current" | "next";

function spanishList(items: string[]): string {
  if (items.length < 2) return items.join("");
  return `${items.slice(0, -1).join(", ")} y ${items.at(-1)}`;
}

function stepTone(index: number, current: number): StepTone {
  if (index < current) return "done";
  return index === current ? "current" : "next";
}

const BAR_TONE_CLASS: Record<StepTone, string> = {
  done: "bg-inkstone",
  current: "bg-violet",
  next: "bg-mist",
};

const RAIL_TONE_CLASS: Record<StepTone, string> = {
  done: "text-slate",
  current: "font-medium text-inkstone",
  next: "text-smoke",
};

/** Compact progress above the conversation on narrow screens. */
function StepBar({ position }: { position: StepPosition }) {
  const isDone = position.index >= STEP_TOTAL;
  return (
    <div className="flex flex-col gap-3 lg:hidden">
      <h1 className="font-display font-semibold text-inkstone text-xl leading-[1.25]">
        Configura tu perfil financiero
      </h1>
      <p className="text-[13px] text-slate">
        {isDone ? (
          <span className="font-medium text-inkstone">Listo</span>
        ) : (
          <>
            <span className="font-medium text-inkstone">
              Paso {position.index + 1} de {STEP_TOTAL}
            </span>
            {" · "}
            {position.label}
          </>
        )}
      </p>
      <div aria-hidden className="flex gap-1">
        {STEP_LABELS.map((label, index) => (
          <i
            key={label}
            className={`h-1 flex-1 rounded-full ${BAR_TONE_CLASS[stepTone(index, position.index)]}`}
          />
        ))}
      </div>
    </div>
  );
}

function StepMarker({ tone, number }: { tone: StepTone; number: number }) {
  if (tone === "done") {
    return (
      <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-inkstone text-white">
        <Icon name="check" className="size-3.5" />
      </span>
    );
  }
  const toneClass =
    tone === "current" ? "bg-violet text-white" : "bg-cloud text-slate";
  return (
    <span
      className={`flex size-6 shrink-0 items-center justify-center rounded-full font-medium text-xs tabular-nums ${toneClass}`}
    >
      {number}
    </span>
  );
}

/** The guide beside the conversation on wide screens. */
function StepRail({ position }: { position: StepPosition | null }) {
  return (
    <aside className="sticky top-10 hidden flex-col gap-8 self-start lg:flex">
      <Image
        src="/images/onboarding-cards.webp"
        alt=""
        width={2480}
        height={3312}
        sizes="260px"
        className="aspect-square w-full object-cover"
      />
      <div className="flex flex-col gap-2">
        <h1 className="font-display font-semibold text-[22px] text-inkstone leading-[1.25]">
          Configura tu perfil financiero
        </h1>
        <p className="text-slate text-sm leading-[1.5]">Te guío paso a paso.</p>
      </div>
      <ol className="flex flex-col gap-1">
        {STEP_LABELS.map((label, index) => {
          const tone = position ? stepTone(index, position.index) : "next";
          return (
            <li
              key={label}
              aria-current={tone === "current" ? "step" : undefined}
              className={`flex min-h-9 items-center gap-3 text-sm ${RAIL_TONE_CLASS[tone]}`}
            >
              <StepMarker tone={tone} number={index + 1} />
              {label}
            </li>
          );
        })}
      </ol>
      <PoweredByKapso className="self-start" />
    </aside>
  );
}

function LoadingConversation() {
  return (
    <div aria-busy="true" className="flex flex-col gap-6">
      <div className="flex items-start gap-3">
        <span className="size-7 shrink-0 animate-pulse rounded-full bg-cloud" />
        <div className="flex flex-1 flex-col gap-2 pt-1">
          <span className="h-3 w-16 animate-pulse rounded-full bg-cloud" />
          <span className="h-3 w-full max-w-[520px] animate-pulse rounded-full bg-cloud" />
          <span className="h-3 w-3/4 max-w-[420px] animate-pulse rounded-full bg-cloud" />
        </div>
      </div>
      <span className="ml-10 h-40 animate-pulse rounded-2xl bg-cloud" />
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
      {/* Progress is saved on the server, so leaving and signing in again resumes here. */}
      <header className="mx-auto flex h-16 w-full max-w-[1080px] items-center justify-between gap-4 px-5 md:px-10">
        <Link
          href="/"
          aria-label="Ir al inicio de Kalendium"
          className="flex shrink-0 items-center rounded-md text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        >
          <Wordmark />
        </Link>
        <button
          type="button"
          onClick={signOut}
          className="inline-flex min-h-10 items-center rounded-full px-3 text-slate text-sm transition-colors hover:bg-cloud hover:text-inkstone focus-visible:outline-2 focus-visible:outline-violet"
        >
          Cerrar sesión
        </button>
      </header>
      <div className="mx-auto grid w-full max-w-[1080px] flex-1 items-start gap-16 px-5 pt-6 pb-16 md:px-10 lg:grid-cols-[260px_minmax(0,640px)] lg:justify-between lg:pt-10">
        <StepRail position={position} />
        <main className="flex min-w-0 flex-col gap-8">
          {position && <StepBar position={position} />}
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
            className="flex flex-col gap-6"
          >
            {conversationBlocks(messages).map((block) =>
              block.kind === "statements" ? (
                <StatementProgressGroup
                  key={block.messages[0].seq}
                  messages={block.messages}
                />
              ) : (
                <OnboardingMessage
                  key={block.message.seq}
                  message={block.message}
                  isActiveForm={block.message.seq === activeFormSeq}
                  onView={applyView}
                />
              ),
            )}
          </section>
          {streamError && (
            <p className="text-slate text-xs sm:pl-10">{streamError}</p>
          )}
          {isReady && position && position.upNext.length > 0 && (
            <p className="flex items-center gap-2 text-[13px] text-slate sm:pl-10 lg:hidden">
              <ClockIcon />
              Después: {spanishList(position.upNext)}.
            </p>
          )}
          <div ref={listEnd} />
        </main>
      </div>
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
