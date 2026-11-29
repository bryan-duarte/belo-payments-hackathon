"use client";

import { useEffect, useState } from "react";
import { ApiError, authorizedFetch } from "@/lib/api";
import type { RunEvent } from "@/lib/types";

const TERMINAL_EVENT = "run_finished";
const FRAME_SEPARATOR = "\n\n";
const DATA_PREFIX = "data: ";
const STREAM_ENDED_EARLY =
  "Se detuvieron las actualizaciones en vivo. Recarga la página para ver el estado más reciente.";

type RunStream = { events: RunEvent[]; isDone: boolean; error: string | null };

function mergeEvent(current: RunEvent[], incoming: RunEvent): RunEvent[] {
  const isDuplicate = current.some((event) => event.seq === incoming.seq);
  if (isDuplicate) return current;
  return [...current, incoming].sort((first, second) => first.seq - second.seq);
}

function parseFrame(frame: string): RunEvent | null {
  const dataLine = frame
    .split("\n")
    .find((line) => line.startsWith(DATA_PREFIX));
  if (!dataLine) return null;
  return JSON.parse(dataLine.slice(DATA_PREFIX.length)) as RunEvent;
}

async function readStream(
  runId: string,
  signal: AbortSignal,
  onEvent: (event: RunEvent) => void,
): Promise<boolean> {
  const response = await authorizedFetch(`/agent/runs/${runId}/events`, {
    signal,
  });
  if (!response.body) return false;
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return false;
    buffer += value;
    const frames = buffer.split(FRAME_SEPARATOR);
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const event = parseFrame(frame);
      if (!event) continue;
      onEvent(event);
      if (event.type === TERMINAL_EVENT) return true;
    }
  }
}

export function useRunStream(runId: string): RunStream {
  const [events, setEvents] = useState<RunEvent[]>([]);
  const [isDone, setIsDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    setEvents([]);
    setIsDone(false);
    setError(null);
    readStream(runId, controller.signal, (event) =>
      setEvents((current) => mergeEvent(current, event)),
    )
      .then((sawTerminalEvent) => {
        if (sawTerminalEvent) {
          setIsDone(true);
          return;
        }
        if (!controller.signal.aborted) setError(STREAM_ENDED_EARLY);
      })
      .catch((streamError: unknown) => {
        if (controller.signal.aborted) return;
        setError(
          streamError instanceof ApiError
            ? streamError.message
            : "Se cortó la transmisión en vivo.",
        );
      });
    return () => controller.abort();
  }, [runId]);

  return { events, isDone, error };
}
