"use client";

import { type FormEvent, useEffect, useState } from "react";
import {
  CARD_CLASS,
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  INPUT_CLASS,
  PAGE_HEADING_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { ApiError, api } from "@/lib/api";
import type {
  MemoryCreate,
  MemoryKind,
  MemoryRecord,
  MemorySource,
} from "@/lib/types";

const MEMORY_KINDS: { value: MemoryKind; label: string }[] = [
  { value: "preference", label: "Preference" },
  { value: "fact", label: "Fact" },
  { value: "feedback", label: "Feedback" },
];
const KIND_LABELS: Record<MemoryKind, string> = {
  preference: "Preference",
  fact: "Fact",
  feedback: "Feedback",
};
const SOURCE_LABELS: Record<MemorySource, string> = {
  run: "Learned from a run",
  approval: "Learned from an approval",
  rejection: "Learned from a rejection",
  manual: "Added by you",
};
const TEXT_MIN_CHARS = 3;
const TEXT_MAX_CHARS = 280;
const EMPTY_DRAFT: MemoryCreate = {
  kind: "preference",
  text: "",
  counterparty: null,
};
const LINK_BUTTON_CLASS =
  "min-h-10 rounded-lg px-2 text-sm text-muted transition-colors hover:text-ink focus-visible:outline-2 focus-visible:outline-ink disabled:opacity-40";

function errorMessage(error: unknown, fallback: string): string {
  return error instanceof ApiError ? error.message : fallback;
}

function draftError(draft: MemoryCreate): string | null {
  const length = draft.text.trim().length;
  if (length < TEXT_MIN_CHARS) return "Write at least a few words.";
  if (length > TEXT_MAX_CHARS) {
    return `Keep it under ${TEXT_MAX_CHARS} characters.`;
  }
  return null;
}

function cleanDraft(draft: MemoryCreate): MemoryCreate {
  const counterparty = draft.counterparty?.trim() || null;
  return { kind: draft.kind, text: draft.text.trim(), counterparty };
}

function formatDate(isoDate: string): string {
  return new Date(isoDate).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });
}

function MemoryFields({
  draft,
  onChange,
  idPrefix,
}: {
  draft: MemoryCreate;
  onChange: (draft: MemoryCreate) => void;
  idPrefix: string;
}) {
  return (
    <div className="flex flex-col gap-3">
      <label
        htmlFor={`${idPrefix}-text`}
        className="flex flex-col gap-1.5 text-sm"
      >
        What should the agent remember?
        <textarea
          id={`${idPrefix}-text`}
          rows={2}
          maxLength={TEXT_MAX_CHARS}
          value={draft.text}
          placeholder="Netflix is fine up to 20 USD without asking."
          onChange={(event) => onChange({ ...draft, text: event.target.value })}
          className={INPUT_CLASS}
        />
      </label>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="flex flex-col gap-1.5 text-sm">
          Kind
          <select
            value={draft.kind}
            onChange={(event) =>
              onChange({ ...draft, kind: event.target.value as MemoryKind })
            }
            className={INPUT_CLASS}
          >
            {MEMORY_KINDS.map((kind) => (
              <option key={kind.value} value={kind.value}>
                {kind.label}
              </option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-sm">
          About (optional)
          <input
            value={draft.counterparty ?? ""}
            placeholder="Netflix"
            onChange={(event) =>
              onChange({ ...draft, counterparty: event.target.value })
            }
            className={INPUT_CLASS}
          />
        </label>
      </div>
    </div>
  );
}

function MemoryCard({
  memory,
  onSaved,
  onDeleted,
}: {
  memory: MemoryRecord;
  onSaved: (memory: MemoryRecord) => void;
  onDeleted: (memoryId: string) => void;
}) {
  const [editDraft, setEditDraft] = useState<MemoryCreate | null>(null);
  const [isConfirmingDelete, setIsConfirmingDelete] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<void>, fallback: string) {
    setIsBusy(true);
    setError(null);
    try {
      await action();
    } catch (actionError) {
      setError(errorMessage(actionError, fallback));
    } finally {
      setIsBusy(false);
    }
  }

  function saveEdit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (editDraft === null) return;
    const invalid = draftError(editDraft);
    if (invalid) {
      setError(invalid);
      return;
    }
    run(async () => {
      onSaved(await api.updateMemory(memory.id, cleanDraft(editDraft)));
      setEditDraft(null);
    }, "Could not save this memory.");
  }

  function toggleActive() {
    run(async () => {
      onSaved(await api.updateMemory(memory.id, { active: !memory.active }));
    }, "Could not change this memory.");
  }

  function deleteMemory() {
    run(async () => {
      await api.deleteMemory(memory.id);
      onDeleted(memory.id);
    }, "Could not delete this memory.");
  }

  if (editDraft !== null) {
    return (
      <li className={CARD_CLASS}>
        <form onSubmit={saveEdit} className="flex flex-col gap-4">
          <MemoryFields
            draft={editDraft}
            onChange={setEditDraft}
            idPrefix={memory.id}
          />
          {error && (
            <p role="alert" className={ERROR_CLASS}>
              {error}
            </p>
          )}
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => {
                setEditDraft(null);
                setError(null);
              }}
              className={GHOST_BUTTON_CLASS}
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isBusy}
              className={PRIMARY_BUTTON_CLASS}
            >
              {isBusy ? "Saving..." : "Save"}
            </button>
          </div>
        </form>
      </li>
    );
  }

  return (
    <li
      className={`${CARD_CLASS} flex flex-col gap-3 ${memory.active ? "" : "opacity-60"}`}
    >
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-full bg-sunken px-2.5 py-1 font-medium">
          {KIND_LABELS[memory.kind]}
        </span>
        {memory.counterparty && (
          <span className="rounded-full border border-line px-2.5 py-1">
            {memory.counterparty}
          </span>
        )}
        {!memory.active && <span className="text-muted">Turned off</span>}
      </div>
      <p className="text-ink">{memory.text}</p>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-muted text-xs">
          {SOURCE_LABELS[memory.source]} · {formatDate(memory.updated_at)}
        </span>
        <div className="flex flex-wrap gap-1">
          {isConfirmingDelete ? (
            <>
              <button
                type="button"
                onClick={() => setIsConfirmingDelete(false)}
                className={LINK_BUTTON_CLASS}
              >
                Keep it
              </button>
              <button
                type="button"
                disabled={isBusy}
                onClick={deleteMemory}
                className={`${LINK_BUTTON_CLASS} font-medium text-ink`}
              >
                Yes, delete
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                onClick={() =>
                  setEditDraft({
                    kind: memory.kind,
                    text: memory.text,
                    counterparty: memory.counterparty,
                  })
                }
                className={LINK_BUTTON_CLASS}
              >
                Edit
              </button>
              <button
                type="button"
                disabled={isBusy}
                onClick={toggleActive}
                className={LINK_BUTTON_CLASS}
              >
                {memory.active ? "Turn off" : "Turn on"}
              </button>
              <button
                type="button"
                onClick={() => setIsConfirmingDelete(true)}
                className={LINK_BUTTON_CLASS}
              >
                Delete
              </button>
            </>
          )}
        </div>
      </div>
      {error && (
        <p role="alert" className={ERROR_CLASS}>
          {error}
        </p>
      )}
    </li>
  );
}

export default function MemoriesPage() {
  const [memories, setMemories] = useState<MemoryRecord[] | null>(null);
  const [draft, setDraft] = useState<MemoryCreate>(EMPTY_DRAFT);
  const [isAdding, setIsAdding] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [addError, setAddError] = useState<string | null>(null);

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
    } catch (createError) {
      setAddError(errorMessage(createError, "Could not add this memory."));
    } finally {
      setIsAdding(false);
    }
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

  const activeMemories = memories?.filter((memory) => memory.active) ?? [];
  const inactiveMemories = memories?.filter((memory) => !memory.active) ?? [];

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col gap-2">
        <h1 className={PAGE_HEADING_CLASS}>Memory</h1>
        <p className="text-muted text-sm">
          What the agent remembers about you. It uses these as preferences and
          never as rules: your limits always decide whether money moves.
        </p>
      </div>
      <form
        onSubmit={handleAdd}
        className={`${CARD_CLASS} flex flex-col gap-4`}
      >
        <h2 className="font-medium">Add a memory</h2>
        <MemoryFields draft={draft} onChange={setDraft} idPrefix="new" />
        {addError && (
          <p role="alert" className={ERROR_CLASS}>
            {addError}
          </p>
        )}
        <div className="flex justify-end">
          <button
            type="submit"
            disabled={isAdding}
            className={PRIMARY_BUTTON_CLASS}
          >
            {isAdding ? "Adding..." : "Remember this"}
          </button>
        </div>
      </form>
      {loadError && (
        <p role="alert" className={ERROR_CLASS}>
          {loadError}
        </p>
      )}
      {memories === null && !loadError && (
        <div
          className="h-40 animate-pulse rounded-lg bg-sunken"
          aria-busy="true"
        />
      )}
      {memories !== null && memories.length === 0 && (
        <p className="text-muted text-sm">
          Nothing yet. The agent learns from your approvals, rejections and
          instructions, or you can add a memory above.
        </p>
      )}
      {activeMemories.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-medium">In use ({activeMemories.length})</h2>
          <ul className="flex flex-col gap-3">
            {activeMemories.map((memory) => (
              <MemoryCard
                key={memory.id}
                memory={memory}
                onSaved={replaceMemory}
                onDeleted={removeMemory}
              />
            ))}
          </ul>
        </section>
      )}
      {inactiveMemories.length > 0 && (
        <section className="flex flex-col gap-3">
          <h2 className="font-medium">
            Turned off ({inactiveMemories.length})
          </h2>
          <ul className="flex flex-col gap-3">
            {inactiveMemories.map((memory) => (
              <MemoryCard
                key={memory.id}
                memory={memory}
                onSaved={replaceMemory}
                onDeleted={removeMemory}
              />
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
