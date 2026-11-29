"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { AgentWorking } from "@/components/brand/AgentWorking";
import { Wordmark } from "@/components/brand/Wordmark";
import { CARD_CLASS, ERROR_CLASS } from "@/components/console/styles";
import { api } from "@/lib/api";
import { useRequireToken } from "@/lib/authGuard";
import type { GmailConnectionStatus } from "@/lib/onboardingTypes";

const ONBOARDING_PATH = "/onboarding";
const CONFIRM_ATTEMPTS = 10;
const CONFIRM_RETRY_DELAY_MS = 1000;

const FAILED_STATUS_MESSAGES: Record<
  Exclude<GmailConnectionStatus, "active">,
  string
> = {
  initiated:
    "Google todavía no confirma la conexión. Intenta en unos segundos.",
  failed: "Google rechazó la conexión.",
  expired: "La conexión expiró. Conecta tu Gmail otra vez.",
  disconnected: "La conexión se cerró. Conecta tu Gmail otra vez.",
};

function wait(milliseconds: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, milliseconds));
}

async function confirmUntilSettled(
  connectedAccountId: string,
): Promise<GmailConnectionStatus> {
  let status: GmailConnectionStatus = "initiated";
  for (
    let attempt = 0;
    attempt < CONFIRM_ATTEMPTS && status === "initiated";
    attempt += 1
  ) {
    if (attempt > 0) await wait(CONFIRM_RETRY_DELAY_MS);
    status = (await api.gmailConfirm(connectedAccountId)).status;
  }
  return status;
}

/** Answers the open Gmail form, if the wizard still has one. */
async function answerGmailForm(): Promise<void> {
  const view = await api.onboarding();
  const openForm = view.messages.findLast(
    (message) =>
      message.form?.kind === "gmail_connect" &&
      !message.answered &&
      message.form_id !== null,
  );
  if (openForm?.form_id) {
    await api.answerForm(openForm.form_id, {
      kind: "gmail_connect",
      connected: true,
    });
  }
}

function CallbackContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const connectedAccountId = searchParams.get("connected_account_id");
  const [failure, setFailure] = useState<string | null>(null);

  useEffect(() => {
    if (!connectedAccountId) return;
    let isCancelled = false;
    confirmUntilSettled(connectedAccountId)
      .then(async (status) => {
        if (isCancelled) return;
        if (status !== "active") {
          setFailure(FAILED_STATUS_MESSAGES[status]);
          return;
        }
        await answerGmailForm();
        if (!isCancelled) router.replace(ONBOARDING_PATH);
      })
      .catch(() => {
        if (!isCancelled)
          setFailure("No pude confirmar la conexión con Gmail.");
      });
    return () => {
      isCancelled = true;
    };
  }, [connectedAccountId, router]);

  const message = connectedAccountId
    ? failure
    : "Google no terminó la autorización.";

  if (message) {
    return (
      <div className="flex flex-col gap-3">
        <p role="alert" className={ERROR_CLASS}>
          {message}
        </p>
        <Link
          href={ONBOARDING_PATH}
          className="self-start rounded-full font-medium text-inkstone text-sm underline decoration-ash underline-offset-[3px] hover:decoration-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        >
          Volver a la configuración
        </Link>
      </div>
    );
  }
  return <ConfirmingNotice />;
}

function ConfirmingNotice() {
  return (
    <p
      aria-live="polite"
      className="flex items-center gap-3 text-slate text-sm"
    >
      <AgentWorking className="size-4 text-inkstone" />
      Confirmando la conexión con tu Gmail...
    </p>
  );
}

export default function GmailCallbackPage() {
  const isSignedIn = useRequireToken();
  return (
    <div className="flex min-h-screen flex-col bg-porcelain">
      <header className="mx-auto flex h-16 w-full max-w-[calc(24rem+2.5rem)] items-center px-5">
        <Link
          href="/"
          aria-label="Ir al inicio de Kalendium"
          className="flex shrink-0 items-center rounded-md text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        >
          <Wordmark />
        </Link>
      </header>
      <main className="flex flex-1 items-center justify-center px-5 py-10">
        <div className={`${CARD_CLASS} w-full max-w-sm`}>
          {isSignedIn ? (
            <Suspense fallback={<ConfirmingNotice />}>
              <CallbackContent />
            </Suspense>
          ) : (
            <ConfirmingNotice />
          )}
        </div>
      </main>
    </div>
  );
}
