import { Suspense } from "react";
import { BeloAccountView } from "@/components/belo/BeloAccountView";

export default function BeloAccountPage() {
  return (
    <Suspense
      fallback={<div className="h-64 animate-pulse rounded-lg bg-sunken" />}
    >
      <BeloAccountView />
    </Suspense>
  );
}
