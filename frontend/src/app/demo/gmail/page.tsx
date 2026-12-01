"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { DemoConsent } from "@/components/demo/DemoConsent";
import { useRequireToken } from "@/lib/authGuard";

const CALLBACK_PATH = "/onboarding/gmail/callback";
const ONBOARDING_PATH = "/onboarding";

function GmailConsent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const connectedAccountId = searchParams.get("connected_account_id");
  const [isBusy, setIsBusy] = useState(false);
  const isSignedIn = useRequireToken();

  if (!isSignedIn) return null;

  function allow() {
    if (!connectedAccountId) return;
    setIsBusy(true);
    const query = new URLSearchParams({
      connected_account_id: connectedAccountId,
    });
    router.replace(`${CALLBACK_PATH}?${query.toString()}`);
  }

  return (
    <DemoConsent
      provider="Gmail"
      title="Kalendium quiere leer el Gmail de demostración"
      intro={
        <>
          Así se vería el permiso de Google. Aquí no se abre tu cuenta: uso el
          buzón ficticio de{" "}
          <strong className="text-inkstone">Camila Rojas</strong>,
          camila.demo@kalendium.app.
        </>
      }
      permissions={[
        "Buscar los correos de tus bancos con estados de cuenta en PDF",
        "Descargar esos PDF para leer tus movimientos",
        "Recibir las boletas nuevas que lleguen a tu bandeja",
      ]}
      note="El buzón trae 18 estados de cuenta de seis meses: tarjeta Visa de BCI, tarjeta CMR y extracto de la cuenta corriente de Banco Falabella."
      allowLabel="Permitir acceso simulado"
      isBusy={isBusy || !connectedAccountId}
      error={
        connectedAccountId
          ? null
          : "Falta el enlace de conexión. Vuelve a la bienvenida."
      }
      onAllow={allow}
      onCancel={() => router.replace(ONBOARDING_PATH)}
    />
  );
}

export default function DemoGmailPage() {
  return (
    <Suspense fallback={null}>
      <GmailConsent />
    </Suspense>
  );
}
