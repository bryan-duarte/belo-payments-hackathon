// Public site facts shared by metadata, the manifest, robots.txt and the sitemap.
const DEFAULT_SITE_URL = "http://localhost:3000";

export const SITE_URL = new URL(
  process.env.NEXT_PUBLIC_SITE_URL ?? DEFAULT_SITE_URL,
).origin;

export const SITE_NAME = "Kalendium";
export const SITE_TITLE =
  "Kalendium | Tus cuentas, pagadas a tiempo desde Belo";
export const SITE_DESCRIPTION =
  "Reenvía una cuenta por WhatsApp o deja que llegue a Gmail. Un agente planifica el pago, lo revisa contra tus reglas y prepara la orden en Belo.";

// Pages that anyone can open. Everything else needs a session and stays out of search.
export const PUBLIC_PATHS = ["/", "/login"];
