import Link from "next/link";
import { Wordmark } from "@/components/brand/Wordmark";
import { PRIMARY_BUTTON_CLASS } from "@/components/console/styles";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col bg-porcelain">
      <header className="mx-auto flex h-16 w-full max-w-[720px] items-center px-5 sm:px-8">
        <Link
          href="/"
          aria-label="Ir al inicio de Kalendium"
          className="flex shrink-0 items-center rounded-md text-inkstone focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
        >
          <Wordmark />
        </Link>
      </header>
      <main className="mx-auto flex w-full max-w-[720px] flex-1 flex-col items-start justify-center gap-5 px-5 pb-24 sm:px-8">
        <p className="eyebrow">Error 404</p>
        <h1 className="font-display font-semibold text-[32px] text-inkstone leading-[1.15] tracking-[-0.02em]">
          No encontramos esta página
        </h1>
        <p className="max-w-[52ch] text-[15px] text-slate leading-[1.6]">
          Puede que el enlace esté incompleto o que la página se haya movido.
        </p>
        <div className="flex flex-wrap gap-3">
          <Link href="/" className={PRIMARY_BUTTON_CLASS}>
            Volver al inicio
          </Link>
          <Link
            href="/calendar"
            className="inline-flex min-h-10 items-center rounded-full px-4 font-medium text-inkstone text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-violet"
          >
            Ir a la consola
          </Link>
        </div>
      </main>
    </div>
  );
}
