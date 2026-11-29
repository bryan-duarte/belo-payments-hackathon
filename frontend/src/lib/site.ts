// Public site facts shared by metadata, the manifest, robots.txt and the sitemap.
const DEFAULT_SITE_URL = "http://localhost:3000";

export const SITE_URL = new URL(
  process.env.NEXT_PUBLIC_SITE_URL ?? DEFAULT_SITE_URL,
).origin;

export const SITE_NAME = "Kalendium";
export const SITE_TITLE = "Kalendium | Your bills, paid on time from Belo";
export const SITE_DESCRIPTION =
  "Forward a bill on WhatsApp or let it land in Gmail. An agent plans the payment, checks it against your rules and prepares the Belo order.";

// Pages that anyone can open. Everything else needs a session and stays out of search.
export const PUBLIC_PATHS = ["/", "/login"];
