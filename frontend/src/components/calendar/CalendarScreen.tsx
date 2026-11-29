"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { Agenda } from "@/components/calendar/Agenda";
import { type EntryType, entryType } from "@/components/calendar/entryTypes";
import { ItemPanel } from "@/components/calendar/ItemPanel";
import { MonthGrid } from "@/components/calendar/MonthGrid";
import { NeedsYou } from "@/components/calendar/NeedsYou";
import { TypeFilter } from "@/components/calendar/TypeFilter";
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
  const [hiddenTypes, setHiddenTypes] = useState<ReadonlySet<EntryType>>(
    () => new Set(),
  );
  const toggleType = (type: EntryType) =>
    setHiddenTypes((current) => {
      const next = new Set(current);
      if (next.has(type)) next.delete(type);
      else next.add(type);
      return next;
    });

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
    (month: string, itemId: string | null, mode: "push" | "replace") => {
      const query = new URLSearchParams({ month });
      if (itemId) query.set("item", itemId);
      router[mode](`${pathname}?${query}`, { scroll: false });
    },
    [router, pathname],
  );

  // True while the open item was opened with a new history entry, so closing it steps back
  // and the browser or phone back gesture closes the item instead of leaving Calendario.
  const wasPushedRef = useRef(false);
  const currentMonth = monthKey(year, monthIndex);
  const selectItem = (itemId: string | null) => {
    if (itemId === null) {
      if (wasPushedRef.current) {
        wasPushedRef.current = false;
        router.back();
      } else {
        navigate(currentMonth, null, "replace");
      }
      return;
    }
    if (selectedItemId) {
      navigate(currentMonth, itemId, "replace");
    } else {
      wasPushedRef.current = true;
      navigate(currentMonth, itemId, "push");
    }
  };
  const moveMonth = (delta: number) => {
    setFocusDay(null);
    navigate(
      monthKey(...addMonths(year, monthIndex, delta)),
      selectedItemId,
      "replace",
    );
  };
  const goToday = () => {
    setFocusDay(null);
    navigate(
      monthKey(today.getFullYear(), today.getMonth()),
      selectedItemId,
      "replace",
    );
  };

  const monthStart = isoDay(new Date(year, monthIndex, 1));
  const monthEnd = isoDay(new Date(year, monthIndex + 1, 0));
  const agendaFrom = todayKey > monthStart ? todayKey : monthStart;
  const loadedEntries = calendarWindow?.entries ?? [];
  // Settled entries ("Pagado") follow their bill's filter: hiding "Vence"
  // also hides bills that are already paid.
  const allEntries = loadedEntries.filter((entry) => {
    const type = entryType(entry);
    return !hiddenTypes.has(type === "done" ? "due" : type);
  });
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
    <div className="flex min-h-screen flex-col gap-5 px-4 py-8 md:px-8 lg:py-10">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <h1 className={PAGE_HEADING_CLASS}>Calendario</h1>
          <div className="flex items-center gap-1">
            <button
              type="button"
              aria-label="Mes anterior"
              onClick={() => moveMonth(-1)}
              className={ICON_BUTTON_CLASS}
            >
              <Chevron direction="left" />
            </button>
            <p
              aria-live="polite"
              className="min-w-[9.5rem] whitespace-nowrap text-center font-display font-semibold text-inkstone text-lg first-letter:uppercase"
            >
              {monthLabel(year, monthIndex)}
            </p>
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
        <button type="button" onClick={goToday} className={GHOST_BUTTON_CLASS}>
          Hoy
        </button>
      </header>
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
      <NeedsYou
        entries={loadedEntries}
        selectedItemId={selectedItemId}
        onSelect={selectItem}
      />
      <TypeFilter hiddenTypes={hiddenTypes} onToggle={toggleType} />
      <div className="grid items-start gap-8 xl:grid-cols-[minmax(0,1fr)_340px]">
        <section aria-label="Mes" className="min-w-0">
          <MonthGrid
            weeks={weeks}
            monthIndex={monthIndex}
            entries={allEntries}
            today={todayKey}
            selectedDay={focusDay}
            selectedItemId={selectedItemId}
            isLoading={isLoading}
            onShowDay={showDay}
            onSelectItem={selectItem}
          />
        </section>
        <aside
          aria-label="Detalle"
          className="flex min-w-0 flex-col gap-6 xl:sticky xl:top-6 xl:max-h-[calc(100vh-3rem)] xl:overflow-y-auto"
        >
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
        </aside>
      </div>
    </div>
  );
}
