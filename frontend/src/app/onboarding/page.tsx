"use client";

import { Suspense } from "react";
import { OnboardingScreen } from "@/components/onboarding/OnboardingScreen";
import { useRequireToken } from "@/lib/authGuard";

export default function OnboardingPage() {
  const isSignedIn = useRequireToken();
  if (!isSignedIn) return null;
  return (
    <Suspense fallback={null}>
      <OnboardingScreen />
    </Suspense>
  );
}
