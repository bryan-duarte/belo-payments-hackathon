"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { authorizedFetch } from "@/lib/api";
import type { OnboardingMessage } from "@/lib/onboardingTypes";

const MESSAGE_EVENT = "onboarding_message";
const FRAME_SEPARATOR = "\n\n";
const EVENT_PREFIX = "event: ";
const DATA_PREFIX = "data: ";
const FIRST_RETRY_DELAY_MS = 1000;
const MAX_RETRY_DELAY_MS = 15000;
const RECONNECTING_TEXT = "Se cortó la conexión. Reconectando...";

type OnboardingStream = {
  messages: OnboardingMessage[];
  merge: (incoming: OnboardingMessage[]) => void;
  error: string | null;
};

/** Dedup by `seq`. A copy that says the form is answered wins over an open one. */
export function mergeMessages(
  current: OnboardingMessage[],
  incoming: OnboardingMessage[],
): OnboardingMessage[] {
  const bySeq = new Map(current.map((message) => [message.seq, message]));
  for (const message of incoming) {
    const known = bySeq.get(message.seq);
    if (!known || (message.answered && !known.answered)) {
      bySeq.set(message.seq, message);
    }
  }
  return [...bySeq.values()].sort((first, second) => first.seq - second.seq);
}

function parseFrame(frame: string): OnboardingMessage | null {
  const lines = frame.split("\n");
  const eventLine = lines.find((line) => line.startsWith(EVENT_PREFIX));
  const dataLine = lines.find((line) => line.startsWith(DATA_PREFIX));
  if (eventLine?.slice(EVENT_PREFIX.length) !== MESSAGE_EVENT || !dataLine) {
    return null;
  }
  return JSON.parse(dataLine.slice(DATA_PREFIX.length)) as OnboardingMessage;
}

async function readStream(
  since: number,
  signal: AbortSignal,
  onOpen: () => void,
  onMessage: (message: OnboardingMessage) => void,
): Promise<void> {
  const response = await authorizedFetch(`/onboarding/events?since=${since}`, {
    signal,
  });
  if (!response.body) return;
  onOpen();
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const frames = buffer.split(FRAME_SEPARATOR);
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      const message = parseFrame(frame);
      if (message) onMessage(message);
    }
  }
}

function wait(milliseconds: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    const timer = setTimeout(resolve, milliseconds);
    signal.addEventListener("abort", () => {
      clearTimeout(timer);
      resolve();
    });
  });
}

/** Follows /onboarding/events after the last known message and reconnects with backoff. */
export function useOnboardingStream(isEnabled: boolean): OnboardingStream {
  const [messages, setMessages] = useState<OnboardingMessage[]>([]);
  const [error, setError] = useState<string | null>(null);
  const lastSeq = useRef(0);

  const merge = useCallback((incoming: OnboardingMessage[]) => {
    for (const message of incoming) {
      lastSeq.current = Math.max(lastSeq.current, message.seq);
    }
    setMessages((current) => mergeMessages(current, incoming));
  }, []);

  useEffect(() => {
    if (!isEnabled) return;
    const controller = new AbortController();
    const { signal } = controller;

    async function follow() {
      let retryDelay = FIRST_RETRY_DELAY_MS;
      while (!signal.aborted) {
        try {
          await readStream(
            lastSeq.current,
            signal,
            () => {
              retryDelay = FIRST_RETRY_DELAY_MS;
              setError(null);
            },
            (message) => merge([message]),
          );
        } catch {
          if (signal.aborted) return;
        }
        if (signal.aborted) return;
        setError(RECONNECTING_TEXT);
        await wait(retryDelay, signal);
        retryDelay = Math.min(retryDelay * 2, MAX_RETRY_DELAY_MS);
      }
    }

    void follow();
    return () => controller.abort();
  }, [isEnabled, merge]);

  return { messages, merge, error };
}
