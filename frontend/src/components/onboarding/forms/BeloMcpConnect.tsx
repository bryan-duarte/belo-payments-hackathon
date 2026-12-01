"use client";

import { useEffect, useState } from "react";
import { GHOST_BUTTON_CLASS } from "@/components/console/styles";
import { SimulatedBadge } from "@/components/demo/SimulatedBadge";
import { Icon } from "@/components/onboarding/forms/FormCard";
import { api } from "@/lib/api";
import { useIsDemo } from "@/lib/demo";
import type { BeloConnection } from "@/lib/types";

export const BELO_RETURN_KEY = "kalendium_belo_return";

/** Optional Belo MCP connection, shown next to WhatsApp in onboarding. */
export function BeloMcpConnect({
  onLoaded,
}: {
  /** Tells the step whether Belo is already connected. */
  onLoaded?: (connection: BeloConnection) => void;
}) {
  const [connection, setConnection] = useState<BeloConnection | null>(null);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const isDemo = useIsDemo() === true;

  useEffect(() => {
    api
      .beloConnection()
      .then((loaded) => {
        setConnection(loaded);
        onLoaded?.(loaded);
      })
      .catch(() => undefined);
  }, [onLoaded]);

  async function connect() {
    setIsBusy(true);
    setError(null);
    try {
      const { authorize_url } = await api.startBeloConnect(false);
      try {
        sessionStorage.setItem(BELO_RETURN_KEY, window.location.pathname);
      } catch {
        // Without storage Belo returns to the console page.
      }
      window.location.assign(authorize_url);
    } catch {
      setError("Belo no respondió. Puedes conectarlo después en Cuenta Belo.");
      setIsBusy(false);
    }
  }

  const isConnected = connection?.status === "connected";
  return (
    <div className="flex flex-col gap-3 rounded-2xl bg-cloud p-4 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-[10px] bg-porcelain text-inkstone">
          <Icon name={isConnected ? "check" : "bank"} className="size-[18px]" />
        </span>
        <div className="flex flex-col gap-0.5 text-[13px] leading-[1.5]">
          <span className="flex flex-wrap items-center gap-2 font-medium text-inkstone">
            {isConnected ? "Cuenta Belo conectada" : "Conecta tu cuenta Belo"}
            <span className="rounded-full bg-inkstone px-2 py-0.5 text-[11px] font-medium text-white">
              MCP
            </span>
            {isDemo && <SimulatedBadge />}
          </span>
          <span className="text-slate">
            {isDemo && !isConnected
              ? "En la demostración la conexión es simulada: verás la pantalla de permisos de Belo sin entregar tu cuenta real."
              : isConnected
                ? "El agente ve tus saldos y movimientos a través del Belo MCP."
                : "Con el Belo MCP el agente ve tus saldos y prepara tus pagos. Cada pago lo apruebas tú en Belo."}
          </span>
          {error && (
            <span role="alert" className="text-inkstone">
              {error}
            </span>
          )}
        </div>
      </div>
      {connection && !isConnected && (
        <button
          type="button"
          disabled={isBusy}
          onClick={() => void connect()}
          className={`${GHOST_BUTTON_CLASS} shrink-0 bg-porcelain hover:bg-mist`}
        >
          {isBusy ? "Abriendo Belo..." : "Conectar Belo"}
        </button>
      )}
    </div>
  );
}
