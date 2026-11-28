"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api, tokenStore } from "@/lib/api";

const HOME_PATH = "/runs";

function loginErrorMessage(error: unknown): string {
  if (error instanceof ApiError && error.status === 401) {
    return "Wrong email or password.";
  }
  return "Could not reach the server. Try again.";
}

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsSubmitting(true);
    setError(null);
    try {
      const token = await api.login(email, password);
      tokenStore.set(token.access_token);
      router.replace(HOME_PATH);
    } catch (loginError) {
      setError(loginErrorMessage(loginError));
      setIsSubmitting(false);
    }
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-5">
      <form
        onSubmit={handleSubmit}
        className={`${CARD_CLASS} flex w-full max-w-sm flex-col gap-4`}
      >
        <div className="flex flex-col gap-1">
          <h1 className="font-serif text-[38px] leading-[1.15]">Belo Agent</h1>
          <p className="text-muted text-sm">
            Pay within your budget, or ask first.
          </p>
        </div>
        <label className="flex flex-col gap-1.5 text-sm">
          Email
          <input
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className={INPUT_CLASS}
          />
        </label>
        <label className="flex flex-col gap-1.5 text-sm">
          Password
          <input
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className={INPUT_CLASS}
          />
        </label>
        {error && (
          <p role="alert" className={ERROR_CLASS}>
            {error}
          </p>
        )}
        <button
          type="submit"
          disabled={isSubmitting}
          className={PRIMARY_BUTTON_CLASS}
        >
          {isSubmitting ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}
