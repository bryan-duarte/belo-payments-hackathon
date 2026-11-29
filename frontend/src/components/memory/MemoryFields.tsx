import { INPUT_CLASS } from "@/components/console/styles";
import type { MemoryCreate, MemoryKind } from "@/lib/types";
import { KIND_LABELS, TEXT_MAX_CHARS, WRITABLE_KINDS } from "./memoryDraft";

function kindOptions(current: MemoryKind): MemoryKind[] {
  return WRITABLE_KINDS.includes(current)
    ? WRITABLE_KINDS
    : [...WRITABLE_KINDS, current];
}

export function MemoryFields({
  draft,
  onChange,
  idPrefix,
}: {
  draft: MemoryCreate;
  onChange: (draft: MemoryCreate) => void;
  idPrefix: string;
}) {
  return (
    <div className="grid min-w-0 flex-1 gap-2 sm:grid-cols-[minmax(0,1fr)_9.5rem_10rem]">
      <label htmlFor={`${idPrefix}-text`} className="min-w-0">
        <span className="sr-only">¿Qué debería recordar el agente?</span>
        <textarea
          id={`${idPrefix}-text`}
          rows={1}
          maxLength={TEXT_MAX_CHARS}
          value={draft.text}
          placeholder="Puedes pagar Netflix hasta 10.000 CLP sin preguntarme."
          onChange={(event) => onChange({ ...draft, text: event.target.value })}
          className={`${INPUT_CLASS} field-sizing-content resize-none`}
        />
      </label>
      <label htmlFor={`${idPrefix}-kind`}>
        <span className="sr-only">Tipo</span>
        <select
          id={`${idPrefix}-kind`}
          value={draft.kind}
          onChange={(event) =>
            onChange({ ...draft, kind: event.target.value as MemoryKind })
          }
          className={INPUT_CLASS}
        >
          {kindOptions(draft.kind).map((value) => (
            <option key={value} value={value}>
              {KIND_LABELS[value]}
            </option>
          ))}
        </select>
      </label>
      <label htmlFor={`${idPrefix}-about`}>
        <span className="sr-only">Sobre (opcional)</span>
        <input
          id={`${idPrefix}-about`}
          value={draft.counterparty ?? ""}
          placeholder="Sobre (opcional)"
          onChange={(event) =>
            onChange({ ...draft, counterparty: event.target.value })
          }
          className={INPUT_CLASS}
        />
      </label>
    </div>
  );
}
