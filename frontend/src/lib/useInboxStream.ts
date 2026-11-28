"use client";

import { useEffect, useRef, useState } from "react";
import { authorizedFetch } from "@/lib/api";

const FRAME_SEPARATOR = "\n\n";
const CHANGE_EVENT_LINE = "event: inbox_changed";
const RECONNECT_DELAYS_MS = [1000, 2000, 5000, 10000];

export type StreamState = "connecting" | "live" | "offline";

async function followInbox(
  signal: AbortSignal,
  onOpen: () => void,
  onChange: () => void,
): Promise<void> {
  const response = await authorizedFetch("/inbox/events", { signal });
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
    if (frames.some((frame) => frame.includes(CHANGE_EVENT_LINE))) onChange();
  }
}

/**
 * Follows the user's inbox channel and calls `onChange` whenever a run, an
 * approval or a suggestion changes. It also calls `onChange` after every
 * reconnect, so nothing missed while offline stays stale.
 */
export function useInboxStream(onChange: () => void): StreamState {
  const [state, setState] = useState<StreamState>("connecting");
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  useEffect(() => {
    const controller = new AbortController();
    let attempt = 0;

    async function connectForever() {
      while (!controller.signal.aborted) {
        try {
          await followInbox(
            controller.signal,
            () => {
              if (attempt > 0) onChangeRef.current();
              attempt = 0;
              setState("live");
            },
            () => onChangeRef.current(),
          );
        } catch {
          if (controller.signal.aborted) return;
        }
        setState("offline");
        const delay =
          RECONNECT_DELAYS_MS[
            Math.min(attempt, RECONNECT_DELAYS_MS.length - 1)
          ];
        attempt += 1;
        await new Promise((resolve) => setTimeout(resolve, delay));
      }
    }

    void connectForever();
    return () => controller.abort();
  }, []);

  return state;
}
