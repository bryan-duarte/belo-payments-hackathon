import { Suspense } from "react";
import { BeloAccountView } from "@/components/belo/BeloAccountView";

export default function BeloAccountPage() {
  return (
    <Suspense
      fallback={<div className="h-64 animate-pulse rounded-2xl bg-cloud" />}
    >
      <BeloAccountView />
    </Suspense>
  );
}
