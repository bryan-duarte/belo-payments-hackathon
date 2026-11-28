import { Suspense } from "react";
import { RunDetailView } from "@/components/runs/RunDetailView";

export default function RunPage() {
  return (
    <Suspense
      fallback={<div className="h-64 animate-pulse rounded-lg bg-sunken" />}
    >
      <RunDetailView />
    </Suspense>
  );
}
