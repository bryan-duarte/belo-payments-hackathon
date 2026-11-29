"use client";

import { type FormEvent, useState } from "react";
import { ERROR_CLASS, PRIMARY_BUTTON_CLASS } from "@/components/console/styles";
import { ApiError, api, GuardrailBlockedError } from "@/lib/api";
import type { RunView } from "@/lib/types";

const MIN_INSTRUCTION_LENGTH = 3;
const MAX_INSTRUCTION_LENGTH = 2000;

function startErrorMessage(error: unknown): string {
  if (error instanceof GuardrailBlockedError) {
    const reason = error.violations[0]?.message;
    return reason ? `${error.message} ${reason}` : error.message;
  }
  if (error instanceof ApiError) return error.message;
  return "Could not start the run. Try again.";
}

export function AskAgent({ onStarted }: { onStarted: (run: RunView) => void }) {
  const [instruction, setInstruction] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const trimmed = instruction.trim();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSending(true);
    setError(null);
    try {
      const run = await api.startRun(trimmed);
      setInstruction("");
      onStarted(run);
    } catch (startError) {
      setError(startErrorMessage(startError));
    } finally {
      setIsSending(false);
    }
  }

  return (
    <form onSubmit={submit} className="flex w-full flex-col gap-2 md:max-w-md">
      <div className="flex items-center gap-2 rounded-[10px] border border-ash bg-porcelain py-1 pr-1 pl-3 transition-colors focus-within:border-inkstone focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-violet">
        <label htmlFor="ask-agent" className="sr-only">
          Ask the agent
        </label>
        <input
          id="ask-agent"
          value={instruction}
          maxLength={MAX_INSTRUCTION_LENGTH}
          disabled={isSending}
          onChange={(event) => setInstruction(event.target.value)}
          placeholder="Ask the agent, for example: Pay the 21,500 ARS Edesur bill"
          className="min-h-8 min-w-0 flex-1 bg-transparent text-inkstone text-sm outline-none placeholder:text-smoke disabled:text-slate"
        />
        <button
          type="submit"
          disabled={isSending || trimmed.length < MIN_INSTRUCTION_LENGTH}
          className={`${PRIMARY_BUTTON_CLASS} shrink-0`}
        >
          {isSending ? "Sending..." : "Send"}
        </button>
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </form>
  );
}
