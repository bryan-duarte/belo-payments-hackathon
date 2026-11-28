"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  INPUT_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api, tokenStore } from "@/lib/api";
import type { TokenResponse } from "@/lib/types";

const HOME_PATH = "/calendar";
const NICKNAME_PATTERN = "[A-Za-z0-9_]{3,20}";

type Mode = "loading" | "nickname" | "email";

function loginErrorMessage(error: unknown, mode: Mode): string {
  if (error instanceof ApiError && error.status === 401) {
    return "Wrong email or password.";
  }
  if (
    error instanceof ApiError &&
    error.status === 404 &&
    mode === "nickname"
  ) {
    return "Nickname sign-up is closed right now.";
  }
  if (error instanceof ApiError && error.status === 422) {
    return "Use 3 to 20 letters, digits or underscores.";
  }
  return "Could not reach the server. Try again.";
}

function JudgesBanner() {
  return (
    <aside className="flex flex-col gap-1.5 rounded-lg border border-belo/40 bg-belo/5 px-4 py-3 text-sm">
      <p className="font-medium text-belo">For the hackathon judges</p>
      <p className="text-ink">
        Pick an @nickname and you get your own account with its own simulated
        Belo bank. No password, no email.
      </p>
      <p className="text-muted text-xs">
        This shortcut only exists to make judging quick and smooth. It is not
        how Belo would sign people in: anyone who types the same nickname opens
        the same account, and no real money ever moves.
      </p>
    </aside>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("loading");
  const [nickname, setNickname] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    api
      .authConfig()
      .then((config) => setMode(config.open_signup ? "nickname" : "email"))
      .catch(() => setMode("email"));
  }, []);

  async function signIn(request: () => Promise<TokenResponse>) {
    setIsSubmitting(true);
    setError(null);
    try {
      const token = await request();
      tokenStore.set(token.access_token);
      router.replace(HOME_PATH);
    } catch (loginError) {
      setError(loginErrorMessage(loginError, mode));
      setIsSubmitting(false);
    }
  }

  function handleNickname(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void signIn(() => api.nicknameLogin(nickname.replace(/^@/, "")));
  }

  function handleEmail(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void signIn(() => api.login(email, password));
  }

  function switchMode(next: Mode) {
    setError(null);
    setMode(next);
  }

  return (
    <main className="flex min-h-screen items-center justify-center px-5 py-10">
      <div className={`${CARD_CLASS} flex w-full max-w-md flex-col gap-5`}>
        <div className="flex flex-col gap-1">
          <h1 className="font-serif text-[38px] leading-[1.15]">Belo Agent</h1>
          <p className="text-muted text-sm">
            Pay within your budget, or ask first.
          </p>
        </div>
        {mode === "loading" && (
          <div
            className="h-40 animate-pulse rounded-lg bg-sunken"
            aria-busy="true"
          />
        )}
        {mode === "nickname" && (
          <form onSubmit={handleNickname} className="flex flex-col gap-4">
            <JudgesBanner />
            <label className="flex flex-col gap-1.5 text-sm">
              Your nickname
              <span className="flex items-center rounded-lg border border-line focus-within:border-ink">
                <span aria-hidden className="pl-3 text-muted">
                  @
                </span>
                <input
                  autoComplete="nickname"
                  required
                  pattern={NICKNAME_PATTERN}
                  title="3 to 20 letters, digits or underscores"
                  value={nickname}
                  onChange={(event) =>
                    setNickname(event.target.value.replace(/^@/, ""))
                  }
                  placeholder="ada_lovelace"
                  className={`${INPUT_CLASS} border-0 pl-1`}
                />
              </span>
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
              {isSubmitting ? "Opening your bank..." : "Enter"}
            </button>
            <button
              type="button"
              onClick={() => switchMode("email")}
              className="text-muted text-sm hover:text-ink"
            >
              Team member? Sign in with email
            </button>
          </form>
        )}
        {mode === "email" && (
          <form onSubmit={handleEmail} className="flex flex-col gap-4">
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
        )}
      </div>
    </main>
  );
}
