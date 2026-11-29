import { Suspense } from "react";
import { InboxScreen } from "@/components/inbox/InboxScreen";

export default function InboxPage() {
  return (
    <Suspense fallback={<div className="min-h-screen" />}>
      <InboxScreen />
    </Suspense>
  );
}
