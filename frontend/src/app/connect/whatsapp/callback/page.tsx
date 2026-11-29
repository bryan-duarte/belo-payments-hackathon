"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";
import { ERROR_CLASS } from "@/components/console/styles";
import {
  PoweredByKapso,
  WHATSAPP_RETURN_KEY,
} from "@/components/whatsapp/WhatsAppConnect";
import { api } from "@/lib/api";

const COMPLETED_STATUS = "completed";
const CONSOLE_WHATSAPP_PATH = "/whatsapp";
const UNKNOWN_FAILURE = "No pude conectar tu WhatsApp. Inténtalo de nuevo.";
// Error codes Kapso appends to the failure redirect of a setup link.
const SETUP_ERRORS: Record<string, string> = {
  facebook_auth_failed: "Meta no pudo confirmar tu cuenta.",
  phone_verification_failed: "No se pudo verificar el número.",
  link_expired: "El enlace expiró. Vuelve a intentarlo.",
  already_used: "Ese enlace ya se usó. Empieza de nuevo.",
};

function returnPath(): string {
  try {
    const stored = sessionStorage.getItem(WHATSAPP_RETURN_KEY);
    sessionStorage.removeItem(WHATSAPP_RETURN_KEY);
    return stored?.startsWith("/") ? stored : CONSOLE_WHATSAPP_PATH;
  } catch {
    return CONSOLE_WHATSAPP_PATH;
  }
}

function CallbackContent() {
  const router = useRouter();
  const params = useSearchParams();
  const setupLinkId = params.get("setup_link_id");
  const phoneNumberId = params.get("phone_number_id");
  const errorCode = params.get("error_code");
  const isCompleted =
    params.get("status") === COMPLETED_STATUS &&
    Boolean(setupLinkId && phoneNumberId);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const hasConfirmed = useRef(false);

  useEffect(() => {
    if (!isCompleted || !setupLinkId || !phoneNumberId) return;
    if (hasConfirmed.current) return;
    hasConfirmed.current = true;
    api
      .confirmWhatsAppOwnNumber(setupLinkId, phoneNumberId)
      .then(() => router.replace(returnPath()))
      .catch(() => setConfirmError(UNKNOWN_FAILURE));
  }, [isCompleted, setupLinkId, phoneNumberId, router]);

  const failure = isCompleted
    ? confirmError
    : ((errorCode && SETUP_ERRORS[errorCode]) ?? UNKNOWN_FAILURE);

  if (failure) {
    return (
      <div className="flex flex-col gap-4">
        <h1 className="font-display text-lg font-semibold text-inkstone">
          WhatsApp no quedó conectado
        </h1>
        <p role="alert" className={ERROR_CLASS}>
          {failure}
        </p>
        <Link
          href={CONSOLE_WHATSAPP_PATH}
          className="text-sm font-medium text-violet hover:underline"
        >
          Volver a WhatsApp
        </Link>
      </div>
    );
  }
  return <Progress />;
}

function Progress() {
  return (
    <p
      aria-live="polite"
      className="flex items-center gap-3 text-sm text-slate"
    >
      <span
        aria-hidden
        className="size-4 animate-spin rounded-full border-2 border-mist border-t-violet"
      />
      Confirmando tu número de WhatsApp...
    </p>
  );
}

export default function WhatsAppCallbackPage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-porcelain px-4">
      <div className="flex w-full max-w-sm flex-col gap-6 rounded-2xl bg-cloud p-6">
        <Suspense fallback={<Progress />}>
          <CallbackContent />
        </Suspense>
        <PoweredByKapso className="bg-porcelain" />
      </div>
    </main>
  );
}
