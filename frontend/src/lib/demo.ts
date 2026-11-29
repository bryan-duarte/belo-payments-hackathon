"use client";

import { useEffect, useState } from "react";
import { api, tokenStore } from "@/lib/api";

let cachedIsDemo: Promise<boolean> | null = null;
let cachedToken: string | null = null;

/** Whether the signed-in account is a demo account. Asked once per session token. */
export function isDemoAccount(): Promise<boolean> {
  const token = tokenStore.get();
  if (token === null) return Promise.resolve(false);
  if (cachedIsDemo === null || cachedToken !== token) {
    cachedToken = token;
    cachedIsDemo = api
      .me()
      .then((user) => user.is_demo)
      .catch(() => {
        cachedIsDemo = null;
        return false;
      });
  }
  return cachedIsDemo;
}

/** null while unknown, then true for demo accounts. */
export function useIsDemo(): boolean | null {
  const [isDemo, setIsDemo] = useState<boolean | null>(null);
  useEffect(() => {
    let isCancelled = false;
    isDemoAccount().then((value) => !isCancelled && setIsDemo(value));
    return () => {
      isCancelled = true;
    };
  }, []);
  return isDemo;
}
