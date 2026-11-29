import { Suspense } from "react";
import { StatementsView } from "@/components/ledger/StatementsView";

export default function StatementsPage() {
  return (
    <Suspense
      fallback={<div className="h-64 animate-pulse rounded-2xl bg-cloud" />}
    >
      <StatementsView />
    </Suspense>
  );
}
