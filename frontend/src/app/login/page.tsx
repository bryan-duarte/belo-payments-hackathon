"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";
import { Wordmark } from "@/components/brand/Wordmark";
import {
  ERROR_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api, tokenStore } from "@/lib/api";
import type { TokenResponse } from "@/lib/types";

const HOME_PATH = "/calendar";
const ONBOARDING_PATH = "/onboarding";
const NICKNAME_PATTERN = "[A-Za-z0-9_]{3,20}";
const NICKNAME_REGEX = /^[A-Za-z0-9_]{3,20}$/;
const NICKNAME_MAX_LENGTH = 20;
const NICKNAME_INPUT_ID = "nickname";

const TEXT_LINK_CLASS =
  "rounded-full text-sm text-slate transition-colors hover:text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet";

type Mode = "loading" | "nickname" | "email";

function loginErrorMessage(error: unknown, mode: Mode): string {
  if (error instanceof ApiError && error.status === 401) {
    return "Correo o contraseña incorrectos.";
  }
  if (
    error instanceof ApiError &&
    error.status === 404 &&
    mode === "nickname"
  ) {
    return "El registro con apodo está cerrado por ahora.";
  }
  if (error instanceof ApiError && error.status === 422) {
    return "Usa de 3 a 20 letras, números o guiones bajos.";
  }
  return "No pudimos conectar con el servidor. Inténtalo de nuevo.";
}

function initials(nickname: string): string {
  const parts = nickname.split("_").filter(Boolean);
  const letters =
    parts.length > 1 ? `${parts[0][0]}${parts[1][0]}` : nickname.slice(0, 2);
  return letters.toUpperCase();
}

function CheckIcon() {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.75}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="size-3.5 shrink-0"
    >
      <path d="m5.5 12.5 4 4 9-9.5" />
    </svg>
  );
}

// The ribbon is shown whole at full width, never cropped or stretched, so it stays sharp.
// Its top two thirds are white, so it reads as the page floor rather than a band.
function RibbonFloor() {
  return (
    <Image
      src="/images/signin-ribbon.webp"
      alt=""
      width={2560}
      height={1440}
      loading="eager"
      sizes="100vw"
      className="pointer-events-none absolute inset-x-0 bottom-0 h-auto w-full select-none"
    />
  );
}

function LoadingHero() {
  return (
    <div aria-busy="true" className="flex w-full flex-col items-center gap-6">
      <span className="h-3 w-44 animate-pulse rounded-full bg-cloud" />
      <span className="h-20 w-full animate-pulse rounded-2xl bg-cloud md:h-28" />
      <span className="h-20 w-full animate-pulse rounded-3xl bg-cloud" />
    </div>
  );
}

const DEMO_SIMULATED = ["Gmail", "WhatsApp", "Belo MCP", "Extractos"];

function DemoEntry({
  isOpening,
  error,
  onEnter,
  isNarrow,
}: {
  isNarrow: boolean;
  isOpening: boolean;
  error: string | null;
  onEnter: () => void;
}) {
  return (
    <section
      aria-labelledby="demo-entry-title"
      className={`order-last flex w-full flex-col gap-4 rounded-3xl bg-inkstone p-5 text-white sm:p-6 ${isNarrow ? "max-w-md" : ""}`}
    >
      <div
        className={`flex flex-col gap-4 ${isNarrow ? "" : "sm:flex-row sm:items-center sm:justify-between sm:gap-6"}`}
      >
        <div className="flex min-w-0 flex-col gap-1.5">
          <p className="font-medium text-[12px] text-violet-on-dark uppercase tracking-[0.08em]">
            Modo demostración
          </p>
          <h2
            id="demo-entry-title"
            className="text-balance font-display font-semibold text-[20px] leading-[1.25] tracking-[-0.01em]"
          >
            Prueba Kalendium sin conectar tus cuentas
          </h2>
          <p className="text-pretty text-[13px] text-white/70 leading-[1.5]">
            Abre una cuenta nueva con los datos ficticios de Camila Rojas. La IA
            trabaja de verdad sobre ellos; ninguna conexión es real.
          </p>
        </div>
        <button
          type="button"
          disabled={isOpening}
          onClick={onEnter}
          className="inline-flex min-h-12 shrink-0 items-center justify-center rounded-full bg-white px-6 font-medium text-[15px] text-inkstone transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isOpening
            ? "Abriendo la demo..."
            : "Probar con datos de demostración"}
        </button>
      </div>
      <ul className="flex flex-wrap gap-2" aria-label="Conexiones simuladas">
        {DEMO_SIMULATED.map((name) => (
          <li
            key={name}
            className="rounded-full bg-white/10 px-3 py-1 text-[12px] text-white/85"
          >
            {name} simulado
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className="text-[13px] text-white">
          {error}
        </p>
      )}
    </section>
  );
}

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("loading");
  const [canUseNickname, setCanUseNickname] = useState(false);
  const [canUseDemo, setCanUseDemo] = useState(false);
  const [isOpeningDemo, setIsOpeningDemo] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [nickname, setNickname] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    api
      .authConfig()
      .then((config) => {
        setCanUseNickname(config.open_signup);
        setCanUseDemo(config.demo_mode);
        setMode(config.open_signup ? "nickname" : "email");
      })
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

  async function enterDemo() {
    setIsOpeningDemo(true);
    setDemoError(null);
    try {
      const token = await api.demoLogin();
      tokenStore.set(token.access_token);
      router.replace(ONBOARDING_PATH);
    } catch {
      setDemoError("No pude abrir la demostración. Inténtalo de nuevo.");
      setIsOpeningDemo(false);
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

  const isNicknameValid = NICKNAME_REGEX.test(nickname);

  return (
    <main className="relative flex min-h-screen flex-col overflow-hidden bg-porcelain">
      <RibbonFloor />
      <div
        aria-hidden
        className="days-texture pointer-events-none absolute inset-x-0 top-0 h-[280px] text-inkstone [mask-image:linear-gradient(to_bottom,black,transparent)]"
      />
      <header className="relative mx-auto flex w-full max-w-[720px] items-center justify-between gap-4 px-4 py-6 sm:px-8 md:py-8">
        <Link
          href="/"
          aria-label="Volver al inicio"
          className="flex shrink-0 items-center rounded-md text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        >
          <Wordmark />
        </Link>
        {mode === "nickname" && (
          <button
            type="button"
            onClick={() => switchMode("email")}
            className={TEXT_LINK_CLASS}
          >
            ¿Eres del equipo?{" "}
            <span className="font-medium text-inkstone">
              Inicia sesión con tu correo
            </span>
          </button>
        )}
        {mode === "email" && canUseNickname && (
          <button
            type="button"
            onClick={() => switchMode("nickname")}
            className={TEXT_LINK_CLASS}
          >
            ¿Eres jurado?{" "}
            <span className="font-medium text-inkstone">Usa un apodo</span>
          </button>
        )}
      </header>

      <div className="relative mx-auto flex w-full max-w-[720px] flex-1 flex-col items-center justify-center gap-8 px-4 pt-4 pb-[max(96px,22vw)] sm:px-8">
        {mode === "loading" && <LoadingHero />}

        {mode === "nickname" && (
          <form
            onSubmit={handleNickname}
            className="flex w-full flex-col items-center gap-6"
          >
            <p className="eyebrow w-full">Para el jurado de la hackatón</p>
            <label
              htmlFor={NICKNAME_INPUT_ID}
              className="flex w-full items-center border-inkstone border-b-2 focus-within:border-violet"
            >
              <span className="sr-only">Tu apodo</span>
              <span
                aria-hidden="true"
                className="mr-1 font-display font-semibold text-[clamp(44px,10vw,72px)] text-ash leading-none tracking-[-0.03em]"
              >
                @
              </span>
              <input
                id={NICKNAME_INPUT_ID}
                autoComplete="nickname"
                autoCapitalize="none"
                spellCheck={false}
                required
                pattern={NICKNAME_PATTERN}
                maxLength={NICKNAME_MAX_LENGTH}
                title="De 3 a 20 letras, números o guiones bajos"
                aria-describedby="nickname-rules"
                value={nickname}
                onChange={(event) =>
                  setNickname(event.target.value.replace(/^@/, ""))
                }
                placeholder="tu_nombre"
                className="h-20 w-full min-w-0 bg-transparent font-display font-semibold text-[clamp(44px,10vw,72px)] text-inkstone leading-none tracking-[-0.03em] caret-violet outline-none placeholder:text-ash md:h-28"
              />
            </label>
            <div className="flex w-full justify-between gap-4 text-slate text-sm">
              <span id="nickname-rules" className="flex items-center gap-1.5">
                {isNicknameValid && <CheckIcon />}
                {nickname.length} de {NICKNAME_MAX_LENGTH} caracteres: letras,
                números y guiones bajos
              </span>
              <span className="hidden shrink-0 sm:inline">Presiona Enter</span>
            </div>
            {error && (
              <p role="alert" className={`${ERROR_CLASS} w-full`}>
                {error}
              </p>
            )}
            <div className="flex w-full flex-col gap-4 rounded-3xl bg-cloud p-4 sm:flex-row sm:items-center sm:pl-5">
              <div className="flex min-w-0 flex-1 items-center gap-4">
                <span
                  aria-hidden="true"
                  className="flex size-11 shrink-0 items-center justify-center rounded-full bg-porcelain font-display font-semibold text-inkstone"
                >
                  {nickname ? initials(nickname) : "@"}
                </span>
                <div className="min-w-0">
                  <p className="truncate font-display font-semibold text-inkstone">
                    @{nickname || "tu_nombre"}
                  </p>
                  <p className="text-pretty text-slate text-sm">
                    Tu propia cuenta con un banco Belo simulado. Sin contraseña
                    ni correo.
                  </p>
                </div>
              </div>
              <button
                type="submit"
                disabled={isSubmitting || !isNicknameValid}
                className={`${PRIMARY_BUTTON_CLASS} min-h-12 shrink-0 px-7 text-[15px]`}
              >
                {isSubmitting ? "Abriendo tu banco..." : "Entrar"}
              </button>
            </div>
            <p className="w-full text-pretty text-smoke text-xs leading-[1.5]">
              Este atajo existe solo para agilizar la evaluación. Quien escriba
              el mismo apodo abre la misma cuenta, y no se mueve dinero real.
            </p>
          </form>
        )}

        {mode !== "loading" && canUseDemo && (
          <DemoEntry
            isNarrow={mode === "email"}
            isOpening={isOpeningDemo}
            error={demoError}
            onEnter={() => void enterDemo()}
          />
        )}

        {mode === "email" && (
          <form
            onSubmit={handleEmail}
            className="flex w-full max-w-md flex-col gap-5 rounded-[36px] bg-cloud p-8 sm:p-10"
          >
            <div className="flex flex-col gap-1">
              <h1 className={PAGE_HEADING_CLASS}>Iniciar sesión</h1>
              <p className="text-slate text-sm">
                Paga dentro de tu presupuesto, o pregunta antes.
              </p>
            </div>
            <label className="flex flex-col gap-1.5 text-sm text-inkstone">
              Correo
              <input
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className={INPUT_CLASS}
              />
            </label>
            <label className="flex flex-col gap-1.5 text-sm text-inkstone">
              Contraseña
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
              {isSubmitting ? "Iniciando sesión..." : "Iniciar sesión"}
            </button>
          </form>
        )}
      </div>
    </main>
  );
}
