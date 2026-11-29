import type { MetadataRoute } from "next";
import { SITE_URL } from "@/lib/site";

// The console and onboarding need a session, so crawlers only get the landing and sign in.
const PRIVATE_PATHS = [
  "/calendar",
  "/inbox",
  "/approvals",
  "/rules",
  "/memories",
  "/history",
  "/webhooks",
  "/belo",
  "/onboarding",
];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: PRIVATE_PATHS },
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}
