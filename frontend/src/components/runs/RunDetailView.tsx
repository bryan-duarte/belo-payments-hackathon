"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ERROR_CLASS, PAGE_HEADING_CLASS } from "@/components/console/styles";
import { OperationCard } from "@/components/runs/OperationCard";
import { StatusTag } from "@/components/runs/StatusTag";
import { StepTimeline } from "@/components/runs/StepTimeline";
import { api } from "@/lib/api";
import type { RunDetail } from "@/lib/types";
import { useRunStream } from "@/lib/useRunStream";

const RUN_LOAD_ERROR = "Could not load this run.";

export function RunDetailView() {
  const { id: runId } = useParams<{ id: string }>();
  const { events, isDone, error: streamError } = useRunStream(runId);
  const [run, setRun] = useState<RunDetail | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const streamStopped = isDone || streamError !== null;

  // biome-ignore lint/correctness/useExhaustiveDependencies: streamStopped triggers a re-fetch of the final run once the live stream ends
  useEffect(() => {
    api
      .run(runId)
      .then(setRun)
      .catch(() => setLoadError(RUN_LOAD_ERROR));
  }, [runId, streamStopped]);

  if (loadError) {
    return (
      <p role="alert" className={ERROR_CLASS}>
        {loadError}
      </p>
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <Link href="/runs" className="text-muted text-sm hover:text-belo">
          All runs
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <h1 className={PAGE_HEADING_CLASS}>
            {run ? `"${run.instruction}"` : "Loading run"}
          </h1>
          {run && <StatusTag status={run.status} />}
        </div>
      </div>
      <section className="flex flex-col gap-3">
        <h2 className="font-medium">Steps</h2>
        {events.length === 0 && !streamError && (
          <p className="text-muted text-sm">Waiting for the agent...</p>
        )}
        <StepTimeline events={events} />
        {streamError && (
          <p role="alert" className={ERROR_CLASS}>
            {streamError}
          </p>
        )}
      </section>
      {run?.operation && (
        <section className="flex flex-col gap-3">
          <h2 className="font-medium">Payment</h2>
          <OperationCard operation={run.operation} />
        </section>
      )}
    </div>
  );
}
