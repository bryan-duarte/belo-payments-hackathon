import { type FormEvent, useState } from "react";
import { Switch } from "@/components/console/Switch";
import {
  ERROR_CLASS,
  GHOST_BUTTON_CLASS,
  PRIMARY_BUTTON_CLASS,
} from "@/components/console/styles";
import { api } from "@/lib/api";
import type { MemoryCreate, MemoryRecord, MemorySource } from "@/lib/types";
import { MemoryFields } from "./MemoryFields";
import {
  cleanDraft,
  draftError,
  errorMessage,
  formatDate,
  KIND_LABELS,
  LINK_BUTTON_CLASS,
  SOURCE_LABELS,
} from "./memoryDraft";

export const MEMORY_CELL_CLASS =
  "border-mist border-b px-3 py-3 align-middle first:pl-0 last:pr-0";

const SOURCE_ICON_PATHS: Record<MemorySource, string> = {
  run: "M5 7h14M5 12h14M5 17h9",
  approval: "m5 12.5 4.5 4.5L19 7.5",
  rejection: "M7 7l10 10M17 7 7 17",
  manual: "M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4",
  statement: "M7 3h7l5 5v13H7zM14 3v5h5M10 13h6M10 17h6",
};

function SourceLabel({ source }: { source: MemorySource }) {
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-[13px] text-slate">
      <svg
        width="14"
        height="14"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        aria-hidden="true"
        className="flex-none"
      >
        <path d={SOURCE_ICON_PATHS[source]} />
      </svg>
      {SOURCE_LABELS[source]}
    </span>
  );
}

export function MemoryRow({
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
    }, "No pudimos guardar este recuerdo.");
  }

  function toggleActive() {
    run(async () => {
      onSaved(await api.updateMemory(memory.id, { active: !memory.active }));
    }, "No pudimos cambiar este recuerdo.");
  }

  function deleteMemory() {
    run(async () => {
      await api.deleteMemory(memory.id);
      onDeleted(memory.id);
    }, "No pudimos borrar este recuerdo.");
  }

  const toggle = (
    <td className={`${MEMORY_CELL_CLASS} w-14`}>
      <Switch
        checked={memory.active}
        onChange={toggleActive}
        disabled={isBusy}
        label={`En uso: ${memory.text.slice(0, 48)}`}
      />
    </td>
  );

  if (editDraft !== null) {
    return (
      <tr>
        {toggle}
        <td colSpan={6} className={MEMORY_CELL_CLASS}>
          <form onSubmit={saveEdit} className="flex flex-col gap-2">
            <MemoryFields
              draft={editDraft}
              onChange={setEditDraft}
              idPrefix={memory.id}
            />
            <div className="flex flex-wrap items-center gap-2">
              {error && (
                <p role="alert" className={ERROR_CLASS}>
                  {error}
                </p>
              )}
              <div className="ml-auto flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setEditDraft(null);
                    setError(null);
                  }}
                  className={GHOST_BUTTON_CLASS}
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={isBusy}
                  className={PRIMARY_BUTTON_CLASS}
                >
                  {isBusy ? "Guardando..." : "Guardar"}
                </button>
              </div>
            </div>
          </form>
        </td>
      </tr>
    );
  }

  const dim = memory.active ? "" : "opacity-60";

  return (
    <tr>
      {toggle}
      <td className={`${MEMORY_CELL_CLASS} min-w-64 text-inkstone ${dim}`}>
        <p className="line-clamp-2 max-w-[60ch]" title={memory.text}>
          {memory.text}
        </p>
        {!memory.active && (
          <span className="text-[13px] text-slate">Desactivado</span>
        )}
        {error && (
          <p role="alert" className={`${ERROR_CLASS} mt-2`}>
            {error}
          </p>
        )}
      </td>
      <td
        className={`${MEMORY_CELL_CLASS} whitespace-nowrap text-inkstone ${dim}`}
      >
        {KIND_LABELS[memory.kind]}
      </td>
      <td className={`${MEMORY_CELL_CLASS} ${dim}`}>
        {memory.counterparty ?? (
          <span className="whitespace-nowrap text-smoke">Cualquiera</span>
        )}
      </td>
      <td className={`${MEMORY_CELL_CLASS} ${dim}`}>
        <SourceLabel source={memory.source} />
      </td>
      <td
        className={`${MEMORY_CELL_CLASS} whitespace-nowrap tabular-nums ${dim}`}
      >
        <time dateTime={memory.updated_at}>
          {formatDate(memory.updated_at)}
        </time>
      </td>
      <td className={`${MEMORY_CELL_CLASS} w-px whitespace-nowrap text-right`}>
        <div className="-mr-2.5 inline-flex">
          {isConfirmingDelete ? (
            <>
              <button
                type="button"
                onClick={() => setIsConfirmingDelete(false)}
                className={LINK_BUTTON_CLASS}
              >
                Conservarlo
              </button>
              <button
                type="button"
                disabled={isBusy}
                onClick={deleteMemory}
                className={`${LINK_BUTTON_CLASS} font-medium text-inkstone`}
              >
                Sí, borrar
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
                Editar
              </button>
              <button
                type="button"
                onClick={() => setIsConfirmingDelete(true)}
                className={LINK_BUTTON_CLASS}
              >
                Borrar
              </button>
            </>
          )}
        </div>
      </td>
    </tr>
  );
}
