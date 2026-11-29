import { Suspense } from "react";
import { CalendarScreen } from "@/components/calendar/CalendarScreen";

export default function CalendarPage() {
  return (
    <Suspense fallback={<div className="min-h-screen" />}>
      <CalendarScreen />
    </Suspense>
  );
}
