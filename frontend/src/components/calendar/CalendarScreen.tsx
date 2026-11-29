"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Agenda } from "@/components/calendar/Agenda";
import { ItemPanel } from "@/components/calendar/ItemPanel";
import { MonthGrid } from "@/components/calendar/MonthGrid";
import { NeedsYou } from "@/components/calendar/NeedsYou";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PAGE_HEADING_CLASS,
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

const ICON_BUTTON_CLASS =
  "inline-flex size-9 items-center justify-center rounded-full text-inkstone transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet";

function Chevron({ direction }: { direction: "left" | "right" }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className="size-4"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={direction === "left" ? "m15 6-6 6 6 6" : "m9 6 6 6-6 6"} />
    </svg>
  );
}

function Legend() {
  return (
    <ul className="flex gap-4 pt-1 text-[13px] text-slate">
      <li className="flex items-center gap-1.5">
        <i aria-hidden className="size-1.5 rounded-full bg-violet" />
        Te necesita
      </li>
      <li className="flex items-center gap-1.5">
        <i aria-hidden className="size-1.5 rounded-full bg-graphite" />
        Planificado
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
        if (!isCancelled) setLoadError("No pudimos cargar el calendario.");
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
      ? "Desde hoy"
      : "Este mes";
  const isLoading = calendarWindow === null && loadError === null;
  const showDay = (day: string) => {
    setFocusDay(day);
    if (selectedItemId) selectItem(null);
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-[320px_minmax(0,1fr)]">
      <aside
        aria-label="Mes"
        className="flex flex-col gap-6 border-mist border-b px-4 py-8 md:px-8 lg:sticky lg:top-0 lg:max-h-screen lg:overflow-y-auto lg:border-r lg:border-b-0 lg:py-10"
      >
        <h1 className={PAGE_HEADING_CLASS}>Calendario</h1>
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <p
              aria-live="polite"
              className="whitespace-nowrap font-display font-semibold text-base text-inkstone first-letter:uppercase"
            >
              {monthLabel(year, monthIndex)}
            </p>
            <div className="-mr-2 flex items-center">
              <button
                type="button"
                aria-label="Mes anterior"
                onClick={() => moveMonth(-1)}
                className={ICON_BUTTON_CLASS}
              >
                <Chevron direction="left" />
              </button>
              <button
                type="button"
                onClick={goToday}
                className="inline-flex min-h-9 shrink-0 items-center whitespace-nowrap rounded-full px-3 font-medium text-inkstone text-sm transition-colors hover:bg-cloud focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-violet"
              >
                Hoy
              </button>
              <button
                type="button"
                aria-label="Mes siguiente"
                onClick={() => moveMonth(1)}
                className={ICON_BUTTON_CLASS}
              >
                <Chevron direction="right" />
              </button>
            </div>
          </div>
          <MonthGrid
            weeks={weeks}
            monthIndex={monthIndex}
            entries={allEntries}
            today={todayKey}
            selectedDay={focusDay}
            isLoading={isLoading}
            onShowDay={showDay}
          />
          <Legend />
        </div>
        <div className="border-mist border-t pt-6">
          <NeedsYou
            entries={allEntries}
            selectedItemId={selectedItemId}
            isLoading={isLoading}
            onSelect={selectItem}
          />
        </div>
      </aside>
      <div className="flex min-w-0 flex-col gap-6 px-4 py-8 md:px-12 lg:py-10">
        <div className="flex w-full max-w-[960px] flex-col gap-6">
          {loadError && (
            <div className="flex flex-wrap items-center gap-3">
              <p role="alert" className={ERROR_CLASS}>
                {loadError}
              </p>
              <button
                type="button"
                onClick={() => setRefreshKey((key) => key + 1)}
                className={GHOST_BUTTON_CLASS}
              >
                Reintentar
              </button>
            </div>
          )}
          {selectedItemId ? (
            <ItemPanel
              key={selectedItemId}
              itemId={selectedItemId}
              onClose={() => selectItem(null)}
              onChanged={() => setRefreshKey((key) => key + 1)}
            />
          ) : (
            <Agenda
              eyebrow={focusDay ? "Día" : monthLabel(year, monthIndex)}
              title={agendaTitle}
              entries={agendaEntries}
              selectedItemId={selectedItemId}
              isLoading={isLoading}
              onSelect={selectItem}
              onReset={focusDay ? () => setFocusDay(null) : null}
            />
          )}
        </div>
      </div>
    </div>
  );
}
