const DEFAULT_API_URL = "http://localhost:8000";

function apiUrlFromEnvironment(): string {
  const configuredUrl = process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_API_URL;
  return new URL(configuredUrl).origin;
}

export const API_URL = apiUrlFromEnvironment();
