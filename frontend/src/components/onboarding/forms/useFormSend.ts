"use client";

import { useState } from "react";
import type { OnboardingView } from "@/lib/onboardingTypes";

type FormSend = {
  isSending: boolean;
  error: string | null;
  setError: (error: string | null) => void;
  send: (
    request: () => Promise<OnboardingView>,
    errorText: (error: unknown) => string,
  ) => Promise<boolean>;
};

/** Busy state and inline error shared by the wizard cards. */
export function useFormSend(onView: (view: OnboardingView) => void): FormSend {
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send(
    request: () => Promise<OnboardingView>,
    errorText: (error: unknown) => string,
  ): Promise<boolean> {
    setIsSending(true);
    setError(null);
    try {
      onView(await request());
      return true;
    } catch (sendError) {
      setError(errorText(sendError));
      return false;
    } finally {
      setIsSending(false);
    }
  }

  return { isSending, error, setError, send };
}
