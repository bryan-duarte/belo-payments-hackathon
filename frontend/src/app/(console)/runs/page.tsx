"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { StatusTag } from "@/components/runs/StatusTag";
import { ApiError, api, GuardrailBlockedError } from "@/lib/api";
import { formatTimestamp } from "@/lib/format";
import type { GuardrailViolation, RunView } from "@/lib/types";

const MIN_INSTRUCTION_LENGTH = 3;
const MAX_INSTRUCTION_LENGTH = 2000;
const SKELETON_ROWS = [0, 1, 2];

type StartFailure = { message: string; violations: GuardrailViolation[] };

function startFailure(error: unknown): StartFailure {
  if (error instanceof GuardrailBlockedError) {
    return { message: error.message, violations: error.violations };
  }
  const message =
    error instanceof ApiError
      ? error.message
      : "Could not start the run. Try again.";
  return { message, violations: [] };
}

function RunList({ runs }: { runs: RunView[] | null }) {
  if (runs === null) {
    return (
      <ul className="flex flex-col gap-2" aria-busy="true">
        {SKELETON_ROWS.map((row) => (
          <li key={row} className="h-16 animate-pulse rounded-lg bg-sunken" />
        ))}
      </ul>
    );
  }
  if (runs.length === 0) {
    return (
      <p className="text-muted text-sm">
        No runs yet. Write an instruction above, for example "Pay the 21,500 ARS
        Edesur bill".
      </p>
    );
  }
  return (
    <ul className="flex flex-col divide-y divide-line rounded-lg border border-line">
      {runs.map((run) => (
        <li key={run.id}>
          <Link
            href={`/runs/${run.id}`}
            className="flex items-center justify-between gap-4 px-4 py-3 transition-colors hover:bg-sunken focus-visible:outline-2 focus-visible:outline-ink"
          >
            <div className="flex min-w-0 flex-col">
              <span className="truncate font-medium text-sm">
                {run.instruction}
              </span>
              <span className="truncate text-muted text-xs">
                {run.summary ?? formatTimestamp(run.created_at)}
              </span>
            </div>
            <StatusTag status={run.status} />
          </Link>
        </li>
      ))}
    </ul>
  );
}

export default function RunsPage() {
  const router = useRouter();
  const [instruction, setInstruction] = useState("");
  const [runs, setRuns] = useState<RunView[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [failure, setFailure] = useState<StartFailure | null>(null);
  const [isStarting, setIsStarting] = useState(false);

  useEffect(() => {
    api
      .runs()
      .then(setRuns)
      .catch(() => setListError("Could not load your runs."));
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsStarting(true);
    setFailure(null);
    try {
      const run = await api.startRun(instruction.trim());
      router.push(`/runs/${run.id}`);
    } catch (startError) {
      setFailure(startFailure(startError));
      setIsStarting(false);
    }
  }

  const canSubmit =
    instruction.trim().length >= MIN_INSTRUCTION_LENGTH && !isStarting;

  return (
    <div className="flex flex-col gap-8">
      <h1 className={PAGE_HEADING_CLASS}>Runs</h1>
      <form
        onSubmit={handleSubmit}
        className={`${CARD_CLASS} flex flex-col gap-3`}
      >
        <label htmlFor="instruction" className="font-medium text-sm">
          What should the agent do?
        </label>
        <textarea
          id="instruction"
          rows={3}
          maxLength={MAX_INSTRUCTION_LENGTH}
          value={instruction}
          onChange={(event) => setInstruction(event.target.value)}
          placeholder="Pay the 21,500 ARS Edesur bill"
          className={INPUT_CLASS}
        />
        {failure && (
          <div role="alert" className={ERROR_CLASS}>
            <p className="font-medium">{failure.message}</p>
            {failure.violations.map((violation) => (
              <p key={violation.code}>{violation.message}</p>
            ))}
          </div>
        )}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={!canSubmit}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isStarting ? "Starting..." : "Start run"}
          </button>
        </div>
      </form>
      <section className="flex flex-col gap-3">
        <h2 className="font-medium">Recent runs</h2>
        {listError ? (
          <p role="alert" className={ERROR_CLASS}>
            {listError}
          </p>
        ) : (
          <RunList runs={runs} />
        )}
      </section>
    </div>
  );
}
