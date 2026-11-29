"use client";

import Image from "next/image";
import { type FormEvent, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PAGE_SUBHEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
  SECTION_HEADING_CLASS,
} from "@/components/console/styles";
import { MemoryFields } from "@/components/memory/MemoryFields";
import { MEMORY_CELL_CLASS, MemoryRow } from "@/components/memory/MemoryRow";
import {
  cleanDraft,
  draftError,
  EMPTY_DRAFT,
  errorMessage,
  KIND_LABELS,
  SOURCE_LABELS,
} from "@/components/memory/memoryDraft";
import { api } from "@/lib/api";
import type {
  MemoryCreate,
  MemoryKind,
  MemoryRecord,
  MemorySource,
} from "@/lib/types";

const ALL = "all";
const FILTER_SELECT_CLASS =
  "h-10 cursor-pointer rounded-[10px] border border-mist bg-porcelain pr-8 pl-3 text-inkstone text-sm transition-colors hover:border-ash focus-visible:border-violet focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-violet-soft";
const HEAD_CELL_CLASS =
  "border-mist border-b px-3 py-2 text-left align-bottom font-medium text-[13px] text-smoke first:pl-0 last:pr-0";
const COLUMNS = ["Memory", "Kind", "About", "Source", "Changed"];

function PlusIcon() {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      aria-hidden="true"
    >
      <path d="M12 5v14M5 12h14" />
    </svg>
  );
}

function byLastChange(left: MemoryRecord, right: MemoryRecord): number {
  return right.updated_at.localeCompare(left.updated_at);
}

function MemorySkeleton() {
  return (
    <div aria-busy="true" className="flex flex-col">
      <span className="sr-only">Loading what the agent remembers</span>
      {[0, 1, 2, 3, 4].map((row) => (
        <div
          key={row}
          className="flex items-center gap-4 border-mist border-b px-3 py-4"
        >
          <div className="h-5 w-9 animate-pulse rounded-full bg-cloud" />
          <div className="h-4 flex-1 animate-pulse rounded bg-cloud" />
          <div className="hidden h-4 w-20 animate-pulse rounded bg-cloud sm:block" />
          <div className="hidden h-4 w-36 animate-pulse rounded bg-cloud md:block" />
          <div className="h-4 w-12 animate-pulse rounded bg-cloud" />
        </div>
      ))}
    </div>
  );
}

export default function MemoriesPage() {
  const [memories, setMemories] = useState<MemoryRecord[] | null>(null);
  const [draft, setDraft] = useState<MemoryCreate>(EMPTY_DRAFT);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [isAdding, setIsAdding] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [addError, setAddError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [kindFilter, setKindFilter] = useState<MemoryKind | typeof ALL>(ALL);
  const [sourceFilter, setSourceFilter] = useState<MemorySource | typeof ALL>(
    ALL,
  );

  useEffect(() => {
    api
      .memories()
      .then(setMemories)
      .catch(() => setLoadError("Could not load what the agent remembers."));
  }, []);

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const invalid = draftError(draft);
    if (invalid) {
      setAddError(invalid);
      return;
    }
    setIsAdding(true);
    setAddError(null);
    try {
      const created = await api.createMemory(cleanDraft(draft));
      setMemories((current) => [created, ...(current ?? [])]);
      setDraft(EMPTY_DRAFT);
      setIsAddOpen(false);
    } catch (createError) {
      setAddError(errorMessage(createError, "Could not add this memory."));
    } finally {
      setIsAdding(false);
    }
  }

  function closeAdd() {
    setIsAddOpen(false);
    setAddError(null);
  }

  function replaceMemory(updated: MemoryRecord) {
    setMemories((current) =>
      (current ?? []).map((memory) =>
        memory.id === updated.id ? updated : memory,
      ),
    );
  }

  function removeMemory(memoryId: string) {
    setMemories((current) =>
      (current ?? []).filter((memory) => memory.id !== memoryId),
    );
  }

  function clearFilters() {
    setSearch("");
    setKindFilter(ALL);
    setSourceFilter(ALL);
  }

  const activeCount = memories?.filter((memory) => memory.active).length ?? 0;
  const inactiveCount = (memories?.length ?? 0) - activeCount;
  const query = search.trim().toLowerCase();
  const visibleMemories = (memories ?? [])
    .filter(
      (memory) =>
        (kindFilter === ALL || memory.kind === kindFilter) &&
        (sourceFilter === ALL || memory.source === sourceFilter) &&
        (!query ||
          memory.text.toLowerCase().includes(query) ||
          memory.counterparty?.toLowerCase().includes(query)),
    )
    .sort(byLastChange);
  const hasMemories = memories !== null && memories.length > 0;

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex max-w-2xl flex-col gap-1">
          <h1 className={PAGE_HEADING_CLASS}>Memory</h1>
          <p className={PAGE_SUBHEADING_CLASS}>
            {hasMemories
              ? `${activeCount} in use · ${inactiveCount} turned off. `
              : ""}
            The agent uses these as preferences, never as rules: your limits
            always decide whether money moves.
          </p>
        </div>
        {!isAddOpen && (
          <button
            type="button"
            onClick={() => setIsAddOpen(true)}
            className={PRIMARY_BUTTON_CLASS}
          >
            <PlusIcon />
            Remember this
          </button>
        )}
      </div>

      {isAddOpen && (
        <form
          onSubmit={handleAdd}
          className={`${CARD_CLASS} flex flex-col gap-4`}
        >
          <h2 className={SECTION_HEADING_CLASS}>
            What should the agent remember?
          </h2>
          <MemoryFields draft={draft} onChange={setDraft} idPrefix="new" />
          <div className="flex flex-wrap items-center gap-2">
            {addError && (
              <p role="alert" className={ERROR_CLASS}>
                {addError}
              </p>
            )}
            <div className="ml-auto flex gap-2">
              <button
                type="button"
                onClick={closeAdd}
                className={GHOST_BUTTON_CLASS}
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isAdding}
                className={PRIMARY_BUTTON_CLASS}
              >
                {isAdding ? "Adding..." : "Remember this"}
              </button>
            </div>
          </div>
        </form>
      )}

      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}

      {memories === null && !loadError && <MemorySkeleton />}

      {memories !== null && memories.length === 0 && (
        <div className="flex flex-col items-center px-4 pb-16 text-center">
          <Image
            src="/images/empty-pebble.webp"
            alt=""
            width={1024}
            height={1024}
            sizes="288px"
            className="-my-12 size-72"
          />
          <h2 className={`${SECTION_HEADING_CLASS} mt-2`}>
            The agent does not remember anything yet
          </h2>
          <p className="mt-2 max-w-md text-slate text-sm leading-6">
            It learns from your approvals, rejections and instructions. You can
            also tell it something now.
          </p>
          {isAddOpen ? null : (
            <button
              type="button"
              onClick={() => setIsAddOpen(true)}
              className={`${GHOST_BUTTON_CLASS} mt-6`}
            >
              Add a memory
            </button>
          )}
        </div>
      )}

      {hasMemories && (
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <label className="w-full sm:w-72">
              <span className="sr-only">Search memories</span>
              <input
                type="search"
                value={search}
                placeholder="Search memories"
                onChange={(event) => setSearch(event.target.value)}
                className={INPUT_CLASS}
              />
            </label>
            <label>
              <span className="sr-only">Kind</span>
              <select
                value={kindFilter}
                onChange={(event) =>
                  setKindFilter(event.target.value as MemoryKind | typeof ALL)
                }
                className={`${FILTER_SELECT_CLASS} w-40`}
              >
                <option value={ALL}>Kind: All</option>
                {Object.entries(KIND_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    Kind: {label}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <span className="sr-only">Source</span>
              <select
                value={sourceFilter}
                onChange={(event) =>
                  setSourceFilter(
                    event.target.value as MemorySource | typeof ALL,
                  )
                }
                className={`${FILTER_SELECT_CLASS} w-64`}
              >
                <option value={ALL}>Source: All</option>
                {Object.entries(SOURCE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    Source: {label}
                  </option>
                ))}
              </select>
            </label>
            <span className="ml-auto text-[13px] text-slate">
              Sorted by last change
            </span>
          </div>

          <div className="relative overflow-x-auto">
            <table className="w-full min-w-[760px] border-collapse text-sm">
              <thead>
                <tr>
                  <th scope="col" className={`${HEAD_CELL_CLASS} w-14`}>
                    In use
                  </th>
                  {COLUMNS.map((column) => (
                    <th key={column} scope="col" className={HEAD_CELL_CLASS}>
                      {column}
                    </th>
                  ))}
                  <th scope="col" className={HEAD_CELL_CLASS}>
                    <span className="sr-only">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {visibleMemories.map((memory) => (
                  <MemoryRow
                    key={memory.id}
                    memory={memory}
                    onSaved={replaceMemory}
                    onDeleted={removeMemory}
                  />
                ))}
                {visibleMemories.length === 0 && (
                  <tr>
                    <td
                      colSpan={COLUMNS.length + 2}
                      className={`${MEMORY_CELL_CLASS} text-slate`}
                    >
                      No memory matches these filters.{" "}
                      <button
                        type="button"
                        onClick={clearFilters}
                        className="rounded font-medium text-inkstone underline underline-offset-2 focus-visible:outline-2 focus-visible:outline-violet"
                      >
                        Clear filters
                      </button>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
