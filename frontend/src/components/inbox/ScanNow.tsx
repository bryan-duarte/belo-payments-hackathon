"use client";

import { useState } from "react";
import { GHOST_BUTTON_CLASS } from "@/components/console/styles";
import { api } from "@/lib/api";
import type { ScanResult } from "@/lib/types";

function summary(result: ScanResult): string {
  const found = result.created.length;
  if (found === 0) {
    return result.already_known > 0
      ? "Nothing new. Your open suggestions are still current."
      : "All clear. Nothing needs your attention.";
  }
  return `Found ${found} new ${found === 1 ? "suggestion" : "suggestions"} in ${result.scanned_transactions} transactions.`;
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
      setMessage("The scan failed. Try again.");
    } finally {
      setIsScanning(false);
    }
  }

  return (
    <div className="flex flex-col items-start gap-1 lg:items-end">
      <button
        type="button"
        onClick={scan}
        disabled={isScanning}
        className={`${GHOST_BUTTON_CLASS} shrink-0`}
      >
        {isScanning ? "Scanning..." : "Scan now"}
      </button>
      {message && <output className="text-muted text-xs">{message}</output>}
    </div>
  );
}
