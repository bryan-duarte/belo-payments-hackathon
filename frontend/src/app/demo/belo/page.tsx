"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { DemoConsent } from "@/components/demo/DemoConsent";
import { api } from "@/lib/api";
import { useRequireToken } from "@/lib/authGuard";

const CONNECTED_PATH = "/belo?status=connected";
const CANCELLED_PATH = "/belo?status=error&reason=access_denied";

const READ_PERMISSIONS = [
  "Ver tus saldos en CLP, USD y USDC",
  "Ver tus movimientos y tus tarjetas",
];
const OPERATE_PERMISSIONS = [
  "Preparar pagos, transferencias y conversiones",
  "Cada pago espera tu aprobación antes de moverse",
];

function BeloConsent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const operate = searchParams.get("operate") === "true";
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isSignedIn = useRequireToken();

  if (!isSignedIn) return null;

  async function allow() {
    setIsBusy(true);
    setError(null);
    try {
      await api.demoAuthorizeBelo(operate);
      router.replace(CONNECTED_PATH);
    } catch {
      setError("No pude simular la conexión. Intenta otra vez.");
      setIsBusy(false);
    }
  }

  return (
    <DemoConsent
      provider="Belo MCP"
      title="Kalendium quiere conectarse a tu cuenta Belo"
      intro="Así se vería la autorización de Belo. En la demostración no hay OAuth real: el agente usa un banco Belo simulado con saldos ficticios."
      permissions={
        operate
          ? [...READ_PERMISSIONS, ...OPERATE_PERMISSIONS]
          : READ_PERMISSIONS
      }
      note="Nada de esto toca dinero real. Puedes desconectar la cuenta simulada cuando quieras desde Cuenta Belo."
      allowLabel="Autorizar conexión simulada"
      isBusy={isBusy}
      error={error}
      onAllow={() => void allow()}
      onCancel={() => router.replace(CANCELLED_PATH)}
    />
  );
}

export default function DemoBeloPage() {
  return (
    <Suspense fallback={null}>
      <BeloConsent />
    </Suspense>
  );
}
