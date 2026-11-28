"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Agenda } from "@/components/calendar/Agenda";
import { ItemPanel } from "@/components/calendar/ItemPanel";
import { MonthGrid } from "@/components/calendar/MonthGrid";
import {
  ERROR_CLASS,
  PAGE_HEADING_CLASS,
  PILL_TOGGLE_CLASS,
} from "@/components/console/styles";
import { api } from "@/lib/api";
import {
  addMonths,
  dayLabel,
  isoDay,
  monthKey,
  monthLabel,
  monthMatrix,
  parseMonthKey,
} from "@/lib/calendarDates";
import type { CalendarWindow } from "@/lib/calendarTypes";

const LEGEND = [
  ["◇", "Research"],
  ["●", "Subscription"],
  ["!", "Bill or card statement"],
  ["★", "Offer"],
];

function Legend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 px-5 py-3 text-muted text-xs md:px-8">
      {LEGEND.map(([mark, label]) => (
        <li key={label} className="flex items-center gap-1.5">
          <span aria-hidden className="font-bold text-ink">
            {mark}
          </span>
          {label}
        </li>
      ))}
      <li className="flex items-center gap-1.5">
        <span
          aria-hidden
          className="flex size-4 items-center justify-center rounded-full bg-belo font-bold text-[10px] text-white"
        >
          !
        </span>
        Needs you
      </li>
    </ul>
  );
}

export function CalendarScreen() {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [today] = useState(() => new Date());
  const [year, monthIndex] = parseMonthKey(searchParams.get("month"), today);
  const selectedItemId = searchParams.get("item");
  const [calendarWindow, setCalendarWindow] = useState<CalendarWindow | null>(
    null,
  );
  const [loadError, setLoadError] = useState<string | null>(null);
  const [focusDay, setFocusDay] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const weeks = monthMatrix(year, monthIndex);
  const start = isoDay(weeks[0][0]);
  const end = isoDay(weeks[weeks.length - 1][6]);
  const todayKey = isoDay(today);

  // biome-ignore lint/correctness/useExhaustiveDependencies: refreshKey is the reload signal
  useEffect(() => {
    let isCancelled = false;
    setCalendarWindow(null);
    api
      .calendar(start, end)
      .then((loaded) => {
        if (isCancelled) return;
        setCalendarWindow(loaded);
        setLoadError(null);
      })
      .catch(() => {
        if (!isCancelled) setLoadError("The calendar could not be loaded.");
      });
    return () => {
      isCancelled = true;
    };
  }, [start, end, refreshKey]);

  const navigate = useCallback(
    (month: string, itemId: string | null) => {
      const query = new URLSearchParams({ month });
      if (itemId) query.set("item", itemId);
      router.replace(`${pathname}?${query}`, { scroll: false });
    },
    [router, pathname],
  );

  const currentMonth = monthKey(year, monthIndex);
  const selectItem = (itemId: string | null) => navigate(currentMonth, itemId);
  const moveMonth = (delta: number) => {
    setFocusDay(null);
    navigate(monthKey(...addMonths(year, monthIndex, delta)), selectedItemId);
  };
  const goToday = () => {
    setFocusDay(null);
    navigate(monthKey(today.getFullYear(), today.getMonth()), selectedItemId);
  };

  const monthStart = isoDay(new Date(year, monthIndex, 1));
  const monthEnd = isoDay(new Date(year, monthIndex + 1, 0));
  const agendaFrom = todayKey > monthStart ? todayKey : monthStart;
  const allEntries = calendarWindow?.entries ?? [];
  const agendaEntries = focusDay
    ? allEntries.filter((entry) => entry.on === focusDay)
    : allEntries.filter(
        (entry) => entry.on >= agendaFrom && entry.on <= monthEnd,
      );
  const agendaTitle = focusDay
    ? dayLabel(focusDay)
    : agendaFrom === todayKey
      ? "From today"
      : "This month";

  return (
    <div data-wide className="flex min-h-screen flex-col">
      <header className="flex flex-col gap-4 border-line border-b px-5 py-6 md:flex-row md:items-end md:justify-between md:px-8">
        <div className="flex flex-col gap-1">
          <h1 className={PAGE_HEADING_CLASS}>Calendar</h1>
          <p className="text-muted text-sm">
            What the agent pays attention to for you, day by day.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <p
            aria-live="polite"
            className="mr-2 font-serif text-2xl first-letter:uppercase"
          >
            {monthLabel(year, monthIndex)}
          </p>
          <button
            type="button"
            aria-label="Previous month"
            onClick={() => moveMonth(-1)}
            className={PILL_TOGGLE_CLASS}
          >
            ‹
          </button>
          <button type="button" onClick={goToday} className={PILL_TOGGLE_CLASS}>
            Today
          </button>
          <button
            type="button"
            aria-label="Next month"
            onClick={() => moveMonth(1)}
            className={PILL_TOGGLE_CLASS}
          >
            ›
          </button>
        </div>
      </header>
      {loadError && (
        <div className="m-5 flex items-center gap-3">
          <p role="alert" className={ERROR_CLASS}>
            {loadError}
          </p>
          <button
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            className={PILL_TOGGLE_CLASS}
          >
            Retry
          </button>
        </div>
      )}
      <div className="grid flex-1 lg:grid-cols-[1fr_minmax(18rem,24rem)]">
        <section aria-label="Month" className="hidden min-w-0 flex-col md:flex">
          <div className="px-5 pt-5 md:px-8">
            <MonthGrid
              weeks={weeks}
              monthIndex={monthIndex}
              entries={allEntries}
              today={todayKey}
              selectedItemId={selectedItemId}
              isLoading={calendarWindow === null && loadError === null}
              onSelect={selectItem}
              onShowDay={setFocusDay}
            />
          </div>
          <Legend />
        </section>
        <aside className="flex min-w-0 flex-col border-line lg:sticky lg:top-0 lg:max-h-screen lg:overflow-y-auto lg:border-l">
          {selectedItemId ? (
            <ItemPanel
              key={selectedItemId}
              itemId={selectedItemId}
              onClose={() => selectItem(null)}
              onChanged={() => setRefreshKey((key) => key + 1)}
            />
          ) : (
            <Agenda
              title={agendaTitle}
              entries={agendaEntries}
              selectedItemId={selectedItemId}
              isLoading={calendarWindow === null && loadError === null}
              onSelect={selectItem}
              onReset={focusDay ? () => setFocusDay(null) : null}
            />
          )}
        </aside>
      </div>
    </div>
  );
}
