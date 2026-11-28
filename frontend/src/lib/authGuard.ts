"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { tokenStore } from "@/lib/api";

const LOGIN_PATH = "/login";

/** For pages outside the console shell: sends a signed-out user to /login. */
export function useRequireToken(): boolean {
  const router = useRouter();
  const [isSignedIn, setIsSignedIn] = useState(false);

  useEffect(() => {
    if (tokenStore.get() === null) {
      router.replace(LOGIN_PATH);
      return;
    }
    setIsSignedIn(true);
  }, [router]);

  return isSignedIn;
}
