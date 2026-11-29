"use client";

import { useState } from "react";
import { AgentWorking } from "@/components/brand/AgentWorking";
import { GHOST_BUTTON_CLASS } from "@/components/console/styles";
import { api } from "@/lib/api";
import type { ScanResult } from "@/lib/types";

function summary(result: ScanResult): string {
  const found = result.created.length;
  if (found === 0) {
    return result.already_known > 0
      ? "Nada nuevo. Tus sugerencias abiertas siguen vigentes."
      : "Todo en orden. Nada requiere tu atención.";
  }
  return `Encontramos ${found} ${found === 1 ? "sugerencia nueva" : "sugerencias nuevas"} en ${result.scanned_transactions} movimientos.`;
}

export function ScanNow({ onScanned }: { onScanned: () => void }) {
  const [isScanning, setIsScanning] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function scan() {
    setIsScanning(true);
    setMessage(null);
    try {
      const result = await api.scanNow();
      setMessage(summary(result));
      onScanned();
    } catch {
      setMessage("El análisis falló. Inténtalo de nuevo.");
    } finally {
      setIsScanning(false);
    }
  }

  return (
    <div className="flex flex-col gap-2">
      <button
        type="button"
        onClick={scan}
        disabled={isScanning}
        className={`${GHOST_BUTTON_CLASS} w-full`}
      >
        {isScanning ? (
          <AgentWorking className="size-4" />
        ) : (
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            className="size-4 shrink-0"
            fill="none"
            stroke="currentColor"
            strokeWidth={1.75}
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7" />
          </svg>
        )}
        {isScanning ? "Analizando..." : "Analizar ahora"}
      </button>
      {message && <output className="text-slate text-xs">{message}</output>}
    </div>
  );
}
